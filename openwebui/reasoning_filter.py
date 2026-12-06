"""Open WebUI filter shell around code/reasoning.py.

scripts/export_openwebui.py swaps the marked import for the source of
code/reasoning.py, so the installed function is one self-contained file.
Open WebUI rewrites some import prefixes on install (utils, apps, main and
config directly after "from"), so neither file may contain those strings.
"""
from typing import Literal

from pydantic import BaseModel, Field

from reasoning import apply_reasoning, prepare_tool_turns, requires_reasoning_replay  # inline: code/reasoning.py

REPLAY_MARK = "wanfeng_reasoning_replay"


async def connection_for(model: dict, request) -> tuple[str, str, str]:
    """Base URL, upstream model ID and API type of the connection serving this chat."""
    from open_webui.routers.openai import get_openai_connection
    from open_webui.utils.model_ids import strip_provider_model_prefix

    model_id = (model.get("info") or {}).get("base_model_id") or model["id"]
    entry = request.app.state.OPENAI_MODELS[model_id]
    url, _key, api_config = await get_openai_connection(entry["urlIdx"])
    api = "responses" if api_config.get("api_type") == "responses" else "chat"
    return url, strip_provider_model_prefix(model_id, api_config.get("prefix_id")), api


def keep_reasoning_in_replays(model: dict, needed: bool):
    """Have Open WebUI replay tool-call turns with reasoning_content, for this model only.

    Open WebUI 0.13.5 adds the field only for "llama.cpp" models, and it injects
    the skill list as a tool-call turn after every filter hook has run, so the
    request hook cannot repair that turn. Marking this request's model (a shared
    dict) switches the replay format; the mark is cleared once not needed.
    """
    if needed and not model.get("provider"):
        model["provider"] = "llama.cpp"
        model[REPLAY_MARK] = True
    elif not needed and model.pop(REPLAY_MARK, False):
        model.pop("provider", None)


class Filter:
    class Valves(BaseModel):
        effort: Literal["off", "low", "medium", "high"] = Field(
            default="low",
            description="思考强度：low 兼顾速度与质量，off 关闭思考。会按连接的 Base URL 换成对应服务商的参数。",
        )

    def __init__(self):
        self.valves = self.Valves()

    async def inlet(self, body: dict, __model__: dict | None = None, __request__=None) -> dict:
        # A per-chat "Reasoning Effort" control, when set, wins over the valve.
        effort = body.get("reasoning_effort") or self.valves.effort
        model = __model__ if __model__ is not None else {}
        try:
            base_url, model_id, api = await connection_for(model, __request__)
        except Exception:
            # Not a connection this filter can resolve (for example Ollama): send as is.
            keep_reasoning_in_replays(model, False)
            return body
        result = apply_reasoning(body, base_url, model_id, effort, api=api)
        keep_reasoning_in_replays(model, requires_reasoning_replay(result, base_url))
        return result

    async def request(self, body: dict, __model__: dict | None = None, __request__=None) -> dict:
        """Runs before every model call, including the rounds after a tool call."""
        try:
            base_url, model_id, api = await connection_for(__model__ or {}, __request__)
        except Exception:
            return body
        return prepare_tool_turns(body, base_url, model_id, api=api)
