"""Exercise the real LangChain/OpenAI wire adapter through an in-process transport."""
import json

import httpx
import pytest

import configure
import llm

# Fixture disables public chat by default; retain the real adapter for these tests.
CHAT = llm.chat
CHAT_MODEL = llm.ChatOpenAI


def setup_transport(monkeypatch, handler, **overrides):
    config = {
        "provider": "siliconflow", "api_key": "test-only-key",
        "base_url": "https://api.siliconflow.cn/v1", "model": "dialogue-model",
        "router_model": "cheap-router-model", "max_retries": 0,
        **overrides,
    }
    monkeypatch.setattr(configure, "load_config", lambda: config)
    client = httpx.Client(transport=httpx.MockTransport(handler))
    monkeypatch.setattr(llm, "ChatOpenAI", lambda **kwargs: CHAT_MODEL(http_client=client, **kwargs))
    return client


def completion(content="收到。", **message_extra):
    return {"id": "test-response", "object": "chat.completion", "created": 0,
            "model": "dialogue-model", "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": content, **message_extra}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 3, "total_tokens": 13}}


def test_siliconflow_wire_format_and_history(monkeypatch):
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(200, json=completion())

    with setup_transport(monkeypatch, handler, enable_thinking=False):
        reply = CHAT("system rules", [{"role": "user", "content": "previous message"}, {"role": "assistant", "content": "previous reply"}], "current message", max_tokens=512)
    assert reply == "收到。"
    assert str(requests[0].url) == "https://api.siliconflow.cn/v1/chat/completions"
    body = json.loads(requests[0].content)
    assert body["model"] == "dialogue-model"
    assert body["max_tokens"] == 512
    assert "max_completion_tokens" not in body
    assert body["enable_thinking"] is False
    assert "thinking" not in body
    assert [msg["role"] for msg in body["messages"]] == ["system", "user", "assistant", "user"]
    assert body["messages"][-1]["content"] == "current message"


@pytest.mark.parametrize("purpose", ["router", "mood"])
def test_router_and_mood_use_cheaper_model(monkeypatch, purpose):
    requests = []

    def handler(request):
        requests.append(json.loads(request.content))
        return httpx.Response(200, json=completion("low"))

    with setup_transport(monkeypatch, handler):
        CHAT("classify", [], "message", purpose=purpose)
    assert requests[0]["model"] == "cheap-router-model"


def test_reasoning_only_response_is_never_returned_to_user(monkeypatch):
    with setup_transport(monkeypatch, lambda request: httpx.Response(200, json=completion("", reasoning_content="private hidden reasoning"))):
        with pytest.raises(RuntimeError, match="正文") as caught:
            CHAT("system", [], "message")
    assert "private hidden reasoning" not in str(caught.value)


def test_truncated_response_is_rejected(monkeypatch):
    payload = completion("incomplete response")
    payload["choices"][0]["finish_reason"] = "length"
    with setup_transport(monkeypatch, lambda request: httpx.Response(200, json=payload)):
        with pytest.raises(RuntimeError, match="截断"):
            CHAT("system", [], "message")


def test_provider_error_body_is_not_exposed(monkeypatch):
    secret = "sk-provider-sensitive-data"
    with setup_transport(monkeypatch, lambda request: httpx.Response(401, json={"error": {"message": secret}})):
        with pytest.raises(RuntimeError, match="401") as caught:
            CHAT("system", [], "message")
    assert secret not in str(caught.value)


def test_glm_extension_is_provider_specific(monkeypatch):
    requests = []

    def handler(request):
        requests.append(json.loads(request.content))
        return httpx.Response(200, json=completion())

    with setup_transport(monkeypatch, handler, provider="openai", thinking_disabled=True, enable_thinking=False):
        CHAT("system", [], "message")
    assert requests[0]["thinking"] == {"type": "disabled"}
    assert "enable_thinking" not in requests[0]
