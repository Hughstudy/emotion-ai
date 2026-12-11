"""Open WebUI filter shell around code/memory.py: 晚风's long-term memory.

scripts/export_openwebui.py swaps the marked imports for the sources of
code/memory.py and code/reasoning.py, and the marked constant for the
「记忆整理」 section of code/prompts/auxiliary_prompts.md, so the installed
function is one self-contained file. Open WebUI rewrites some import prefixes
on install (utils, apps, main and config directly after "from"), so none of
these files may contain those strings.

inlet, before the reply: handles memory requests ("这次别记", "以后别记了",
"你都记得我什么", clearing everything after a confirmation dialog), then adds
the core memories to the system message and related ones after the user's
message. Both exist only in this request: Open WebUI 0.13.5 stores the user's
original message and reads it back for the outlet.

outlet, after the reply: queues the finished turn and, every few turns or when
the user corrects something or asks to forget it, extracts memories in a
background task so the reply is never delayed. Data lives in a local SQLite file
next to Open WebUI's own database. Design: docs/MEMORY_DESIGN.md.
"""
import asyncio
from contextlib import closing
import datetime
import json
import logging
import os
import re

from pydantic import BaseModel, Field

from memory import (connect, core_memories, detect_command, extraction_signals, finish_extraction, forget_chat, is_saved_chat, memory_enabled, message_text, now_iso, prepare_extraction, prune_pending, record_turn, related_memories, render_all_block, render_core_block, render_related_block, reset_user, set_user_paused, stale_chats)  # inline: code/memory.py
from reasoning import apply_reasoning  # inline: code/reasoning.py

MEMORY_RULES = ""  # inline-prompt: 记忆整理

log = logging.getLogger("wanfeng.memory")
NOTES_HEADER = "## 系统刚执行的记忆操作（真实结果，照实告诉 TA，不夸大也不打折）"
# The tarot draft includes this marker even when the user adds their own text above it.
TAROT_HEADER = "【晚风塔罗】"
# Endings of the editable handoffs and live table messages produced by the card table.
TAROT_DRAFT_ENDINGS = (
    "想听晚风聊聊这张牌。", "想听晚风聊聊这组牌。", "接着刚才的话聊聊这张牌。",
    "想带着这件事翻牌。", "把这几张连起来看看。", "这局先到这儿。",
)
TAROT_END = re.compile("|".join(map(re.escape, TAROT_DRAFT_ENDINGS)))
# The live table puts the question the person typed right under the marker.
TAROT_QUESTION = re.compile(r"\s*想问的事：(.+)")
TAROT_STORY_CONTEXT = "【上一轮的牌桌选择】用户选了「一起读成故事」，这一轮可能在替故事里的人说话。"
WIPE_DIALOG = {
    "type": "confirmation",
    "data": {"title": "清空晚风的记忆？",
             "message": "会删除晚风记住的关于你的全部内容，不能恢复。聊天记录本身不受影响。"},
}


def database_path():
    explicit = os.environ.get("WANFENG_MEMORY_DB")
    if explicit:
        return explicit
    data_dir = os.environ.get("DATA_DIR")
    if not data_dir:
        try:
            from open_webui.env import DATA_DIR as data_dir
        except Exception:
            data_dir = "."
    return os.path.join(str(data_dir), "wanfeng_memory.db")


def text_for_recall(text):
    """Use the user's own words in and around a tarot message to look up relevant events."""
    if TAROT_HEADER not in text:
        return text
    before, *cards = text.split(TAROT_HEADER)
    additions = [before.strip()]
    # Someone can bring back more than one card before sending. Besides the question
    # typed on the table, only the text following a known ending and preceding the
    # next card belongs to them.
    for card in cards:
        asked = TAROT_QUESTION.match(card)
        if asked:
            additions.append(asked.group(1).strip())
        ending = TAROT_END.search(card)
        if ending:
            additions.append(card[ending.end():].strip())
    return "\n".join(part for part in additions if part)


def recent_recall_query(user_texts):
    """Only a person's own words should use a slot in the recent recall window."""
    recent = []
    for text in reversed(user_texts):
        words = text_for_recall(text)
        # Card text gives nothing to look up, and each message of a live round repeats
        # the same question. Neither should push earlier words out of the window.
        if TAROT_HEADER in text and (not words or words in recent):
            continue
        recent.append(words)
        if len(recent) == 3:
            break
    return "\n".join(reversed(recent))


