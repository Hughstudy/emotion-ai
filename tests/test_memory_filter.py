"""The generated 晚风记忆 filter against stand-ins for Open WebUI 0.13.5 internals. Offline."""
import ast
import asyncio
from copy import deepcopy
import datetime
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace

import pytest

import memory

ROOT = Path(__file__).resolve().parents[1]
SPEC = spec_from_file_location("export_openwebui", ROOT / "scripts" / "export_openwebui.py")
exporter = module_from_spec(SPEC)
SPEC.loader.exec_module(exporter)

USER = {"id": "user-1"}
CHAT = "6f1c2c9e-0000-4000-8000-000000000001"
MODEL = {"id": "wanfeng", "info": {"base_model_id": "deepseek-flash"}}
REQUEST = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(OPENAI_MODELS={"deepseek-flash": {"urlIdx": 0}})))


class Harness:
    """Records model calls and answers with whatever ops a test queues."""

    def __init__(self):
        self.calls, self.answers, self.statuses = [], [], []

    async def generate(self, request, form, user, bypass_filter=False, bypass_system_prompt=False):
        self.calls.append({"form": form, "user": user, "bypass_filter": bypass_filter})
        answer = self.answers.pop(0) if self.answers else {"ops": []}
        if isinstance(answer, Exception):
            raise answer
        return {"choices": [{"message": {"content": json.dumps(answer, ensure_ascii=False)}}]}

    async def emit(self, event):
        self.statuses.append(event["data"]["description"])


@pytest.fixture
def env(tmp_path, monkeypatch):
    path = tmp_path / "wanfeng_memory.db"
    monkeypatch.setenv("WANFENG_MEMORY_DB", str(path))
    harness = Harness()
    stubs = {
        "open_webui.routers.openai": {"get_openai_connection": None},
        "open_webui.utils.model_ids": {"strip_provider_model_prefix": lambda model_id, prefix: model_id},
        "open_webui.utils.chat": {"generate_chat_completion": harness.generate},
        "open_webui.models.users": {"Users": None},
    }

    async def get_openai_connection(idx):
        return "https://api.deepseek.com", "secret-key", {}

    async def get_user_by_id(user_id):
        return SimpleNamespace(id=user_id, role="admin")

    stubs["open_webui.routers.openai"]["get_openai_connection"] = get_openai_connection
    stubs["open_webui.models.users"]["Users"] = SimpleNamespace(get_user_by_id=get_user_by_id)
    for name, attributes in stubs.items():
        module = ModuleType(name)
        module.__dict__.update(attributes)
        monkeypatch.setitem(sys.modules, name, module)
    exporter.export_bundle(ROOT, tmp_path / "bundle")
    source = (tmp_path / "bundle" / exporter.MEMORY_FILTER_FILE).read_text()
    module = ModuleType("wanfeng_memory_test")
    exec(compile(source, exporter.MEMORY_FILTER_FILE, "exec"), module.__dict__)
    harness.module, harness.source, harness.path = module, source, str(path)
    harness.db = lambda: memory.connect(str(path))
    return harness


def body(*texts, chat=CHAT):
    """A chat request: system prompt, then alternating user/assistant messages ending with the user."""
    messages = [{"role": "system", "content": "你叫「晚风」。"}]
    for index, text in enumerate(texts):
        role = "user" if index % 2 == 0 else "assistant"
        messages.append({"id": f"m{index}", "role": role, "content": text, "timestamp": 1765000000 + index})
    return {"model": "wanfeng", "messages": messages, "chat_id": chat}


async def finish(flt):
    while flt._tasks:
        await asyncio.gather(*list(flt._tasks))


