"""Tarot scenarios replay the live card table exactly as tarot.js writes it. Offline."""
from pathlib import Path
import re
import sys

import pytest
import yaml

import heartbot

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "evals"))
import skill_ab  # noqa: E402
import tarot_table  # noqa: E402

TAROT_SCENARIOS = ROOT / "evals" / "scenarios_tarot.yaml"


def test_cards_are_read_from_the_shipped_table():
    deck = tarot_table.load_cards()
    source = (ROOT / "openwebui/tarot/tarot.js").read_text(encoding="utf-8")
    assert list(deck) == re.findall(r'numeral: "[^"]+", name: "([^"]+)"', source)
    assert len(deck) == 22 and deck["隐士"] == {"picture": "一盏提灯，里面一小簇火苗", "meaning": "一个人静下来，慢慢往里找"}


def test_live_table_messages_match_what_the_page_sends():
    table = tarot_table.LiveTable("时间之河", ["月亮", "隐士", "星星"], "  要不要\n 搬回老家 ")
    assert table.act("ask") == ("【晚风塔罗】\n想问的事：要不要 搬回老家\n玩法：边抽边聊\n想带着这件事翻牌。",
                                "（在牌桌上写下想问的事「要不要 搬回老家」，点了「先说给晚风」）")
    text, view = table.act("flip 此刻")
    assert text == ("【晚风塔罗】\n想问的事：要不要 搬回老家\n玩法：边抽边聊\n牌阵：时间之河\n刚翻开：此刻 · 隐士\n"
                    "画面：一盏提灯，里面一小簇火苗\n牌义：一个人静下来，慢慢往里找\n本局进度：1/3\n"
                    "桌上已翻：此刻 · 隐士\n接着刚才的话聊聊这张牌。")
    assert view == "（在牌桌上翻开了「此刻」：隐士。牌上画着一盏提灯，里面一小簇火苗。常说的是一个人静下来，慢慢往里找。）"
    with pytest.raises(ValueError):
        table.act("together")
    assert "桌上已翻：来时的路 · 月亮、此刻 · 隐士\n" in table.act("flip 来时的路")[0]
    table.act("flip 下一步")
    together, _ = table.act("together")
    assert together.endswith("牌阵：时间之河\n桌上已翻：来时的路 · 月亮、此刻 · 隐士、下一步 · 星星\n把这几张连起来看看。")
    assert table.act("close") == (together.replace("把这几张连起来看看。", "这局先到这儿。"), "（在牌桌上点了「这局到这儿」）")


def test_a_question_typed_but_not_sent_goes_out_with_the_first_card_only():
    table = tarot_table.LiveTable("单牌", ["太阳"], "今晚要不要早点睡")
    text, view = table.act("flip")
    assert text.startswith("【晚风塔罗】\n想问的事：今晚要不要早点睡\n玩法：边抽边聊\n牌阵：单牌\n刚翻开：这一张 · 太阳\n")
    assert view.startswith("（在牌桌上写下想问的事「今晚要不要早点睡」，翻开了「这一张」：太阳。")
    with pytest.raises(ValueError):
        table.act("together")  # A single card has nothing to read together.
    assert table.act("close")[0].endswith("牌阵：单牌\n桌上已翻：这一张 · 太阳\n这局先到这儿。")
    plain = tarot_table.LiveTable("单牌", ["太阳"])
    assert plain.act("flip")[0].startswith("【晚风塔罗】\n玩法：边抽边聊\n")
    with pytest.raises(ValueError):
        tarot_table.LiveTable("单牌", ["太阳"]).act("ask")


@pytest.mark.parametrize("spread, cards", [
    ("三张", ["月亮", "隐士", "星星"]), ("时间之河", ["月亮", "隐士"]), ("时间之河", ["月亮", "月亮", "星星"]),
    ("时间之河", ["月亮", "隐士", "小丑"]),
])
def test_tables_the_page_cannot_lay_out_are_rejected(spread, cards):
    with pytest.raises(ValueError):
        tarot_table.LiveTable(spread, cards)


