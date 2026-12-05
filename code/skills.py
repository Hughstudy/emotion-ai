#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
skills.py — Agent Skills 系统（agentskills.io标准兼容）
路由器(decoupled strategy planning) → 按需加载SKILL.md(渐进式披露) → 注入主system prompt。

依据:
- Agent Skills spec (agentskills.io): SKILL.md frontmatter, 渐进式披露
- DecoupledESC (arXiv 2505.16995, ACL 2026): 策略规划与回应生成解耦优于耦合
- MultiESC (arXiv 2210.04242): lookahead策略规划 + 用户状态建模
- PAIR (arXiv 2609.16344): appraisal路由 + intensity/controllability/timing约束策略选择
"""
import os, re, json, sqlite3
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
SKILLS_DIR = os.path.join(HERE, "skills")
PROMPTS_DIR = os.path.join(HERE, "prompts")

# ---------- SKILL.md 解析（frontmatter + body，Agent Skills标准） ----------

def parse_skill_md(path):
    """解析SKILL.md: YAML frontmatter(简化解析,无依赖) + markdown body."""
    raw = open(path, encoding="utf-8").read()
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", raw, re.S)
    if not m:
        return None, raw
    fm_raw, body = m.group(1), m.group(2)
    meta = {}
    for line in fm_raw.splitlines():
        mm = re.match(r"^(\w[\w-]*):\s*(.*)$", line)
        if mm:
            meta[mm.group(1)] = mm.group(2).strip().strip('"')
    # metadata: 子块 (evidence等) — 2-space缩进的key: value
    cur = None
    for line in fm_raw.splitlines():
        if line.startswith("  ") and not line.startswith("   ") and cur:
            kv = line.strip().split(":", 1)
            if len(kv) == 2:
                meta[cur + "." + kv[0].strip()] = kv[1].strip()
        else:
            mm = re.match(r"^(\w[\w-]*):", line)
            if mm:
                cur = mm.group(1)
    return meta, body.strip()

def load_skills():
    """加载全部skill: 返回 {name: {name, description, body, path}}。name取frontmatter(须匹配目录名,规范校验)."""
    skills = {}
    if not os.path.isdir(SKILLS_DIR):
        return skills
    for d in sorted(os.listdir(SKILLS_DIR)):
        p = os.path.join(SKILLS_DIR, d, "SKILL.md")
        if not os.path.isfile(p):
            continue
        meta, body = parse_skill_md(p)
        if not meta or "name" not in meta:
            continue
        name = meta["name"]
        if name != d:  # spec: name必须匹配目录名
            continue
        skills[name] = {
            "name": name,
            "description": meta.get("description", ""),
            "evidence": meta.get("metadata.evidence", ""),
            "body": body,
            "path": p,
        }
    return skills

# ---------- 渐进式披露 ----------

def skill_manifest(skills):
    """Level-1 (~100 tokens/skill): name+description清单, 常驻路由器prompt."""
    return "\n".join(
        f"- {s['name']}: {s['description']}" for s in skills.values()
    )

def activate_skill(skills, name):
    """Level-2: 激活时加载完整body (<5000 tokens, 规范建议)."""
    s = skills.get(name)
    return s["body"] if s else None

# ---------- 路由器（策略规划, 与回应生成解耦） ----------

ROUTER_PROMPT = None
def _router_prompt():
    global ROUTER_PROMPT
    if ROUTER_PROMPT is None:
        raw = open(os.path.join(PROMPTS_DIR, "skill_router.md"), encoding="utf-8").read()
        # 剥离文件头注释(第一个'---'前的说明)
        m = re.search(r"^---\s*$", raw, re.M)
        ROUTER_PROMPT = raw[m.end():].strip() if m else raw
    return ROUTER_PROMPT

VALID_SKILLS = None

def route(conn, llm_chat, user_text, mood, stage):
    """调用路由器LLM选择skill。返回 (skill_name, reason)。失败回退hold-space(安全默认)."""
    global VALID_SKILLS
    skills = load_skills()
    if VALID_SKILLS is None:
        VALID_SKILLS = set(skills.keys())
    # 近5轮已用技能（重复规则输入）
    recent = conn.execute(
        "SELECT content FROM messages WHERE role='assistant' ORDER BY id DESC LIMIT 6"
    ).fetchall()
    import re as _r
    used = []
    for (c,) in recent:
        m = _r.search(r"\[skill:([\w-]+)\]", c)
        if m:
            used.append(m.group(1))
    # skill_feedback环（PAIR DG2: 用户纠正+策略结果影响下次选择）
    fb_rows = conn.execute(
        "SELECT content FROM episodes WHERE kind='skill_feedback' ORDER BY id DESC LIMIT 2"
    ).fetchall()
    feedback = "；".join(c for (c,) in fb_rows) if fb_rows else "无"
    manifest = skill_manifest(skills)
    prompt = _router_prompt().format(
        mood=mood, stage=stage,
        recent_skills="、".join(used) if used else "无",
        skill_manifest=manifest,
    ).replace("{skill_feedback}", feedback) if "{skill_feedback}" in _router_prompt() else _router_prompt().format(
        mood=mood, stage=stage,
        recent_skills="、".join(used) if used else "无",
        skill_manifest=manifest,
    ) + f"\n\n[用户反馈（优先级高）]\n{feedback}"
    try:
        out = llm_chat(prompt, [], user_text, temperature=0.0)
        m = re.search(r"\{.*\}", out, re.S)
        data = json.loads(m.group(0)) if m else {}
        name = data.get("skill", "")
        if name in VALID_SKILLS:
            return name, data.get("reason", "")
    except Exception:
        pass
    return "hold-space", "router-fallback"  # 安全默认

def build_skill_system(conn, skills, skill_name):
    """组装激活skill的指令块, 注入主对话system prompt尾部(优先级高于基础人设)."""
    body = activate_skill(skills, skill_name)
    if not body:
        return None
    return f"[本轮激活技能: {skill_name} — 严格按以下技能指令执行本轮回应]\n\n{body}"

if __name__ == "__main__":
    # 自检
    skills = load_skills()
    assert len(skills) >= 10, f"技能不足: {len(skills)}"
    for name, s in skills.items():
        assert 0 < len(s["description"]) <= 1024, f"{name} description长度违规"
        assert len(s["body"]) > 300, f"{name} body过短"
        assert s["evidence"], f"{name} 缺evidence字段"
    print(f"skills.py 自检通过: {len(skills)}个技能")
    for name in sorted(skills):
        print(f"  {name:24s} body={len(skills[name]['body']):5d} chars")
    print(skill_manifest(skills)[:500])