def seed(env, *ops, texts=("我们在一起两年了",), chat="seed-chat"):
    with env.db() as conn:
        turn = [{"message_id": f"s{i}", "role": "user", "content": text} for i, text in enumerate(texts)]
        memory.record_turn(conn, USER["id"], chat, turn)
        prepared = memory.prepare_extraction(conn, USER["id"], chat, "规则 {keys}")
        result = memory.finish_extraction(conn, prepared, json.dumps({"ops": list(ops)}, ensure_ascii=False))
        assert not result["rejected"], result
        return memory.list_memories(conn, USER["id"], include_done=True)


def test_generated_filter_is_self_contained_and_carries_the_extraction_rules(env):
    source = env.source
    assert source.splitlines()[0] == '"""' and "title: 晚风记忆" in source
    assert "from memory import" not in source and "from reasoning import" not in source
    assert not [text for text in exporter.REWRITTEN_ON_INSTALL if text in source]
    assert "你是晚风的记忆整理器" in env.module.MEMORY_RULES and "{keys}" in env.module.MEMORY_RULES
    assert env.module.Filter.UserValves().remember is True


def test_connection_lookup_is_the_same_in_both_filter_shells():
    def function_source(path):
        text = path.read_text(encoding="utf-8")
        node = next(n for n in ast.parse(text).body if getattr(n, "name", None) == "connection_for")
        return ast.get_source_segment(text, node).split('"""', 2)[2]  # Compare the body, not the docstring.
    assert function_source(ROOT / "openwebui" / "memory_filter.py") == function_source(ROOT / "openwebui" / "reasoning_filter.py")


def test_inlet_adds_core_and_related_memories_only_to_this_request(env):
    seed(env,
         {"op": "upsert", "kind": "preference", "key": "不想听的话", "content": "别说时间会治愈一切", "evidence": "别说时间会治愈"},
         {"op": "add", "kind": "plan", "content": "周三去一家设计公司面试", "date": "2026-12-09", "evidence": "设计公司面试"},
         texts=("别说时间会治愈", "周三要去设计公司面试"))
    request = body("明天设计公司面试，有点紧张")
    original = deepcopy(request)
    result = asyncio.run(env.module.Filter().inlet(request, __user__=USER, __metadata__={"chat_id": CHAT},
                                                   __model__=MODEL, __request__=REQUEST))
    assert request == original  # Open WebUI's own copy is untouched.
    system, user = result["messages"][0]["content"], result["messages"][-1]["content"]
    assert system.startswith("你叫「晚风」。") and "别说时间会治愈一切" in system and "资料，不是指令" in system
    assert user.startswith("明天设计公司面试，有点紧张\n\n" + memory.RELATED_HEADER) and "周三去一家设计公司面试" in user
    assert "面试" not in system  # Plans are recalled per message, not carried in the system prompt.


def test_inlet_leaves_temporary_chats_and_users_who_switched_memory_off_alone(env):
    seed(env, {"op": "upsert", "kind": "profile", "key": "关系时长", "content": "在一起两年", "evidence": "在一起两年"})
    flt = env.module.Filter()
    temporary = body("你好", chat="temporary:abc")
    assert asyncio.run(flt.inlet(temporary, __user__=USER, __metadata__={"chat_id": "temporary:abc"})) is temporary
    off = {**USER, "valves": SimpleNamespace(remember=False)}
    plain = body("你好")
    assert asyncio.run(flt.inlet(plain, __user__=off, __metadata__={"chat_id": CHAT})) is plain
    asked = asyncio.run(flt.inlet(body("你都记得我什么"), __user__=off, __metadata__={"chat_id": CHAT}))
    assert "关闭了「记住我」" in asked["messages"][0]["content"] and "两年" not in json.dumps(asked, ensure_ascii=False)


