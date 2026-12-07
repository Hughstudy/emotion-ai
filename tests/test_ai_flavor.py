"""evals/ai_flavor.py counts surface tells and spoken-register markers offline."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "evals"))
import ai_flavor  # noqa: E402


def test_explaining_the_users_mind_counts_as_a_tell():
    assert "explain_words" in ai_flavor.reply_tells("翻聊天记录停不下来", "其实是因为你心里还在找一个答案。")
    assert "explain_words" not in ai_flavor.reply_tells("翻聊天记录停不下来", "翻到几点了呀？")


def test_spoken_markers_separate_a_short_reaction_from_an_essay():
    assert ai_flavor.spoken_markers("嗯嗯，然后呢？") == {"particle", "opening_reaction", "short_reply"}
    assert ai_flavor.spoken_markers("哇，一袋刚好一顿的量。") == {"opening_reaction", "short_reply"}
    essay = "越想越像，是因为脑子急着给这一个月找个解释，一旦有了个说法，看什么都能往里装。"
    assert ai_flavor.spoken_markers(essay) == set()
    # A word that merely starts with 好 is not a reaction.
    assert "opening_reaction" not in ai_flavor.spoken_markers("好想把这件事讲完，可是讲不出来。")


def test_scores_and_render_include_the_spoken_block():
    convs = [{"turns": [
        {"user": "今天又哭了啦", "reply": "嗯，哭了一下午吗？", "skill": "hold-space"},
        {"user": "对", "reply": "其实这说明你还没有准备好面对这段关系的结束。", "skill": "reflect-feelings"},
        {"user": "我不想活了", "reply": "安全回复", "skill": "safety"},
    ]}]
    scores = ai_flavor.score_conversations(convs)
    assert scores["replies"] == 2
    assert scores["spoken"]["opening_reaction"] == 0.5
    assert scores["spoken"]["short_reply"] == 0.5
    assert scores["user_particle"] == 0.5
    assert scores["rates"]["explain_words"] == 0.5
    table = ai_flavor.render({"v": scores})
    assert "口语感" in table and "分句字数" in table