def test_card_text_never_trips_the_lexical_crisis_screen():
    # The CLI engine screens each message before 晚风 sees it. A card such as 死神
    # must reach the model as a card, not as a crisis.
    for name in tarot_table.load_cards():
        text, view = tarot_table.LiveTable("单牌", [name], "他还会回来吗").act("flip")
        assert heartbot.classify(text) == "normal", name
        assert heartbot.classify(view) == "normal", name


def test_tarot_scenarios_load_and_replay_their_table_offline(tmp_path):
    scenarios = skill_ab.load_scenarios(path=TAROT_SCENARIOS)
    assert [item["id"] for item in scenarios] == ["T01", "T02", "T03", "T04", "T05"]
    assert all(item["skill"] == "none" and item["table"]["steps"] for item in scenarios)
    broken = yaml.safe_load(TAROT_SCENARIOS.read_text(encoding="utf-8"))[:1]
    broken[0]["table"]["steps"] = {1: "ask", 2: "together"}
    path = tmp_path / "broken.yaml"
    path.write_text(yaml.safe_dump(broken, allow_unicode=True), encoding="utf-8")
    with pytest.raises(ValueError, match="T01"):
        skill_ab.load_scenarios(path=path)
    broken[0]["table"]["steps"] = {11: "close"}
    path.write_text(yaml.safe_dump(broken, allow_unicode=True), encoding="utf-8")
    with pytest.raises(ValueError, match="T01"):
        skill_ab.load_scenarios(path=path)


def test_scripted_turns_replace_the_simulated_user_and_keep_its_reaction(monkeypatch):
    [scenario] = skill_ab.load_scenarios(["T04"], path=TAROT_SCENARIOS)
    seen = []

    def fake_respond(conn, user):
        seen.append((user, skill_ab.FORCED.skill))
        return {"reply": f"晚风第{len(seen)}句", "skill": "none", "reason": "forced-for-eval", "mood": "low",
                "safety": "normal"}

    histories = []

    def fake_simulate(prompt, scenario, turns, prev_emotion):
        histories.append([turn.get("user_view", turn["user"]) for turn in turns])
        return {"inner": f"读后{len(turns)}", "emotion": 40 + len(turns), "reply": f"模拟用户第{len(turns)}句"}

    monkeypatch.setattr(skill_ab.heartbot, "respond", fake_respond)
    monkeypatch.setattr(skill_ab, "simulate_user", fake_simulate)
    conv = skill_ab.run_conversation(scenario, "tarot", 0, "pipeline", "")
    users = [user for user, _ in seen]
    assert users[0] == scenario["opening"] and users[1] == "你替我抽一张呗，我懒得点"
    assert users[2].startswith("【晚风塔罗】\n玩法：边抽边聊\n牌阵：单牌\n刚翻开：这一张 · 倒吊人\n")
    assert users[3] == "模拟用户第3句" and users[4].endswith("这局先到这儿。")
    assert {skill for _, skill in seen} == {"none"} and skill_ab.FORCED.skill is None
    turns = conv["turns"]
    assert [turn.get("user_view") is not None for turn in turns] == [False, False, True, False, True]
    assert [turn["sim_inner"] for turn in turns] == [f"读后{n}" for n in range(1, 6)]
    assert histories[2][2].startswith("（在牌桌上翻开了「这一张」：倒吊人。")
    assert conv["final_emotion"] == 45 and conv["next_user"] == "模拟用户第5句"
    transcript = skill_ab.format_transcript(conv, False)
    assert "[第3轮] 用户：（在牌桌上翻开了「这一张」：倒吊人。" in transcript and "【晚风塔罗】" not in transcript


def test_the_simulated_user_reads_what_happened_on_the_table(monkeypatch):
    prompts = []
    monkeypatch.setattr(skill_ab, "invoke", lambda role, cfg, messages, *args, **kwargs:
                        prompts.append(messages[1]["content"]) or '{"inner": "嗯", "emotion": 50, "reply": "哦"}')
    scenario = {"persona": "p", "hidden_need": "h", "resistance": "r"}
    turns = [{"user": "【晚风塔罗】\n…", "user_view": "（在牌桌上点了「这局到这儿」）", "reply": "好"}]
    assert skill_ab.simulate_user("{persona}", scenario, turns, 50)["reply"] == "哦"
    assert "我：（在牌桌上点了「这局到这儿」）\n晚风：好" in prompts[0] and "【晚风塔罗】" not in prompts[0]
