#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
llm.py — OpenAI 兼容 chat completion 客户端
从 config.json 读取 base_url / api_key / model，支持 zai thinking-disabled 扩展。
"""
import json, urllib.request, urllib.error
import configure

def chat(system, parts, user_text, temperature=0.7, max_tokens=1500):
    """system: str; parts: list of {role,content}; user_text: str.
    Returns assistant text. Raises RuntimeError with details on failure."""
    cfg = configure.load_config()
    if not cfg:
        raise RuntimeError("未配置API。请先运行: python configure.py")
    messages = [{"role": "system", "content": system}]
    if parts:
        messages.extend(parts)
    if user_text:
        messages.append({"role": "user", "content": user_text})
    body = {
        "model": cfg["model"],
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if cfg.get("thinking_disabled"):
        # zai GLM coding endpoint: reasoning eats max_tokens; this disables it.
        body["thinking"] = {"type": "disabled"}
    req = urllib.request.Request(
        cfg["base_url"],
        data=json.dumps(body).encode(),
        headers={
            "Authorization": "Bearer " + cfg["api_key"],
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            data = json.loads(r.read())
    except urllib.error.HTTPError as e:
        detail = ""
        try:
            detail = e.read().decode()[:200]
        except Exception:
            pass
        raise RuntimeError(f"API HTTP {e.code}: {detail}") from e
    msg = data["choices"][0]["message"]
    content = (msg.get("content") or "").strip()
    if not content:
        # some models put text in reasoning_content when truncated
        reason = (msg.get("reasoning_content") or "").strip()
        content = reason.split("\n")[-1] if reason else ""
    return content