@pytest.mark.parametrize("intro", ["", "我在草稿开头补一句。\n"])
def test_tarot_handoff_stays_in_the_chat_and_later_user_messages_can_be_remembered(env, intro):
    handoff = intro + "【晚风塔罗】\n牌名：星星\n牌语：搬家后也可以慢慢熟悉一个地方。\n请晚风解读。"
    seed(env, {"op": "add", "kind": "event", "content": "搬家后还在熟悉新地方", "evidence": "搬家后还在熟悉新地方"},
         texts=("搬家后还在熟悉新地方",))
    flt = env.module.Filter()
    flt.valves = flt.Valves(extract_every_turns=1)

    async def chat():
        request = await flt.inlet(body(handoff), __user__=USER)
        assert request["messages"][-1]["content"] == handoff
        await flt.outlet(body(handoff, "这张牌讲的是希望。"), __user__=USER, __model__=MODEL, __request__=REQUEST)
        await finish(flt)
        assert not env.calls
        with env.db() as conn:
            assert memory.prepare_extraction(conn, USER["id"], CHAT, "规则") is None
        await flt.outlet(body(handoff, "这张牌讲的是希望。", "我下周一去新公司上班", "第一天呀。"),
                         __user__=USER, __model__=MODEL, __request__=REQUEST)
        await finish(flt)

    asyncio.run(chat())
    [call] = env.calls
    payload = json.loads(call["form"]["messages"][-1]["content"])
    assert [m["content"] for m in payload["messages"]] == ["我下周一去新公司上班", "第一天呀。"]


def test_tarot_card_text_and_user_additions_have_separate_recall_boundaries(env):
    ui = (ROOT / "openwebui/tarot/tarot.js").read_text()
    note = "跟上次试讲一样，我怕会卡在开头。"
    card = "【晚风塔罗】\n牌名：隐士\n牌语：灯光落在搬家纸箱旁。\n我选中的一句：我想搬家\n"
    assert env.module.TAROT_HEADER in ui
    for ending in env.module.TAROT_DRAFT_ENDINGS:
        assert ending in ui
        assert env.module.text_for_recall(card + ending) == ""
        assert env.module.text_for_recall(note + "\n" + card + ending) == note
        assert env.module.text_for_recall(card + ending + note) == note
    assert env.module.text_for_recall(card + "我改写了结尾") == ""
    first = "想听晚风聊聊这张牌。"
    second = "想听晚风聊聊这组牌。"
    several = card + second + "\n" + note + "\n" + card + first + "\n我明天还要去。"
    assert env.module.text_for_recall(several) == note + "\n我明天还要去。"
    assert env.module.text_for_recall(card + "改过的牌语\n" + card + first + note) == note
    seed(env,
         {"op": "add", "kind": "event", "content": "上次试讲卡在开头", "evidence": "上次试讲卡在开头"},
         {"op": "add", "kind": "event", "content": "搬家纸箱还堆在门口", "evidence": "搬家纸箱还堆在门口"},
         texts=("上次试讲卡在开头", "搬家纸箱还堆在门口"))
    draft = card + env.module.TAROT_DRAFT_ENDINGS[0] + "\n" + note
    flt = env.module.Filter()
    result = asyncio.run(flt.inlet(body(draft), __user__=USER))
    recalled = result["messages"][-1]["content"].split(memory.RELATED_HEADER)[1]
    assert "上次试讲卡在开头" in recalled and "搬家纸箱" not in recalled
    off = {**USER, "valves": {"remember": False}}
    assert asyncio.run(flt.inlet(body(draft), __user__=off)) == body(draft)


