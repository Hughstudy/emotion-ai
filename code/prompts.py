#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
prompts.py — 从 code/prompts/*.md 加载全部prompt。
Prompt是本项目的一等公民：直接编辑 prompts/ 下的markdown文件即可调优，无需改代码。

文件结构:
  prompts/system_wanfeng.md    主system prompt模板（{profile}/{stage}/{today}/{mood_level}/{mood_instruction}占位）
  prompts/auxiliary_prompts.md 情绪分层指令、危机回复、分级/打卡/巩固/三件小事/每日问候等辅助prompt
"""
import os, re

HERE = os.path.dirname(os.path.abspath(__file__))
PROMPTS_DIR = os.path.join(HERE, "prompts")

def _read(fname):
    with open(os.path.join(PROMPTS_DIR, fname), encoding="utf-8") as f:
        return f.read()

def _strip_doc_header(text):
    """markdown文件开头到第一个 '---' 分隔线是说明注释，运行时剥离。"""
    m = re.search(r"^---\s*$", text, re.M)
    return text[m.end():].strip() + "\n" if m else text

def _section(markdown, header):
    """按 '## ' 标题切分auxiliary_prompts.md，取指定小节正文（含子标题'### '内容展开为纯文本）。"""
    parts = re.split(r"^## .+$", markdown, flags=re.M)
    headers = re.findall(r"^## (.+)$", markdown, flags=re.M)
    body = parts[headers.index(header) + 1] if header in headers else ""
    body = body.split("\n## ")[0]
    # 展开 ### 子标题（如 high/medium/low 情绪档）
    lines, cur_key, cur_val = [], None, []
    for line in body.splitlines():
        m = re.match(r"^### (\w+)$", line.strip())
        if m:
            if cur_key:
                lines.append((cur_key, "\n".join(cur_val).strip()))
            cur_key, cur_val = m.group(1), []
        elif cur_key is not None:
            cur_val.append(line)
    if cur_key:
        lines.append((cur_key, "\n".join(cur_val).strip()))
    return lines

_aux = _read("auxiliary_prompts.md")

# --- 主system prompt ---
SYSTEM_TEMPLATE = _strip_doc_header(_read("system_wanfeng.md"))

# --- 情绪分层指令 (dict: high/medium/low) ---
MOOD_INSTRUCTIONS = dict(_section(_aux, "情绪分层指令（填充进主prompt的 {mood_instruction}）"))

# --- 危机回复（硬编码，不走LLM） ---
_crisis = _aux.split("## 危机回复（硬编码，不经过LLM——不能赌模型那一刻的表现）", 1)[1]
CRISIS_RESPONSE = _crisis.split("\n## ", 1)[0].strip() + "\n"

# --- 情绪分级 prompt ---
_mood = _aux.split("## 情绪分级 Prompt（LLM兜底，temperature=0）", 1)[1].split("\n## ", 1)[0]
MOOD_PROMPT = "\n".join(
    line for line in _mood.strip().splitlines() if not line.startswith("user:")
).strip() + "\n"

# --- 情绪打卡回复 prompt ---
_checkin = _aux.split("## 情绪打卡回复 Prompt（Web 5档emoji打卡，专用短回复路径）", 1)[1].split("\n## ", 1)[0]
CHECKIN_SYSTEM = "\n".join(
    line for line in _checkin.strip().splitlines() if line.startswith("system:")
).removeprefix("system:").strip()

# --- 记忆巩固 prompt ---
_consolidate = _aux.split("## 记忆巩固 Prompt（会话结束 /bye 时，temperature=0.2）", 1)[1].split("\n## ", 1)[0]
CONSOLIDATE_PROMPT = "\n".join(
    line for line in _consolidate.strip().splitlines()
    if not line.startswith("user:") and not line.startswith("system:")
).strip() + "\n"

# --- 规则重申（防人设漂移） ---
_rules = _aux.split("## 规则重申（防人设漂移，≥8轮后作为system消息插入context尾部）", 1)[1].split("\n## ", 1)[0]
RULES_ECHO = _rules.strip()

# --- 今日三件小事 ---
_three = _aux.split("## 今日三件小事引导 Prompt（/today 命令，仅重建期）", 1)[1].split("\n## ", 1)[0]
THREE_GOOD_SYSTEM = "\n".join(
    line for line in _three.strip().splitlines() if line.startswith("system:")
).removeprefix("system:").strip()

# --- 每日问候（daily_checkin用，保留原始占位 {today} {stage} {recent_moods}） ---
_daily = _aux.split("## 每日主动问候 Prompt（daily_checkin.py，temperature=0.8）", 1)[1]
DAILY_SYSTEM_TEMPLATE = "\n".join(
    line for line in _daily.strip().splitlines() if not line.startswith("user:")
).strip()

if __name__ == "__main__":
    # 自检：所有prompt非空、占位符齐全
    assert "晚风" in SYSTEM_TEMPLATE, "主prompt缺失"
    for k in ("{profile}", "{stage}", "{today}", "{mood_level}", "{mood_instruction}"):
        assert k in SYSTEM_TEMPLATE, f"主prompt缺占位符 {k}"
    assert set(MOOD_INSTRUCTIONS) == {"high", "medium", "low"}, MOOD_INSTRUCTIONS.keys()
    assert "12356" in CRISIS_RESPONSE and "1767" in CRISIS_RESPONSE
    assert "{text}" in MOOD_PROMPT
    assert "晚风" in CHECKIN_SYSTEM
    assert "rumination" in CONSOLIDATE_PROMPT
    assert "优先级最高" in RULES_ECHO
    assert "三件" in THREE_GOOD_SYSTEM
    assert "{today}" in DAILY_SYSTEM_TEMPLATE
    print("prompts.py 自检通过：")
    print(f"  SYSTEM_TEMPLATE: {len(SYSTEM_TEMPLATE)} chars")
    print(f"  MOOD_INSTRUCTIONS: {sorted(MOOD_INSTRUCTIONS)}")
    print(f"  CRISIS_RESPONSE: {len(CRISIS_RESPONSE)} chars")
    print(f"  MOOD_PROMPT: {len(MOOD_PROMPT)} chars")
    print(f"  CHECKIN_SYSTEM: {len(CHECKIN_SYSTEM)} chars")
    print(f"  CONSOLIDATE_PROMPT: {len(CONSOLIDATE_PROMPT)} chars")
    print(f"  RULES_ECHO: {len(RULES_ECHO)} chars")
    print(f"  THREE_GOOD_SYSTEM: {len(THREE_GOOD_SYSTEM)} chars")
    print(f"  DAILY_SYSTEM_TEMPLATE: {len(DAILY_SYSTEM_TEMPLATE)} chars")
