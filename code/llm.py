#!/usr/bin/env python3
"""LangChain model adapter, shared by dialogue, routing, memory and evaluation."""
from langchain_openai import ChatOpenAI
from openai import APIConnectionError, APIStatusError, APITimeoutError

import configure
import reasoning

# Hidden reasoning is only worth its latency for user-facing replies. Mood
# labels, routing, memory extraction and evaluation ask for no thinking, which
# also keeps their tight output limits predictable.
THINKING_PURPOSES = {"dialogue"}


def create_model(cfg, temperature=0.7, max_tokens=1500, *, effort="off"):
    base_url, model = cfg["base_url"], cfg["model"]
    extra_body = reasoning.reasoning_params(base_url, model, effort)
    # LangChain renames max_tokens to max_completion_tokens. Compatible services
    # document max_tokens; only OpenAI itself requires the new name.
    tokens_field = "max_completion_tokens" if reasoning.provider_for(base_url) == "openai" else "max_tokens"
    extra_body[tokens_field] = max_tokens
    sampling = {} if reasoning.rejects_sampling(base_url, model, extra_body) else {"temperature": temperature}
    return ChatOpenAI(
        model=model, api_key=cfg["api_key"], base_url=base_url,
        timeout=cfg.get("timeout", 60), max_retries=cfg.get("max_retries", 1),
        extra_body=extra_body, use_responses_api=False, stream_usage=False, **sampling,
    )


def chat(system, parts, user_text, temperature=0.7, max_tokens=1500, *, purpose="dialogue"):
    """Return final assistant text only; never substitute hidden reasoning for it."""
    cfg = configure.load_config()
    if not cfg:
        raise RuntimeError("未配置模型服务。请在项目 .env 填写 HEARTBOT_BASE_URL、HEARTBOT_API_KEY 和 HEARTBOT_MODEL，或运行 python code/configure.py")
    if purpose in {"router", "mood"}:
        cfg = {**cfg, "model": cfg.get("router_model", cfg["model"])}
    effort = cfg.get("reasoning_effort", reasoning.DEFAULT_EFFORT) if purpose in THINKING_PURPOSES else "off"
    messages = [{"role": "system", "content": system}]
    if parts:
        messages.extend(parts)
    if user_text:
        messages.append({"role": "user", "content": user_text})
    try:
        response = create_model(cfg, temperature, max_tokens, effort=effort).invoke(messages)
    except APITimeoutError:
        raise RuntimeError("模型请求超时，请稍后重试或调整 HEARTBOT_TIMEOUT") from None
    except APIConnectionError:
        raise RuntimeError("无法连接模型服务，请检查网络与 Base URL") from None
    except APIStatusError as exc:
        hints = {401: "请检查该服务的 API Key", 403: "请检查模型权限", 404: "请检查模型 ID 与 Base URL", 429: "请求限流或额度不足，请检查平台控制台"}
        raise RuntimeError(f"模型服务 HTTP {exc.status_code}：{hints.get(exc.status_code, '请检查平台状态或模型参数')}") from None
    if response.response_metadata.get("finish_reason") == "length":
        raise RuntimeError("模型输出被截断，请提高 token 上限，或调低 HEARTBOT_REASONING_EFFORT")
    content = response.content
    if isinstance(content, list):
        content = "".join(
            block.get("text", "") for block in content
            if isinstance(block, dict) and block.get("type") == "text"
        )
    if not isinstance(content, str) or not content.strip():
        raise RuntimeError("模型未返回正文；请检查模型参数与 token 上限")
    return content.strip()