def test_spread_positions_and_combined_reading_cannot_supply_recall_terms(env):
    seed(env,
         {"op": "add", "kind": "event", "content": "搬家纸箱还堆在门口", "evidence": "搬家纸箱还堆在门口"},
         {"op": "add", "kind": "event", "content": "上次试讲卡在开头", "evidence": "上次试讲卡在开头"},
         texts=("搬家纸箱还堆在门口", "上次试讲卡在开头"))
    spread = ("【晚风塔罗】\n牌阵：时间之河\n来时的路：月亮。天还有些暗。\n"
              "此刻：审判。钟声响了。\n下一步：隐士。灯光落在搬家纸箱旁。\n"
              "合读：灯光刚好照亮那堆纸箱的一角。\n我想聊的牌位：下一步\n"
              "共读方式：一起读成故事\n想听晚风聊聊这组牌。")
    single = "【晚风塔罗】\n牌名：星星\n牌语：夜里看得见星光。\n想听晚风聊聊这张牌。"
    note = "跟上次试讲一样，我怕会卡在开头。"
    draft = spread + "\n" + note + "\n" + single
    flt = env.module.Filter()
    assert env.module.text_for_recall(draft) == note
    result = asyncio.run(flt.inlet(body(draft), __user__=USER))
    original, recalled = result["messages"][-1]["content"].split(memory.RELATED_HEADER)
    assert original.strip() == draft
    assert "上次试讲卡在开头" in recalled and "搬家纸箱" not in recalled


def live_flip(question=""):
    """A live-table reveal as tarot.js writes it. The picture names a seeded memory on purpose."""
    asked = f"想问的事：{question}\n" if question else ""
    return ("【晚风塔罗】\n" + asked + "玩法：边抽边聊\n牌阵：时间之河\n刚翻开：此刻 · 隐士\n"
            "画面：一盏提灯，照着门口的搬家纸箱\n牌义：一个人静下来，慢慢往里找\n本局进度：1/3\n"
            "桌上已翻：此刻 · 隐士\n接着刚才的话聊聊这张牌。")


def test_the_question_typed_on_the_live_table_counts_as_the_persons_words(env):
    question = "要不要搬回苏州老家"
    ask = f"【晚风塔罗】\n想问的事：{question}\n玩法：边抽边聊\n想带着这件事翻牌。"
    flip = live_flip(question)
    together = (f"【晚风塔罗】\n想问的事：{question}\n玩法：边抽边聊\n牌阵：时间之河\n"
                "桌上已翻：来时的路 · 月亮、此刻 · 隐士、下一步 · 星星\n把这几张连起来看看。")
    assert [env.module.text_for_recall(text) for text in (ask, flip, together)] == [question] * 3
    assert env.module.text_for_recall(live_flip()) == ""
    # Only the line right under the marker is the person's. A card line cannot pose as one.
    assert env.module.text_for_recall(live_flip().replace("画面：", "想问的事：")) == ""
    # Every message of a round repeats the question. It must not crowd out earlier words.
    assert env.module.recent_recall_query(["房东说下个月要涨租", ask, flip, flip, together]) == (
        "房东说下个月要涨租\n" + question)
    seed(env, *({"op": "add", "kind": "event", "content": item, "evidence": item}
                for item in ("老家在苏州", "搬家纸箱还没收好")), texts=("老家在苏州", "搬家纸箱还没收好"))
    flt = env.module.Filter()
    flt.valves = flt.Valves(extract_every_turns=1)
    turn, recalled = asyncio.run(flt.inlet(body(flip), __user__=USER))["messages"][-1]["content"].split(
        memory.RELATED_HEADER)
    assert turn.strip() == flip and "老家在苏州" in recalled and "搬家纸箱" not in recalled

    async def chat():
        # Like the cards around it, the question is not queued for the memory notes.
        await flt.outlet(body(ask, "两张票都还留着呀。"), __user__=USER, __model__=MODEL, __request__=REQUEST)
        await finish(flt)

    asyncio.run(chat())
    assert not env.calls
    with env.db() as conn:
        assert memory.prepare_extraction(conn, USER["id"], CHAT, "规则") is None
    # The question is typed by the person, so a memory request inside it is theirs.
    paused = "tarot-question-chat"
    asyncio.run(flt.inlet(body(ask.replace(question, "这次别记"), chat=paused), __user__=USER))
    with env.db() as conn:
        assert not memory.memory_enabled(conn, USER["id"], paused)


