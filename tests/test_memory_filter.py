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
