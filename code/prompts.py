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


def parse_prompt_set(system_text, aux_text):
    """Every prompt constant from the two source files; evals swap whole sets."""
    moods = _section(aux_text, "情绪分层指令")
    mood_map = dict(re.findall(r"^### (high|medium|low)\s*\n(.*?)(?=^### |\Z)", moods, re.M | re.S))
    return {
        "SYSTEM_TEMPLATE": _strip_doc_header(system_text),
        "MOOD_INSTRUCTIONS": {key: value.strip() for key, value in mood_map.items()},
        "CRISIS_RESPONSE": _section(aux_text, "自伤风险回复"),
        "DANGER_RESPONSE": _section(aux_text, "伤人风险回复"),
        "MOOD_PROMPT": _section(aux_text, "情绪分级"),
        "CHECKIN_SYSTEM": _section(aux_text, "情绪打卡"),
        "CONSOLIDATE_PROMPT": _section(aux_text, "记忆巩固"),
        "RULES_ECHO": _section(aux_text, "规则重申"),
        "THREE_GOOD_SYSTEM": _section(aux_text, "今日三件小事"),
        "DAILY_SYSTEM_TEMPLATE": _section(aux_text, "每日问候"),
    }


def memory_rules(aux_text=None):
    """The Open WebUI memory extraction prompt; kept out of parse_prompt_set so
    evals can still load auxiliary prompts from refs that predate it."""
    return _section(aux_text if aux_text is not None else _read("auxiliary_prompts.md"), "记忆整理")


_SET = parse_prompt_set(_read("system_wanfeng.md"), _read("auxiliary_prompts.md"))
SYSTEM_TEMPLATE = _SET["SYSTEM_TEMPLATE"]
MOOD_INSTRUCTIONS = _SET["MOOD_INSTRUCTIONS"]
CRISIS_RESPONSE = _SET["CRISIS_RESPONSE"]
DANGER_RESPONSE = _SET["DANGER_RESPONSE"]
MOOD_PROMPT = _SET["MOOD_PROMPT"]
CHECKIN_SYSTEM = _SET["CHECKIN_SYSTEM"]
CONSOLIDATE_PROMPT = _SET["CONSOLIDATE_PROMPT"]
RULES_ECHO = _SET["RULES_ECHO"]
THREE_GOOD_SYSTEM = _SET["THREE_GOOD_SYSTEM"]
DAILY_SYSTEM_TEMPLATE = _SET["DAILY_SYSTEM_TEMPLATE"]


if __name__ == "__main__":
    rendered = SYSTEM_TEMPLATE.format(profile="{}", stage="反刍期", today="2026-12-06", mood_level="medium", mood_instruction=MOOD_INSTRUCTIONS["medium"])
    assert "晚风" in rendered
    assert set(MOOD_INSTRUCTIONS) == {"high", "medium", "low"}
    assert "{text}" in MOOD_PROMPT
    assert "rumination" in CONSOLIDATE_PROMPT
    assert "{today}" in DAILY_SYSTEM_TEMPLATE
    assert len(CRISIS_RESPONSE) > 50 and len(DANGER_RESPONSE) > 50
    print("prompts.py 自检通过：主提示词可渲染，辅助提示词完整。")
