#!/usr/bin/env python3
"""LangChain model adapter, shared by dialogue, routing, memory and evaluation."""
from langchain_openai import ChatOpenAI
from openai import APIConnectionError, APIStatusError, APITimeoutError

import configure


def create_model(cfg, temperature=0.7, max_tokens=1500):
    extra_body = {}
    if cfg.get("provider") == "siliconflow":
        if "enable_thinking" in cfg:
            extra_body["enable_thinking"] = cfg["enable_thinking"]
    elif cfg.get("thinking_disabled"):
        extra_body["thinking"] = {"type": "disabled"}
    # LangChain rewrites max_tokens to max_completion_tokens; compatible services
    # including SiliconFlow document max_tokens instead, so pass the original name.
    extra_body["max_tokens"] = max_tokens
    return ChatOpenAI(
        model=cfg["model"], api_key=cfg["api_key"], base_url=cfg["base_url"],
        temperature=temperature, timeout=cfg.get("timeout", 60),
        max_retries=cfg.get("max_retries", 1), extra_body=extra_body,
        use_responses_api=False, stream_usage=False,
    )


def chat(system, parts, user_text, temperature=0.7, max_tokens=1500, *, purpose="dialogue"):
    """Return final assistant text only; never substitute hidden reasoning for it."""
    cfg = configure.load_config()
    if not cfg:
        raise RuntimeError("未配置模型密钥。请填写项目 .env 或运行 python code/configure.py")
    if purpose in {"router", "mood"}:
        cfg = {**cfg, "model": cfg.get("router_model", cfg["model"])}
    messages = [{"role": "system", "content": system}]
    if parts:
        messages.extend(parts)
    if user_text:
        messages.append({"role": "user", "content": user_text})
    try:
        response = create_model(cfg, temperature, max_tokens).invoke(messages)
    except APITimeoutError:
        raise RuntimeError("模型请求超时，请稍后重试或调整 HEARTBOT_TIMEOUT") from None
    except APIConnectionError:
        raise RuntimeError("无法连接模型服务，请检查网络与 Base URL") from None
    except APIStatusError as exc:
        hints = {401: "请检查该服务的 API Key", 403: "请检查模型权限", 404: "请检查模型 ID 与 Base URL", 429: "请求限流或额度不足，请检查平台控制台"}
        raise RuntimeError(f"模型服务 HTTP {exc.status_code}：{hints.get(exc.status_code, '请检查平台状态或模型参数')}") from None
    if response.response_metadata.get("finish_reason") == "length":
        raise RuntimeError("模型输出被截断，请提高 token 上限或使用支持关闭思考的模型")
    content = response.content
    if isinstance(content, list):
        content = "".join(
            block.get("text", "") for block in content
            if isinstance(block, dict) and block.get("type") == "text"
        )
    if not isinstance(content, str) or not content.strip():
        raise RuntimeError("模型未返回正文；请检查模型参数与 token 上限")
    return content.strip()