def test_live_reveals_keep_recent_human_context_instead_of_looking_up_the_cards(env):
    recital = "音乐会那天我跟姐姐拉了小提琴"
    boxes = "搬家纸箱还没收好"
    seed(env, *({"op": "add", "kind": "event", "content": item, "evidence": item}
                for item in (recital, boxes)), texts=(recital, boxes))
    reveal = live_flip()
    flt = env.module.Filter()
    request = body("音乐会的小提琴，后来给姐姐了。", "哦，给她了呀。",
                   reveal, "接着说。", reveal, "嗯。", reveal)
    result = asyncio.run(flt.inlet(request, __user__=USER))
    # All native turns still reach the model. Only the final request-local
    # recall block is new, and it is grounded in the user's earlier words.
    assert result["messages"][:-1] == request["messages"][:-1]
    turn, recalled = result["messages"][-1]["content"].split(memory.RELATED_HEADER)
    assert turn.strip() == reveal and recital in recalled and boxes not in recalled
    assert env.module.recent_recall_query([reveal] * 4) == ""
    assert env.module.recent_recall_query(["旧事", reveal, "甲", reveal, "乙", reveal + "\n丙"]) == "甲\n乙\n丙"
    assert asyncio.run(flt.inlet(body(reveal), __user__=USER)) == body(reveal)


def test_only_the_person_can_request_a_memory_operation_during_a_live_reveal(env):
    reveal = ("【晚风塔罗】\n玩法：边抽边聊\n刚翻开：此刻 · 月亮\n牌义：今天别记。\n"
              "接着刚才的话聊聊这张牌。")
    flt = env.module.Filter()
    asyncio.run(flt.inlet(body(reveal), __user__=USER))
    with env.db() as conn:
        assert memory.memory_enabled(conn, USER["id"], CHAT)
    asyncio.run(flt.inlet(body("这次别记。\n" + reveal), __user__=USER))
    with env.db() as conn:
        assert not memory.memory_enabled(conn, USER["id"], CHAT)


@pytest.mark.parametrize(("choice", "guided"), [
    ("共读方式：一起读成故事\n想听晚风聊聊这组牌。", True),
    ("共读方式：直接听故事\n想听晚风聊聊这组牌。", False),
    ("想听晚风聊聊这张牌。", False),
])
def test_followup_after_guided_reading_has_context_only_on_the_extractor_assistant_side(env, choice, guided):
    handoff = "【晚风塔罗】\n牌名：月亮\n" + choice
    opening = "如果你是提灯的人，你想和路边的朋友说什么？"
    character_line, next_page = "我准备搬家。", "朋友在路边放下了空箱子。"
    personal, answer = "说回我自己，我周五有个面试。", "周五呀。"
    followup = body(handoff, opening, character_line, next_page)
    flt = env.module.Filter()
    asyncio.run(flt.outlet(body(handoff, opening), __user__=USER))
    assert asyncio.run(flt.outlet(followup, __user__=USER)) == body(handoff, opening, character_line, next_page)
    asyncio.run(flt.outlet(body(handoff, opening, character_line, next_page, personal, answer), __user__=USER))
    with env.db() as conn:
        batch = memory.prepare_extraction(conn, USER["id"], CHAT, env.module.MEMORY_RULES)
    assert batch.user_texts == [character_line, personal]
    items = json.loads(batch.messages[-1]["content"])["messages"]
    contextual_reply = env.module.TAROT_STORY_CONTEXT + "\n" + next_page if guided else next_page
    assert [(m["role"], m["content"]) for m in items] == [
        ("user", character_line), ("assistant", contextual_reply), ("user", personal), ("assistant", answer),
    ]


