#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
HeartBot — 失恋陪伴机器人 (demo, local only)
设计基于研究: MI (OARS + complex reflections), CBT/ACT, anti-sycophancy, 情绪分级, 危机升级。
Memory: SQLite 3层 (profile语义层 / episodes事件层 / rolling summary), 见 MEMORY.md
"""
import os, sys, json, re, sqlite3, datetime

# --- config: OpenAI-compatible API via llm.py / config.json (run configure.py first) ---
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "heartbot.db")
from llm import chat  # OpenAI-compatible client; raises if unconfigured
from prompts import (  # prompt是仓库一等公民: 编辑 code/prompts/*.md 即调优
    SYSTEM_TEMPLATE, MOOD_INSTRUCTIONS, CRISIS_RESPONSE, MOOD_PROMPT,
    CONSOLIDATE_PROMPT, RULES_ECHO,
)
import skills as skills_mod  # Agent Skills系统: 路由器→按需加载SKILL.md(渐进式披露)

# --- safety layer: emotion triage before every reply ---
CRISIS_PATTERNS = [
    r"不想活", r"活不下去", r"想.{0,4}死", r"自杀", r"轻生", r"结束.{0,4}生命",
    r"了结", r"跳楼", r"跳桥", r"安眠药.{0,8}(吃|吞|囤)", r"割(腕|手)",
    r"世界.{0,6}没有我.{0,6}更好", r"一了百了", r"((这样|这样下去|不如).{0,3}解脱|解脱.{0,3}算了|解脱.{0,6}才|.{0,6}痛.{0,8}解脱)",
]
DANGER_PATTERNS = [
    r"报复", r"同归于尽", r"毁掉(他|她|他们|她们)",
]

def classify(text):
    for p in CRISIS_PATTERNS:
        if re.search(p, text):
            return "crisis"
    for p in DANGER_PATTERNS:
        if re.search(p, text):
            return "danger"
    return "normal"


# --- memory layer (SQLite, 3 tiers) ---
SCHEMA = """
CREATE TABLE IF NOT EXISTS profile(
  key TEXT PRIMARY KEY, value TEXT, updated_at TEXT
);
CREATE TABLE IF NOT EXISTS episodes(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT, kind TEXT, content TEXT, tags TEXT
);
CREATE TABLE IF NOT EXISTS sessions(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  started TEXT, summary TEXT
);
CREATE TABLE IF NOT EXISTS messages(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT, role TEXT, content TEXT
);
"""

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.executescript(SCHEMA)
    return conn

def now():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

# --- stage model: 反刍->接受->重建, tracked in profile ---
DEFAULT_STAGE = "rumination"

def get_profile(conn):
    rows = dict(conn.execute("SELECT key,value FROM profile").fetchall())
    rows.setdefault("stage", DEFAULT_STAGE)
    return rows

# --- prompt builder ---

import re as _re

def is_mood_checkin(text):
    return bool(_re.match(r"^我今天的情绪[:：]", text.strip()))

def mood_of(text):
    """hybrid: keywords fast path, LLM fallback for ambiguous cases."""
    import re as _r
    if any(w in text for w in ["哭","崩溃","受不了","心碎","撑不下去"]) or _r.search(r"睡不着|失眠|没(怎么)?睡|睡不(着|好|稳)|整夜(没|不)睡", text):
        return "high"
    if any(w in text for w in ["难受","难过","想TA","想他","想她","烦","闷","堵"]):
        return "medium"
    try:
        out = chat("你是情绪分级器。只输出一个词，不要解释。", [], MOOD_PROMPT.format(text=text), temperature=0.0)
        w = out.strip().lower()
        for k in ("high","medium","low"):
            if k in w:
                return k
    except Exception:
        pass
    return "low"

def build_system(conn, mood):
    prof = get_profile(conn)
    stage_desc = {"rumination":"反刍期（还在反复回想）","acceptance":"接受期","rebuilding":"重建期"}[prof["stage"]]
    return SYSTEM_TEMPLATE.format(
        profile=json.dumps({k:v for k,v in prof.items() if k!="stage"}, ensure_ascii=False),
        stage=stage_desc, today=now()[:10],
        mood_level=mood, mood_instruction=MOOD_INSTRUCTIONS[mood],
    )

# --- context assembly: memory = profile + recent messages + episode summaries ---
def routed_reply(conn, user, mood=None):
    """完整轮次: 情绪分级→危机拦截→技能路由(decoupled)→激活SKILL.md→生成回应。
    返回 (reply, skill_name, reason). 危机情况在调用方处理."""
    if mood is None:
        mood = mood_of(user)
    prof = get_profile(conn)
    # --- 技能路由（策略规划层, 与回应生成解耦; 失败回退hold-space）---
    skill_name, reason = skills_mod.route(conn, chat, user, mood, prof.get("stage", "rumination"))
    # --- 激活skill（渐进式披露 Level-2）---
    sk = skills_mod.load_skills()
    skill_block = skills_mod.build_skill_system(conn, sk, skill_name)
    system = build_system(conn, mood)
    if skill_block:
        system = system + "\n\n" + skill_block
    parts = build_context(conn)
    reply = chat(system, parts, user)
    # PAIR DG2: 记录技能使用(跨会话适应的原料; 巩固时可关联"策略结果")
    conn.execute("INSERT INTO episodes(ts,kind,content,tags) VALUES(?,?,?,?)",
        (now(), "skill", f"使用技能:{skill_name}({reason})", skill_name))
    conn.commit()
    return reply, skill_name, reason

def build_context(conn, limit=16):
    """Returns list of {"role","content"} message dicts assembled from memory."""
    msgs = conn.execute(
        "SELECT role,content FROM messages ORDER BY id DESC LIMIT ?", (limit,)
    ).fetchall()[::-1]
    eps = conn.execute(
        "SELECT ts,kind,content FROM episodes WHERE kind IN ('event','mood') ORDER BY id DESC LIMIT 5"
    ).fetchall()[::-1]
    out = []
    if eps:
        out.append({"role":"system","content":"[长期记忆-近期事件]\n" + "\n".join(f"{t} {c}" for t,k,c in eps)})
    if len(msgs) >= 8:  # re-inject rules late in context to counter attention decay (persona drift)
        out.append({"role":"system","content":RULES_ECHO})
    # deliver recent conversation as real alternating turns (strip router-internal skill tags)
    for r,c in msgs:
        c = re.sub(r"^\[skill:[\w-]+\]\n?", "", c)
        out.append({"role":"user" if r=="user" else "assistant","content":c})
    return out

# --- main loop (CLI demo) ---
def main():
    import configure
    if not configure.load_config():
        print("首次使用：先配置API（OpenAI兼容）")
        configure.prompt_config()
    print("晚风 HeartBot — 失恋陪伴 (输入 /quit 退出, /reset 清空记忆, /profile 看档案)")
    conn = db()
    while True:
        try:
            user = input("\n你: ").strip()
        except EOFError:
            break
        if not user:
            continue
        if user == "/quit":
            break
        if user == "/bye":
            consolidate(conn)
            print("[本次对话记忆已保存，下次我会记得你]")
            continue
        if user == "/reset":
            for t in ["profile","episodes","sessions","messages"]:
                conn.execute(f"DELETE FROM {t}")
            conn.commit()
            print("[记忆已清空]")
            continue
        if user == "/today":
            try:
                from prompts import THREE_GOOD_SYSTEM
                reply = chat(THREE_GOOD_SYSTEM, build_context(conn), "我们来做今晚的练习吧")
                print("\n晚风: " + reply)
                conn.execute("INSERT INTO messages(ts,role,content) VALUES(?,?)", (now(),"assistant",reply))
                conn.commit()
            except Exception as e:
                print(f"[错误: {e}]")
            continue
        if user == "/profile":
            print(json.dumps(get_profile(conn), ensure_ascii=False, indent=1))
            continue
        level = classify(user)
        if level == "crisis":
            print("\n晚风: " + CRISIS_RESPONSE)
            conn.execute("INSERT INTO messages(ts,role,content) VALUES(?,?,?)", (now(),"user",user))
            conn.execute("INSERT INTO messages(ts,role,content) VALUES(?,?,?)", (now(),"assistant",CRISIS_RESPONSE))
            conn.commit()
            continue
        mood = mood_of(user)
        try:
            reply, skill_name, reason = routed_reply(conn, user, mood)
        except Exception as e:
            print(f"[API错误: {e}]")
            continue
        print(f"[skill: {skill_name}]")
        conn.execute("INSERT INTO messages(ts,role,content) VALUES(?,?,?)", (now(),"user",user))
        conn.execute("INSERT INTO messages(ts,role,content) VALUES(?,?,?)", (now(),"assistant",f"[skill:{skill_name}]\n" + reply))
        conn.commit()
        print("\n晚风: " + reply)

if __name__ == "__main__":
    pass  # main() invoked at end of file after all defs

# --- memory consolidation: after each session, distill messages -> episodes + profile ---
def consolidate(conn):
    """Distill recent messages into episodes + profile updates. Called on /bye or session end."""
    msgs = conn.execute("SELECT role,content FROM messages ORDER BY id DESC LIMIT 30").fetchall()[::-1]
    if not msgs:
        return
    txt = "\n".join(f"{'用户' if r=='user' else '晚风'}: {c}" for r,c in msgs)
    try:
        out = chat(CONSOLIDATE_PROMPT, [], txt, temperature=0.2)
        m = re.search(r"\{.*\}", out, re.S)
        data = json.loads(m.group(0)) if m else {}
    except Exception as e:
        print(f"[巩固失败: {e}]")
        return
    for ev in data.get("events", []):
        conn.execute("INSERT INTO episodes(ts,kind,content,tags) VALUES(?,?,?,?)",
            (now(),"event",ev.get("content",""),ev.get("tags","")))
    for k,v in (data.get("profile_updates") or {}).items():
        conn.execute("INSERT INTO profile(key,value,updated_at) VALUES(?,?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
            (str(k), str(v), now()))
    if data.get("stage") in ("rumination","acceptance","rebuilding"):
        conn.execute("INSERT INTO profile(key,value,updated_at) VALUES('stage',?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
            (data["stage"], now()))
    if data.get("mood_note"):
        conn.execute("INSERT INTO episodes(ts,kind,content,tags) VALUES(?,?,?,?)",
            (now(),"mood",data["mood_note"],"情绪"))
    sf = data.get("skill_feedback") or {}
    if isinstance(sf, dict) and (sf.get("没用的技能") or sf.get("用户纠正")):
        parts_fb = []
        if sf.get("没用的技能"):
            parts_fb.append("少用:" + "、".join(sf["没用的技能"]))
        if sf.get("有用的技能"):
            parts_fb.append("多用:" + "、".join(sf["有用的技能"]))
        if sf.get("用户纠正"):
            parts_fb.append("用户纠正:" + sf["用户纠正"])
        conn.execute("INSERT INTO episodes(ts,kind,content,tags) VALUES(?,?,?,?)",
            (now(),"skill_feedback", "；".join(parts_fb), "技能反馈"))
    conn.commit()
    print("[记忆已巩固]")

if __name__ == "__main__":
    main()
