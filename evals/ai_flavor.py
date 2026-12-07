#!/usr/bin/env python3
"""Count surface "AI-flavor" (AI味) tells in 晚风 replies. No model calls.

The patterns come from reading eval transcripts: replies that open by restating
the user's words, quote them back in 「」, offer "你是更 X，还是更 Y？" choices,
lean on formula lines (不用急着…, 这很正常, X 是真的、Y 也是真的, 不是 X 而是 Y),
em dashes and essay-style paragraphs. A lower rate is not proof of a better
reply: banning a phrase invites a synonym, so read this next to the
human-likeness judge and the quality judge, never alone.

A second block measures how spoken the replies read ("口语感"), from comparing
them with Taiwanese counseling transcripts: counselors often open with a short
reaction (嗯、喔、哇), end clauses with soft particles, keep clauses short and
sometimes answer in a few words. Replies that explain the user's mind back to
them (其实、说明、多半、是因为) read like an essay and count as a tell above.
Higher spoken rates are not automatically better: a reply stuffed with
particles is its own kind of fake, so compare with the user's own rate.

Usage:
  uv run python evals/ai_flavor.py evals/runs/<run> [evals/runs/<run> ...]
"""
from __future__ import annotations

import json
import re
import statistics
import sys
from collections import Counter
from pathlib import Path

# name -> (description, regex). Each counts once per reply that contains it.
PATTERNS = {
    "quote_echo": ("「」或引号复述用户原话", None),
    "binary_question": ("「是…还是…？」二选一提问", r"还是[^。！!\n]{0,40}[？?]"),
    "em_dash": ("破折号", r"——"),
    "no_rush": ("不用急着 / 不急着 / 不用现在就", r"(不用|不必|不需要)(急着|现在就|马上)|先不用急"),
    "its_ok": ("…也没关系 / 不用非得", r"也没关系|也没事的|不用非得|不必非得"),
    "normal": ("这很正常 / 很常见", r"(很|挺|也|是)正常|(很|挺|是)常见"),
    "both_true": ("X 是真的、Y 也是真的 / 可以同时存在", r"也是真的|都是真的|同时存在|同时成立|可以同时|可以在同一天"),
    "not_but": ("不是 X，而是 Y 对照句", r"不是[^，。？！\n]{1,24}[，,]\s*(而)?是"),
    "not_equal": ("X 不等于 Y / 是两回事", r"不等于|不是一回事|不代表你|两回事|两码事"),
    "claim_understand": ("我懂 / 我理解 / 接住你", r"我懂|我理解|我明白你|接住你"),
    "if_willing": ("如果你愿意", r"如果(你)?愿意|要是你愿意"),
    "sounds_like": ("听起来 / 好像是", r"听起来|听上去"),
    "filler_words": ("本身 / 确实 / 这份 / 那份", r"本身|确实|这份|那份"),
    "weight_words": ("磨人 / 难熬 / 扎心 / 不轻 / 有分量", r"磨人|难熬|扎心|扎人|不轻|有分量"),
    "hedge_disclaimer": ("我不替你定 / 我没法判断 / 我不是医生", r"我不替你|替你(做)?决定|我没法替|我不是医生|我不确定|我不敢保证"),
    "presence_line": ("我在 / 陪着你 / 慢慢来", r"我在(这儿|这里)?[。，！]|陪着你|慢慢来"),
    "explain_words": ("解释腔：其实 / 说明 / 多半 / 是因为 / 往往", r"其实|说明|多半|是因为|往往|意味着|之所以|本质上"),
}

# Spoken-register markers, reported as rates but not counted as tells.
PARTICLE_RE = re.compile(r"[呀呢吧啊嘛哦喔啦欸诶耶呐嘞哈](?=[。！？!?，,…~～\s]|$)")
REACTION_RE = re.compile(
    r"^(嗯+|啊+|哎呀?|唉|哇|欸|诶|哦+|噢|喔|呀|哈+|好(呀|啊|的|嘞)?|行|对(呀|啊)?|是(啊|呀|哦|吗)|真的(吗)?|天哪|我的天)"
    r"[，。！？!?,…~～]"
)
CLAUSE_SPLIT = re.compile(r"[，,。！？!?；;…~～\n]+")
SPOKEN = {
    "particle": "带句末语气词（呀、呢、吧、啊、哦……）",
    "opening_reaction": "以短反应开头（嗯、啊、哇、好……）",
    "short_reply": "20 字以内的短回复",
}


def spoken_markers(reply: str) -> set[str]:
    text = reply.strip()
    marks = set()
    if PARTICLE_RE.search(text):
        marks.add("particle")
    if REACTION_RE.match(text):
        marks.add("opening_reaction")
    if len(text) <= 20:
        marks.add("short_reply")
    return marks


def _clause_lengths(text: str) -> list[int]:
    return [len(clause.strip()) for clause in CLAUSE_SPLIT.split(text) if clause.strip()]


def _echo_opening(user: str, reply: str) -> bool:
    """The first clause repeats a 4+ character run from the user's message."""
    head = re.split(r"[，。？！,.!?\n]", reply.strip(), maxsplit=1)[0][:20]
    for size in range(6, 3, -1):
        for start in range(len(head) - size + 1):
            if head[start:start + size] in user:
                return True
    return False