async def connection_for(model: dict, request) -> tuple[str, str, str]:
    """Base URL, upstream model ID and API type; same as openwebui/reasoning_filter.py."""
    from open_webui.routers.openai import get_openai_connection
    from open_webui.utils.model_ids import strip_provider_model_prefix

    model_id = (model.get("info") or {}).get("base_model_id") or model["id"]
    entry = request.app.state.OPENAI_MODELS[model_id]
    url, _key, api_config = await get_openai_connection(entry["urlIdx"])
    api = "responses" if api_config.get("api_type") == "responses" else "chat"
    return url, strip_provider_model_prefix(model_id, api_config.get("prefix_id")), api


def user_wants_memory(user) -> bool:
    valves = (user or {}).get("valves")
    if isinstance(valves, dict):
        return bool(valves.get("remember", True))
    return bool(getattr(valves, "remember", True))


def last_index(messages, role, before=None):
    end = len(messages) if before is None else before
    for index in range(end - 1, -1, -1):
        if isinstance(messages[index], dict) and messages[index].get("role") == role:
            return index
    return None


def with_text(message, text, *, prepend_break=True):
    """A copy of the message with text appended, whatever its content format."""
    content = message.get("content")
    joined = ("\n\n" if prepend_break else "") + text
    if isinstance(content, list):
        return {**message, "content": [*content, {"type": "text", "text": joined}]}
    return {**message, "content": (content or "") + joined}


def timestamp_iso(message):
    value = message.get("timestamp")
    try:
        if value:
            seconds = float(value) / (1000 if float(value) > 1e11 else 1)
            return datetime.datetime.fromtimestamp(seconds).astimezone().isoformat(timespec="seconds")
    except (TypeError, ValueError, OverflowError, OSError):
        pass
    return now_iso()


def confirmed(answer) -> bool:
    """Open WebUI answers a dialog with a boolean, or a dict with "error" when no browser can."""
    if isinstance(answer, dict):
        return "error" not in answer and bool(answer)
    return answer is True


