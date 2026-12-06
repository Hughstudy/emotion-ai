#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Validated SKILL.md loading and context-aware support strategy selection.

The router sees the catalog; generation receives only the selected skill body.
Evidence metadata records a design rationale, not proof of product efficacy.
"""
import os, re, json
from pathlib import Path
from pydantic import BaseModel, ConfigDict, Field
import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
SKILLS_DIR = os.path.join(HERE, "skills")
PROMPTS_DIR = os.path.join(HERE, "prompts")

# ---------- SKILL.md 解析（frontmatter + body，Agent Skills标准） ----------

def parse_skill_md(path):
    """Parse full YAML safely and validate the local SKILL.md contract."""
    path = Path(path)
    raw = path.read_text(encoding="utf-8")
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", raw, re.S)
    if not match:
        raise ValueError(f"Invalid skill frontmatter: {path}")
    try:
        meta = yaml.safe_load(match.group(1))
    except yaml.YAMLError:
        raise ValueError(f"Invalid skill YAML: {path}") from None
    if not isinstance(meta, dict):
        raise ValueError(f"Skill metadata must be a mapping: {path}")
    name = meta.get("name")
    if (not isinstance(name, str) or len(name) > 64
            or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name)
            or name != path.parent.name):
        raise ValueError(f"Skill name must match its directory: {path}")
    description = meta.get("description")
    if not isinstance(description, str) or not 0 < len(description.strip()) <= 1024:
        raise ValueError(f"Skill description must contain 1–1024 characters: {path}")
    metadata = meta.get("metadata")
    evidence = metadata.get("evidence") if isinstance(metadata, dict) else None
    if not isinstance(evidence, str) or not evidence.strip():
        raise ValueError(f"Skill metadata.evidence must be a nonempty string: {path}")
    body = match.group(2).strip()
    if not body:
        raise ValueError(f"Skill body must not be empty: {path}")
    return {**meta, "metadata.evidence": evidence}, body


def load_skills():
    """Load all skills; invalid content fails visibly instead of disappearing."""
    root = Path(SKILLS_DIR)
    if not root.is_dir():
        raise ValueError(f"Skills directory not found: {root}")
    skills = {}
    for path in sorted(root.glob("*/SKILL.md")):
        meta, body = parse_skill_md(path)
        name = meta["name"]
        skills[name] = {
            "name": name,
            "description": meta["description"],
            "evidence": meta["metadata.evidence"],
            "body": body,
            "path": str(path),
        }
    if "hold-space" not in skills:
        raise ValueError(f"Required fallback skill hold-space is missing: {root}")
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
        raw = Path(PROMPTS_DIR, "skill_router.md").read_text(encoding="utf-8")
        marker = re.search(r"^---\s*$", raw, re.M)
        ROUTER_PROMPT = raw[marker.end():].strip() if marker else raw
    return ROUTER_PROMPT


class RouteDecision(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    skill: str = Field(min_length=1, max_length=64)
    reason: str = Field(default="", max_length=160)


def parse_json_object(text):
    """Allow one Markdown JSON fence, never scrape JSON from arbitrary prose."""
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*\n?", "", text, count=1)
        text = re.sub(r"\n?```$", "", text, count=1)
    result = json.loads(text)
    if not isinstance(result, dict):
        raise ValueError("Expected one JSON object")
    return result


def route(conn, llm_chat, user_text, mood, stage):
    """Select one supported skill using recent turns and explicit user feedback."""
    if mood == "high":
        return "hold-space", "high-emotion-guard"
    catalog = load_skills()
    recent = conn.execute(
        "SELECT role,content FROM messages ORDER BY id DESC LIMIT 8"
    ).fetchall()[::-1]
    used = [row[0] for row in conn.execute(
        "SELECT tags FROM episodes WHERE kind='skill' ORDER BY id DESC LIMIT 6"
    ).fetchall()][::-1]
    # Support historical databases that recorded selection only in assistant tags.
    if not used:
        used = [match.group(1) for role, content in recent
                if role == "assistant"
                for match in [re.match(r"^\[skill:([\w-]+)\]", content)] if match]
    feedback = [row[0] for row in conn.execute(
        "SELECT content FROM episodes WHERE kind='skill_feedback' ORDER BY id DESC LIMIT 3"
    ).fetchall()][::-1]
    context = {
        "recent_messages": [{"role": role, "content": re.sub(r"^\[skill:[\w-]+\]\n?", "", content)}
                            for role, content in recent],
        "skill_feedback": feedback,
        "current_message": user_text,
    }
    try:
        prompt = _router_prompt().format(
            mood=mood, stage=stage,
            recent_skills="、".join(used) if used else "无",
            skill_manifest=skill_manifest(catalog),
        )
        # Historical user text stays in a data message, not the system instructions.
        out = llm_chat(prompt, [], json.dumps(context, ensure_ascii=False), temperature=0.0, max_tokens=200, purpose="router")
        decision = RouteDecision.model_validate(parse_json_object(out))
        if decision.skill in catalog:
            if decision.skill == "three-good-things" and stage != "rebuilding":
                return "hold-space", "stage-guard"
            return decision.skill, decision.reason
    except Exception:
        # Model/network/schema failures use a gentle, non-directive default.
        pass
    return "hold-space", "router-fallback"


def build_skill_system(conn, skills, skill_name):
    """An active skill is subordinate to global safety, honesty and user choice."""
    body = activate_skill(skills, skill_name)
    if not body:
        return None
    return (f"[本轮支持技能: {skill_name}]\n"
            "以下是可调整的支持方式，服从主提示词的安全、诚实、关系边界与用户当前意愿；"
            "用户拒绝或不适时立即停止，不向用户展示技能名。\n\n" + body)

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