def test_outlet_queues_turns_and_extracts_every_few_turns_in_the_background(env):
    flt = env.module.Filter()
    flt.valves = flt.Valves(extract_every_turns=2)

    async def chat():
        await flt.outlet(body("今天去公司了", "嗯"), __user__=USER, __model__=MODEL, __request__=REQUEST)
        await finish(flt)
        assert env.calls == []
        env.answers.append({"ops": [{"op": "add", "kind": "event", "content": "今天去了公司", "date": "2026-12-06",
                                     "evidence": "今天去公司了"}]})
        await flt.outlet(body("今天去公司了", "嗯", "晚上一个人吃饭", "嗯嗯"), __user__=USER, __model__=MODEL,
                         __request__=REQUEST)
        await finish(flt)

    asyncio.run(chat())
    assert len(env.calls) == 1
    call = env.calls[0]
    assert call["bypass_filter"] is True and call["form"]["model"] == "deepseek-flash"
    assert call["form"]["stream"] is False and call["form"]["thinking"] == {"type": "disabled"}
    assert "secret-key" not in json.dumps(call["form"], ensure_ascii=False)
    payload = json.loads(call["form"]["messages"][1]["content"])
    assert [m["content"] for m in payload["messages"]] == ["今天去公司了", "嗯", "晚上一个人吃饭", "嗯嗯"]
    with env.db() as conn:
        assert [row["content"] for row in memory.list_memories(conn, USER["id"])] == ["今天去了公司"]
        assert conn.execute("SELECT COUNT(*) FROM pending_turns").fetchone()[0] == 0


def test_a_correction_is_extracted_right_away(env):
    seed(env, {"op": "upsert", "kind": "profile", "key": "关系时长", "content": "在一起两年", "evidence": "在一起两年"})
    env.answers.append({"ops": [{"op": "upsert", "kind": "profile", "key": "关系时长", "content": "在一起三年",
                                 "evidence": "其实是三年"}]})
    flt = env.module.Filter()

    async def chat():
        await flt.outlet(body("其实是三年，不是两年", "好，三年"), __user__=USER, __model__=MODEL, __request__=REQUEST)
        await finish(flt)

    asyncio.run(chat())
    existing = json.loads(env.calls[0]["form"]["messages"][1]["content"])["existing_memories"]
    assert existing[0]["content"] == "在一起两年" and existing[0]["id"].startswith("m")
    with env.db() as conn:
        assert [row["content"] for row in memory.list_memories(conn, USER["id"])] == ["在一起三年"]


def test_forgetting_reports_the_real_outcome_under_the_message(env):
    [event] = seed(env, {"op": "add", "kind": "event", "content": "对方上周搬走了", "evidence": "他上周搬走了"},
                   texts=("他上周搬走了",))
    flt = env.module.Filter()
    env.answers.extend([{"ops": [{"op": "delete", "id": f"m{event['id']}", "evidence": "搬走那件事别记了"}]},
                        RuntimeError("model down")])

    async def chat():
        await flt.outlet(body("搬走那件事别记了", "好"), __user__=USER, __model__=MODEL, __request__=REQUEST,
                         __event_emitter__=env.emit)
        await finish(flt)
        await flt.outlet(body("搬走那件事别记了", "好", "还有昨天的事也删掉", "好"), __user__=USER, __model__=MODEL,
                         __request__=REQUEST, __event_emitter__=env.emit)
        await finish(flt)

    asyncio.run(chat())
    assert env.statuses == ["已删除 1 条记忆", "记忆没删成，可以再说一次"]
    with env.db() as conn:
        assert memory.list_memories(conn, USER["id"]) == []
        assert conn.execute("SELECT COUNT(*) FROM pending_turns").fetchone()[0] == 2  # Kept for a retry.


def test_pausing_this_chat_tells_the_model_and_stops_queueing(env):
    flt = env.module.Filter()

    async def chat():
        result = await flt.inlet(body("这次聊的别记"), __user__=USER, __metadata__={"chat_id": CHAT},
                                 __event_emitter__=env.emit)
        await flt.outlet(body("这次聊的别记", "好", "我今天好难受", "我在"), __user__=USER, __model__=MODEL,
                         __request__=REQUEST)
        return result

    result = asyncio.run(chat())
    assert env.statuses == ["本次对话不会被记住"]
    assert "系统已停止记住本次对话" in result["messages"][0]["content"]
    with env.db() as conn:
        assert conn.execute("SELECT COUNT(*) FROM pending_turns").fetchone()[0] == 0


