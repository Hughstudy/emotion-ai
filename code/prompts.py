"""Load editable Markdown prompts; headings form the public content contract."""
from pathlib import Path
import re

PROMPTS_DIR = Path(__file__).with_name("prompts")


def _read(name):
    return (PROMPTS_DIR / name).read_text(encoding="utf-8")


def _strip_doc_header(text):
    marker = re.search(r"^---\s*$", text, re.M)
    return text[marker.end():].strip() if marker else text.strip()


def _section(text, heading):
    match = re.search(r"^## " + re.escape(heading) + r"\s*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    if not match or not match.group(1).strip():
        raise ValueError(f"Missing prompt section: {heading}")
    return match.group(1).strip()


_aux = _read("auxiliary_prompts.md")
SYSTEM_TEMPLATE = _strip_doc_header(_read("system_wanfeng.md"))
_moods = _section(_aux, "情绪分层指令")
MOOD_INSTRUCTIONS = dict(re.findall(r"^### (high|medium|low)\s*\n(.*?)(?=^### |\Z)", _moods, re.M | re.S))
MOOD_INSTRUCTIONS = {key: value.strip() for key, value in MOOD_INSTRUCTIONS.items()}
CRISIS_RESPONSE = _section(_aux, "自伤风险回复")
DANGER_RESPONSE = _section(_aux, "伤人风险回复")
MOOD_PROMPT = _section(_aux, "情绪分级")
CHECKIN_SYSTEM = _section(_aux, "情绪打卡")
CONSOLIDATE_PROMPT = _section(_aux, "记忆巩固")
RULES_ECHO = _section(_aux, "规则重申")
THREE_GOOD_SYSTEM = _section(_aux, "今日三件小事")
DAILY_SYSTEM_TEMPLATE = _section(_aux, "每日问候")


if __name__ == "__main__":
    rendered = SYSTEM_TEMPLATE.format(profile="{}", stage="反刍期", today="2026-12-06", mood_level="medium", mood_instruction=MOOD_INSTRUCTIONS["medium"])
    assert "晚风" in rendered
    assert set(MOOD_INSTRUCTIONS) == {"high", "medium", "low"}
    assert "{text}" in MOOD_PROMPT
    assert "rumination" in CONSOLIDATE_PROMPT
    assert "{today}" in DAILY_SYSTEM_TEMPLATE
    assert len(CRISIS_RESPONSE) > 50 and len(DANGER_RESPONSE) > 50
    print("prompts.py 自检通过：主提示词可渲染，辅助提示词完整。")
