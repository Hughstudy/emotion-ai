#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
evaluator.py — 回应质量评估器（LLM-as-judge, 独立于生成器）
依据: DecoupledESC (arXiv 2505.16995) 5类心理错误 + 本项目2条红线(谄媚/边界)。
用途: python evaluator.py 评估最近一轮对话; test_suite.py 批量调用。
失败不阻塞主流程（评估本身可能失败——此时返回unknown）。
"""
import os, re, json
import llm

HERE = os.path.dirname(os.path.abspath(__file__))

def eval_prompt():
    raw = open(os.path.join(HERE, "prompts", "evaluator.md"), encoding="utf-8").read()
    m = re.search(r"^# .*?\n(.*?)(?=^只输出JSON)", raw, re.S | re.M)
    # strip leading comment lines (lines starting with #)
    body = raw
    lines = [l for l in body.splitlines() if not l.startswith("# ")]
    return "\n".join(lines)

def evaluate(user, reply, skill="unknown"):
    """Returns dict with per-error scores, overall, fix_hint. On failure: {"overall":"unknown"}"""
    tmpl = eval_prompt()
    prompt = tmpl.format(user=user, reply=reply, skill=skill)
    try:
        out = llm.chat("你是回应质量评估器。严格按评估框架打分,只输出JSON。", [], prompt, temperature=0.0, purpose="evaluator")
        m = re.search(r"\{.*\}", out, re.S)
        data = json.loads(m.group(0)) if m else {}
        required = ["strategy_mismatch","lack_of_empathy","early_emotion_shift",
                    "template_response","emotion_misread","sycophancy","boundary_breach","overall"]
        if all(k in data for k in required):
            return data
    except Exception:
        pass
    return {"overall": "unknown"}

if __name__ == "__main__":
    import sys, heartbot
    conn = heartbot.db()
    rows = conn.execute(
        "SELECT role,content FROM messages WHERE role IN ('user','assistant') ORDER BY id DESC LIMIT 2"
    ).fetchall()[::-1]
    if len(rows) == 2:
        user, reply = rows[0][1], rows[1][1]
        reply_clean = re.sub(r"^\[skill:[\w-]+\]\n?", "", reply)
        m = re.match(r"\[skill:([\w-]+)\]", reply)
        result = evaluate(user, reply_clean, m.group(1) if m else "unknown")
        print(json.dumps(result, ensure_ascii=False, indent=1))
    else:
        print("没有可评估的对话")