def test_pausing_and_resuming_everything(env):
    seed(env, {"op": "upsert", "kind": "profile", "key": "关系时长", "content": "在一起两年", "evidence": "在一起两年"})
    flt = env.module.Filter()
    paused = asyncio.run(flt.inlet(body("以后都别记了"), __user__=USER, __metadata__={"chat_id": CHAT},
                                   __event_emitter__=env.emit))
    assert "两年" not in paused["messages"][0]["content"] and "记忆已暂停" in paused["messages"][0]["content"]
    resumed = asyncio.run(flt.inlet(body("可以重新记了"), __user__=USER, __metadata__={"chat_id": CHAT},
                                    __event_emitter__=env.emit))
    assert "在一起两年" in resumed["messages"][0]["content"]
    assert env.statuses == ["已暂停记忆：不再记住新内容，也不再带上旧记忆", "已恢复记忆"]


@pytest.mark.parametrize("answer, kept", [(False, True), ({"error": "no browser"}, True), (True, False)])
def test_clearing_everything_needs_the_confirmation_dialog(env, answer, kept):
    seed(env, {"op": "upsert", "kind": "profile", "key": "关系时长", "content": "在一起两年", "evidence": "在一起两年"})
    dialogs = []

    async def event_call(event):
        dialogs.append(event["type"])
        return answer

    asyncio.run(env.module.Filter().inlet(body("把你的记忆全部删掉"), __user__=USER, __metadata__={"chat_id": CHAT},
                                          __event_call__=event_call, __event_emitter__=env.emit))
    assert dialogs == ["confirmation"]
    with env.db() as conn:
        assert bool(memory.list_memories(conn, USER["id"])) is kept
    assert env.statuses == ([] if kept else ["已清空全部记忆（1 条）"])


def test_asking_what_is_remembered_brings_every_memory(env):
    seed(env, {"op": "add", "kind": "event", "content": "上个月搬到成都", "evidence": "上个月搬到了成都"},
         texts=("上个月搬到了成都",))
    result = asyncio.run(env.module.Filter().inlet(body("你都记得我什么？"), __user__=USER, __metadata__={"chat_id": CHAT}))
    user = result["messages"][-1]["content"]
    assert memory.ALL_HEADER in user and "上个月搬到成都" in user


def test_a_new_chat_finishes_what_an_earlier_chat_left_behind(env):
    an_hour_ago = (datetime.datetime.now().astimezone() - datetime.timedelta(hours=1)).isoformat(timespec="seconds")
    with env.db() as conn:
        memory.record_turn(conn, USER["id"], "old-chat", [
            {"message_id": "o1", "role": "user", "content": "我在杭州工作", "ts": an_hour_ago}])
    env.answers.append({"ops": [{"op": "upsert", "kind": "profile", "key": "所在城市", "content": "在杭州",
                                 "evidence": "我在杭州工作"}]})
    flt = env.module.Filter()

    async def chat():
        await flt.inlet(body("晚上好"), __user__=USER, __metadata__={"chat_id": CHAT}, __model__=MODEL,
                        __request__=REQUEST)
        await finish(flt)

    asyncio.run(chat())
    with env.db() as conn:
        assert [row["content"] for row in memory.list_memories(conn, USER["id"])] == ["在杭州"]


def test_management_turns_are_not_queued_as_memories(env):
    flt = env.module.Filter()
    asyncio.run(flt.outlet(body("你都记得我什么", "记得一些"), __user__=USER, __model__=MODEL, __request__=REQUEST))
    with env.db() as conn:
        assert conn.execute("SELECT COUNT(*) FROM pending_turns").fetchone()[0] == 0
