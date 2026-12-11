"""Live card-table messages for tarot scenarios, written exactly as openwebui/tarot/tarot.js writes them.

A scenario fixes the spread, the cards in position order and, optionally, the question
the person types. Each table step becomes one user turn: the raw message 晚风 receives,
plus a short description of what the person did, which the simulated user and the
judges read instead of the raw block. Card pictures and meanings are read from tarot.js
so the eval cannot drift from what the table sends.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TAROT_JS = ROOT / "openwebui" / "tarot" / "tarot.js"
SPREADS = {
    "单牌": ["这一张"],
    "时间之河": ["来时的路", "此刻", "下一步"],
    "心事罗盘": ["放不下的事", "手边的支持", "卡住的地方", "可以试的一步"],
}
ENDINGS = {
    "ask": "想带着这件事翻牌。",
    "flip": "接着刚才的话聊聊这张牌。",
    "together": "把这几张连起来看看。",
    "close": "这局先到这儿。",
}


def load_cards(path=TAROT_JS):
    """Card name -> picture and meaning, as the shipped table defines them."""
    source = Path(path).read_text(encoding="utf-8")
    found = re.findall(r'name: "([^"]+)",\s*picture: "([^"]+)",\s*meaning: "([^"]+)"', source)
    return {name: {"picture": picture, "meaning": meaning} for name, picture, meaning in found}


def is_action(step):
    return str(step).split(" ", 1)[0] in ENDINGS


class LiveTable:
    """One round on the live table, replaying a scenario's steps in order."""

    def __init__(self, spread, cards, question="", deck=None):
        deck = deck if deck is not None else load_cards()
        if spread not in SPREADS:
            raise ValueError(f"unknown spread {spread!r}")
        self.roles = SPREADS[spread]
        cards = list(cards)
        if len(cards) != len(self.roles) or len(set(cards)) != len(cards):
            raise ValueError(f"{spread} needs {len(self.roles)} different cards, got {cards}")
        unknown = [name for name in cards if name not in deck]
        if unknown:
            raise ValueError(f"unknown cards {unknown}")
        question = " ".join(str(question or "").split())
        if len(question) > 60:
            raise ValueError("the table keeps at most 60 characters of the question")
        self.spread, self.cards, self.deck, self.question = spread, dict(zip(self.roles, cards)), deck, question
        self.revealed = []
        self.question_shown = False

    @classmethod
    def from_scenario(cls, table, deck=None):
        return cls(table["spread"], table["cards"], table.get("question", ""), deck)

    def _message(self, kind, body):
        lines = ["【晚风塔罗】"]
        if self.question:
            lines.append("想问的事：" + self.question)
        lines += ["玩法：边抽边聊", *body, ENDINGS[kind]]
        return "\n".join(lines)

    def _table_lines(self):
        shown = [f"{role} · {self.cards[role]}" for role in self.roles if role in self.revealed]
        return ["牌阵：" + self.spread, "桌上已翻：" + "、".join(shown)]

    def _asked_first(self):
        """A question typed but not sent separately goes out with the first card."""
        if self.question and not self.question_shown:
            self.question_shown = True
            return f"写下想问的事「{self.question}」，"
        return ""

    def act(self, step):
        """Message for 晚风 and what the person did, for one table step such as 'flip 此刻'."""
        kind, _, position = str(step).partition(" ")
        if kind == "ask":
            if not self.question or self.question_shown or self.revealed:
                raise ValueError("ask needs a question and comes before the first card")
            self.question_shown = True
            return self._message("ask", []), f"（在牌桌上写下想问的事「{self.question}」，点了「先说给晚风」）"
        if kind == "flip":
            position = position.strip() or (self.roles[0] if len(self.roles) == 1 else "")
            if position not in self.cards or position in self.revealed:
                raise ValueError(f"cannot flip {position!r} on {self.spread}")
            self.revealed.append(position)
            name = self.cards[position]
            card = self.deck[name]
            spread_line, table_line = self._table_lines()
            body = [spread_line, f"刚翻开：{position} · {name}", "画面：" + card["picture"], "牌义：" + card["meaning"],
                    f"本局进度：{len(self.revealed)}/{len(self.roles)}", table_line]
            # The table shows the same picture and meaning under the card.
            view = (f"（在牌桌上{self._asked_first()}翻开了「{position}」：{name}。"
                    f"牌上画着{card['picture']}。常说的是{card['meaning']}。）")
            return self._message("flip", body), view
        if kind in ("together", "close"):
            if len(self.revealed) != len(self.roles) or (kind == "together" and len(self.roles) == 1):
                raise ValueError(f"{kind} needs the whole {self.spread} on the table")
            label = "连起来看看" if kind == "together" else "这局到这儿"
            return self._message(kind, self._table_lines()), f"（在牌桌上点了「{label}」）"
        raise ValueError(f"unknown table step {step!r}")