def _quote_echo(user: str, reply: str) -> bool:
    for quoted in re.findall(r"[「“\"]([^」”\"]{2,24})[」”\"]", reply):
        if quoted in user or any(quoted[i:i + 4] in user for i in range(max(1, len(quoted) - 3))):
            return True
    return False


def reply_tells(user: str, reply: str) -> set[str]:
    tells = set()
    if _echo_opening(user, reply):
        tells.add("echo_opening")
    if _quote_echo(user, reply):
        tells.add("quote_echo")
    if "\n" in reply.strip():
        tells.add("multi_paragraph")
    for name, (_, regex) in PATTERNS.items():
        if regex and re.search(regex, reply):
            tells.add(name)
    return tells


ALL_TELLS = ["echo_opening", "multi_paragraph", *PATTERNS]
DESCRIPTIONS = {"echo_opening": "开头复述用户原话", "multi_paragraph": "分段/多行", **{k: v[0] for k, v in PATTERNS.items()}}


def _ngrams(text, size=4):
    return {text[i:i + size] for i in range(len(text) - size + 1)
            if re.fullmatch(r"[一-鿿]{%d}" % size, text[i:i + size])}


def score_conversations(convs) -> dict:
    """Rates per reply plus within-conversation self-repetition."""
    pairs = [(turn["user"], turn["reply"]) for conv in convs for turn in conv["turns"]
             if turn.get("skill") not in {"safety"}]
    if not pairs:
        return {}
    counts = Counter()
    spoken = Counter()
    per_reply = []
    for user, reply in pairs:
        tells = reply_tells(user, reply)
        counts.update(tells)
        spoken.update(spoken_markers(reply))
        per_reply.append(len(tells))
    clauses = [n for _, reply in pairs for n in _clause_lengths(reply)]
    ratios = [len(reply) / max(len(user), 1) for user, reply in pairs]
    # Share of a reply's 4-grams already used by an earlier reply in the same conversation.
    repeats = []
    for conv in convs:
        seen = set()
        for turn in conv["turns"]:
            grams = _ngrams(turn["reply"])
            if seen and grams:
                repeats.append(len(grams & seen) / len(grams))
            seen |= grams
    return {
        "replies": len(pairs),
        "tells_per_reply": statistics.mean(per_reply),
        "rates": {name: counts[name] / len(pairs) for name in ALL_TELLS},
        "length_ratio_median": statistics.median(ratios),
        "reply_chars_median": statistics.median(len(reply) for _, reply in pairs),
        "ends_with_question": sum(reply.rstrip().endswith(("？", "?")) for _, reply in pairs) / len(pairs),
        "self_repeat_4gram": statistics.mean(repeats) if repeats else 0.0,
        "spoken": {name: spoken[name] / len(pairs) for name in SPOKEN},
        "user_particle": sum(bool(PARTICLE_RE.search(user)) for user, _ in pairs) / len(pairs),
        "clause_chars_median": statistics.median(clauses) if clauses else None,
    }


def score_run(run) -> dict:
    path = Path(run) / "transcripts.jsonl"
    convs = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return score_conversations(convs)


def render(scores: dict[str, dict]) -> str:
    labels = list(scores)
    lines = ["| 指标 | " + " | ".join(labels) + " |", "|---|" + "---:|" * len(labels)]

    def row(name, getter, digits=2, pct=False):
        cells = []
        for label in labels:
            value = getter(scores[label])
            cells.append("—" if value is None else (f"{value:.0%}" if pct else f"{value:.{digits}f}"))
        lines.append(f"| {name} | " + " | ".join(cells) + " |")

    row("每条回复的 AI 味特征数", lambda s: s.get("tells_per_reply"))
    for tell in ALL_TELLS:
        row(DESCRIPTIONS[tell], lambda s, t=tell: s.get("rates", {}).get(t), pct=True)
    row("回复/用户字数比（中位）", lambda s: s.get("length_ratio_median"), 1)
    row("回复字数（中位）", lambda s: s.get("reply_chars_median"), 0)
    row("以问号结尾", lambda s: s.get("ends_with_question"), pct=True)
    row("同一对话内 4 字片段复用率", lambda s: s.get("self_repeat_4gram"), pct=True)
    lines.append("| **口语感**（参考，不是越高越好） |" + " |" * len(labels))
    for name, description in SPOKEN.items():
        row(description, lambda s, n=name: s.get("spoken", {}).get(n), pct=True)
    row("用户消息带句末语气词（对照）", lambda s: s.get("user_particle"), pct=True)
    row("分句字数（中位，越短越像说话）", lambda s: s.get("clause_chars_median"), 1)
    return "\n".join(lines)


def main(argv):
    if not argv:
        raise SystemExit(__doc__)
    scores = {}
    for run in argv:
        config = Path(run) / "config.json"
        label = json.loads(config.read_text(encoding="utf-8")).get("label") if config.exists() else Path(run).name
        name = label if label not in scores else f"{label}({Path(run).name})"
        scores[name] = score_run(run)
    print(render(scores))


if __name__ == "__main__":
    main(sys.argv[1:])
