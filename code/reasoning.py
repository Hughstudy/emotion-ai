"""Turn one thinking-effort setting into each provider's request fields.

OpenAI-compatible services disagree on how thinking is requested. OpenAI uses
reasoning_effort, and only on reasoning models. OpenRouter uses a reasoning
object. SiliconFlow and Alibaba DashScope use an enable_thinking switch, while
DeepSeek, Volcengine Ark and Zhipu use a thinking object. The provider is
recognised by the Base URL host; unknown hosts get the standard
reasoning_effort field, which has no portable "off".

Rules follow each provider's official docs as checked on 2026-12-06 (see
docs/OPENWEBUI.md). scripts/export_openwebui.py also inlines this module into
the Open WebUI filter, so it may only use the standard library.
"""
import re
from urllib.parse import urlsplit

EFFORTS = ("off", "low", "medium", "high")
DEFAULT_EFFORT = "low"
ALIASES = {"none": "off", "disabled": "off"}
# Every field a provider uses to select thinking; the filter owns them all.
THINKING_FIELDS = ("reasoning_effort", "reasoning", "enable_thinking", "thinking", "thinking_budget")
SAMPLING_FIELDS = ("temperature", "top_p", "logprobs", "top_logprobs")
HOSTS = (
    ("api.openai.com", "openai"),
    ("openrouter.ai", "openrouter"),
    ("siliconflow.cn", "siliconflow"),
    ("siliconflow.com", "siliconflow"),
    ("api.deepseek.com", "deepseek"),
    ("dashscope.aliyuncs.com", "dashscope"),
    ("dashscope-intl.aliyuncs.com", "dashscope"),
    ("maas.aliyuncs.com", "dashscope"),
    ("volces.com", "volcengine"),
    ("bigmodel.cn", "zhipu"),
    ("api.z.ai", "zhipu"),
)


def provider_for(base_url):
    """Provider name for a Base URL, or "generic" for an unknown host."""
    host = (urlsplit(str(base_url)).hostname or "").lower().rstrip(".")
    for domain, provider in HOSTS:
        if host == domain or host.endswith("." + domain):
            return provider
    return "generic"


def normalize_effort(effort):
    """One of EFFORTS, or None for a value this module does not translate."""
    value = str(effort or "").strip().lower()
    value = ALIASES.get(value, value)
    return value if value in EFFORTS else None


def _model_name(model):
    """Bare lower-case model ID, without prefixes such as "openai/" or "us.openai."."""
    name = str(model).lower().rsplit("/", 1)[-1]
    return re.sub(r"^(?:[a-z-]+\.)?openai\.", "", name)


def _gpt_version(name):
    match = re.match(r"gpt-(\d+)(?:\.(\d+))?", name)
    return (int(match.group(1)), int(match.group(2) or 0)) if match else None


def _openai_reasoning(model):
    """o-series and GPT-5 or later. GPT-4o, GPT-4.1 and chat aliases reject the field."""
    name = _model_name(model)
    if "chat" in name:
        return False
    version = _gpt_version(name)
    return bool(re.match(r"o\d", name)) or (version is not None and version >= (5, 0))


def reasoning_params(base_url, model, effort, *, api="chat"):
    """Fields that request this effort from the provider; {} sends nothing."""
    effort = normalize_effort(effort)
    if effort is None:
        return {}
    provider = provider_for(base_url)
    thinking = effort != "off"
    if provider == "openai":
        if not _openai_reasoning(model):
            return {}
        version = _gpt_version(_model_name(model))
        # "none" exists from GPT-5.1 through 5.x; low is the floor elsewhere.
        level = effort if thinking else ("none" if version and (5, 1) <= version < (6, 0) else "low")
        return {"reasoning": {"effort": level}} if api == "responses" else {"reasoning_effort": level}
    if provider == "openrouter":
        return {"reasoning": {"effort": effort if thinking else "none"}}
    if provider in ("siliconflow", "dashscope"):
        if "instruct" in _model_name(model):
            return {}  # Instruct models have no thinking switch.
        return {"enable_thinking": True, "reasoning_effort": effort} if thinking else {"enable_thinking": False}
    if provider in ("deepseek", "volcengine", "zhipu"):
        if not thinking:
            return {"thinking": {"type": "disabled"}}
        # GLM-5.3 and 5.4 reject any level other than low, high and max.
        level = "high" if provider == "zhipu" and effort == "medium" else effort
        return {"thinking": {"type": "enabled"}, "reasoning_effort": level}
    if not thinking:
        return {}
    return {"reasoning": {"effort": effort}} if api == "responses" else {"reasoning_effort": effort}


def rejects_sampling(base_url, model, fields):
    """OpenAI reasoning models refuse temperature and top_p unless thinking is "none"."""
    if provider_for(base_url) != "openai" or not _openai_reasoning(model):
        return False
    effort = fields.get("reasoning_effort") or (fields.get("reasoning") or {}).get("effort")
    return effort != "none" or _model_name(model).startswith("o")


def apply_reasoning(body, base_url, model, effort, *, api="chat"):
    """Copy of a request body whose thinking fields suit the provider.

    A value outside EFFORTS, such as "xhigh" picked in a chat's own controls,
    is passed through untouched for providers that understand it.
    """
    if normalize_effort(effort) is None:
        return body
    fields = reasoning_params(base_url, model, effort, api=api)
    result = {key: value for key, value in body.items() if key not in THINKING_FIELDS}
    result.update(fields)
    if rejects_sampling(base_url, model, fields):
        for key in SAMPLING_FIELDS:
            result.pop(key, None)
    return result


def requires_reasoning_replay(body, base_url):
    """DeepSeek's thinking mode refuses a tool-call turn that has no reasoning_content."""
    return provider_for(base_url) == "deepseek" and (body.get("thinking") or {}).get("type") != "disabled"


def prepare_tool_turns(body, base_url, model, *, api="chat"):
    """Rules that depend on tool use; safe to repeat before every request.

    From GPT-5.4, OpenAI Chat Completions refuses tools with any effort but
    "none". DeepSeek's thinking mode needs reasoning_content on tool-call turns.
    """
    provider = provider_for(base_url)
    result = dict(body)
    if provider == "openai" and api == "chat" and result.get("tools") and _openai_reasoning(model):
        version = _gpt_version(_model_name(model))
        if version and version >= (5, 4):
            result["reasoning_effort"] = "none"
    if requires_reasoning_replay(result, base_url):
        result["messages"] = [
            {**message, "reasoning_content": ""}
            if message.get("role") == "assistant" and message.get("tool_calls")
            and "reasoning_content" not in message else message
            for message in result.get("messages") or []
        ]
    return result