class Filter:
    class Valves(BaseModel):
        enabled: bool = Field(default=True, description="总开关：关闭后不读取也不写入任何记忆，已有记忆保留。")
        extract_every_turns: int = Field(
            default=6, ge=1, le=30,
            description="每隔多少轮用户消息在后台整理一次记忆；用户纠正、要求忘掉或说「记住」时会立即整理。")
        core_chars: int = Field(default=800, ge=100, le=4000, description="每轮带上的核心记忆（背景、偏好等）上限，按字数。")
        related_chars: int = Field(default=600, ge=0, le=4000, description="每轮带上的相关记忆上限，按字数。")
        related_items: int = Field(default=6, ge=0, le=20, description="每轮带上的相关记忆条数上限。")

    class UserValves(BaseModel):
        remember: bool = Field(default=True, title="记住我",
                               description="关闭后，晚风不读取也不写入你的长期记忆；已有记忆保留。")

    def __init__(self):
        self.valves = self.Valves()
        self._tasks = set()
        self._locks = {}

    # ------------------------------------------------------------ inlet

    async def inlet(self, body: dict, __user__: dict | None = None, __metadata__: dict | None = None,
                    __model__: dict | None = None, __request__=None, __event_emitter__=None,
                    __event_call__=None) -> dict:
        user_id = (__user__ or {}).get("id")
        chat_id = (__metadata__ or {}).get("chat_id") or body.get("chat_id")
        messages = body.get("messages")
        if not (self.valves.enabled and user_id and is_saved_chat(chat_id) and isinstance(messages, list)):
            return body
        index = last_index(messages, "user")
        if index is None:
            return body
        text = message_text(messages[index].get("content"))
        command = detect_command(text_for_recall(text))
        if not user_wants_memory(__user__):
            if not command:
                return body
            plan = {"notes": ["TA 在对话控制面板里关闭了「记住我」，系统现在不读取也不写入记忆。"
                              "需要 TA 自己在面板里打开才能恢复。"], "status": None}
        else:
            agreed = command == "wipe" and await self._ask_to_wipe(__event_call__)
            user_texts = [message_text(m.get("content")) for m in messages
                          if isinstance(m, dict) and m.get("role") == "user"]
            try:
                plan = await asyncio.to_thread(self._plan_request, user_id, chat_id, command, agreed, user_texts)
            except Exception:
                log.exception("晚风记忆：读取失败，本轮不带记忆")
                return body
        if plan["status"] and __event_emitter__ is not None:
            await self._status(__event_emitter__, plan["status"])
        result = list(messages)
        system_parts = [part for part in (plan.get("core"), self._notes(plan["notes"])) if part]
        if system_parts:
            if result and isinstance(result[0], dict) and result[0].get("role") == "system":
                result[0] = with_text(result[0], "\n\n".join(system_parts))
            else:
                result.insert(0, {"role": "system", "content": "\n\n".join(system_parts)})
                index += 1
        if plan.get("extra"):
            result[index] = with_text(result[index], plan["extra"])
        if plan.get("catch_up"):
            self._spawn(user_id, plan["catch_up"], __request__, __model__, None, set())
        return {**body, "messages": result}

    def _plan_request(self, user_id, chat_id, command, agreed, user_texts):
        """What to add to this request; runs in a worker thread."""
        notes, status = [], None
        with closing(connect(database_path())) as conn:
            if command == "pause_all":
                if memory_enabled(conn, user_id):
                    set_user_paused(conn, user_id, True)
                    status = "已暂停记忆：不再记住新内容，也不再带上旧记忆"
                notes.append("记忆已暂停：从这条消息起，系统不再记住新内容，也不读取旧记忆，已有记忆保留。"
                             "TA 说「可以重新记了」就能恢复。")
            elif command == "resume":
                if memory_enabled(conn, user_id, chat_id):
                    notes.append("记忆本来就是开着的，没有变化。")
                else:
                    set_user_paused(conn, user_id, False)
                    status = "已恢复记忆"
                    notes.append("记忆已恢复，之后的对话会照常记住。")
            elif command == "pause_chat":
                deleted = forget_chat(conn, user_id, chat_id)
                status = "本次对话不会被记住" + (f"，已删除这次记下的 {deleted} 条" if deleted else "")
                notes.append("系统已停止记住本次对话" + (f"，并删除了这次对话里已经记下的 {deleted} 条" if deleted else "")
                             + "。其他对话不受影响。")
            elif command == "wipe":
                if agreed:
                    deleted = reset_user(conn, user_id)
                    status = f"已清空全部记忆（{deleted} 条）"
                    notes.append("TA 在确认框里确认后，系统已清空关于 TA 的全部记忆。")
                else:
                    notes.append("TA 想清空记忆，但没有在确认框里确认，记忆保持不变。告诉 TA 再说一次并点确认就行，不用追问原因。")
            if not memory_enabled(conn, user_id, chat_id):
                if command == "ask":
                    notes.append("记忆现在是暂停的，系统没有提供任何记忆。如实告诉 TA，说「可以重新记了」就能恢复。")
                return {"notes": notes, "status": status}
            today = now_iso()[:10]
            core = render_core_block(core_memories(conn, user_id), self.valves.core_chars)
            if command == "ask":
                extra = render_all_block(conn, user_id)
            else:
                query = recent_recall_query(user_texts)
                rows = related_memories(conn, user_id, query, self.valves.related_items,
                                        self.valves.related_chars, today)
                extra = render_related_block(rows)
            catch_up = []
            if len(user_texts) == 1:  # A new conversation: finish what earlier ones left.
                prune_pending(conn)
                catch_up = stale_chats(conn, user_id, exclude=chat_id)
        return {"notes": notes, "status": status, "core": core, "extra": extra, "catch_up": catch_up}

    async def _ask_to_wipe(self, event_call) -> bool:
        if event_call is None:
            return False
        try:
            return confirmed(await asyncio.wait_for(event_call(WIPE_DIALOG), timeout=120))
        except Exception:
            return False

    @staticmethod
    def _notes(notes):
        return NOTES_HEADER + "\n" + "\n".join(f"- {note}" for note in notes) if notes else ""

    @staticmethod
    async def _status(emitter, description):
        try:
            await emitter({"type": "status", "data": {"description": description, "done": True}})
        except Exception:
            log.debug("晚风记忆：状态行发送失败", exc_info=True)

    # ------------------------------------------------------------ outlet

    async def outlet(self, body: dict, __user__: dict | None = None, __metadata__: dict | None = None,
                     __model__: dict | None = None, __request__=None, __event_emitter__=None) -> dict:
        user_id = (__user__ or {}).get("id")
        chat_id = body.get("chat_id") or (__metadata__ or {}).get("chat_id")
        messages = body.get("messages")
        if not (self.valves.enabled and user_wants_memory(__user__) and user_id and is_saved_chat(chat_id)
                and isinstance(messages, list)):
            return body
        reply_index = last_index(messages, "assistant")
        user_index = last_index(messages, "user", before=reply_index) if reply_index is not None else None
        if user_index is None:
            return body
        user_message, reply = messages[user_index], messages[reply_index]
        user_text = message_text(user_message.get("content"))
        if TAROT_HEADER in user_text or detect_command(user_text):
            return body  # Neither generated card text nor memory commands are user history.
        reply_text = message_text(reply.get("content"))
        previous = last_index(messages, "user", before=user_index)
        if previous is not None:
            draft = message_text(messages[previous].get("content")).partition(TAROT_HEADER)[2]
            if "共读方式：一起读成故事" in draft.splitlines():
                # The opening wasn't queued. Keep its provenance on the assistant side
                # so an in-character "I" has context, without adding any user evidence.
                reply_text = TAROT_STORY_CONTEXT + "\n" + reply_text
        turn = [
            {"message_id": user_message.get("id"), "role": "user", "content": user_text,
             "ts": timestamp_iso(user_message)},
            {"message_id": reply.get("id"), "role": "assistant", "content": reply_text,
             "ts": timestamp_iso(reply)},
        ]
        branch = [m.get("id") for m in messages if isinstance(m, dict) and m.get("id")]
        try:
            queued = await asyncio.to_thread(self._record, user_id, chat_id, turn, branch)
        except Exception:
            log.exception("晚风记忆：记录本轮失败")
            return body
        signals = extraction_signals(user_text)
        if queued and (queued >= self.valves.extract_every_turns or signals):
            self._spawn(user_id, [chat_id], __request__, __model__, __event_emitter__, signals)
        return body

    @staticmethod
    def _record(user_id, chat_id, turn, branch):
        with closing(connect(database_path())) as conn:
            return record_turn(conn, user_id, chat_id, turn, branch)

    # ------------------------------------------------------------ extraction

    def _spawn(self, user_id, chat_ids, request, model, emitter, signals):
        if request is None or not isinstance(model, dict) or not chat_ids:
            return
        task = asyncio.create_task(self._extract(user_id, list(chat_ids), request, model, emitter, set(signals)))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _extract(self, user_id, chat_ids, request, model, emitter, signals):
        lock = self._locks.setdefault(user_id, asyncio.Lock())
        deleted, failed = 0, False
        async with lock:  # One extraction per user at a time; later turns join the next batch.
            try:
                user = await load_user(user_id)
                for chat_id in chat_ids:
                    for _ in range(3):
                        prepared = await asyncio.to_thread(self._prepare, user_id, chat_id)
                        if prepared is None:
                            break
                        text = await self._complete(request, model, user, prepared.messages)
                        result = await asyncio.to_thread(self._finish, prepared, text,
                                                         "trigger" if signals else "auto")
                        log.info("晚风记忆：%s", {k: v for k, v in result.items() if k != "rejected"}
                                 | {"rejected": len(result["rejected"])})
                        if result["status"] != "ok":
                            failed = failed or result["status"] == "invalid"
                            break
                        deleted += result["deleted"]
            except Exception:
                log.exception("晚风记忆：后台整理失败，对话会保留到下次再整理")
                failed = True
        if emitter is not None and "forget" in signals:
            if deleted:
                await self._status(emitter, f"已删除 {deleted} 条记忆")
            elif failed:
                await self._status(emitter, "记忆没删成，可以再说一次")

    @staticmethod
    def _prepare(user_id, chat_id):
        with closing(connect(database_path())) as conn:
            return prepare_extraction(conn, user_id, chat_id, MEMORY_RULES)

    @staticmethod
    def _finish(prepared, text, source):
        with closing(connect(database_path())) as conn:
            return finish_extraction(conn, prepared, text, source=source)

    @staticmethod
    async def _complete(request, model, user, messages) -> str:
        """Ask the chat's base model through the user's own connection, without thinking."""
        from open_webui.utils.chat import generate_chat_completion

        base = (model.get("info") or {}).get("base_model_id") or model["id"]
        form = {"model": base, "messages": messages, "stream": False, "temperature": 0.2,
                "max_tokens": 1500, "metadata": {"task": "wanfeng_memory"}}
        try:
            base_url, model_id, api = await connection_for(model, request)
            form = apply_reasoning(form, base_url, model_id, "off", api=api)
        except Exception:
            pass  # Not an OpenAI-compatible connection this filter can resolve: send as is.
        response = await generate_chat_completion(request, form, user, bypass_filter=True)
        if not isinstance(response, dict):
            raw = getattr(response, "body", b"") or b""
            response = json.loads(raw) if raw else {}
        choice = (response.get("choices") or [{}])[0]
        return (choice.get("message") or {}).get("content") or ""


async def load_user(user_id):
    from open_webui.models.users import Users

    user = await Users.get_user_by_id(user_id)
    if user is None:
        raise LookupError("unknown user")
    return user
