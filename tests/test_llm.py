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
        "api_key": "test-only-key", "base_url": "https://api.siliconflow.cn/v1",
        "model": "dialogue-model", "router_model": "cheap-router-model",
        "reasoning_effort": "low", "max_retries": 0,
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


def capture(requests, content="收到。", **message_extra):
    def handler(request):
        requests.append(request)
        return httpx.Response(200, json=completion(content, **message_extra))
    return handler


def test_wire_format_and_history(monkeypatch):
    requests = []
    with setup_transport(monkeypatch, capture(requests), reasoning_effort="off"):
        reply = CHAT("system rules", [{"role": "user", "content": "previous message"}, {"role": "assistant", "content": "previous reply"}], "current message", max_tokens=512)
    assert reply == "收到。"
    assert str(requests[0].url) == "https://api.siliconflow.cn/v1/chat/completions"
    body = json.loads(requests[0].content)
    assert body["model"] == "dialogue-model"
    assert body["max_tokens"] == 512
    assert body["temperature"] == 0.7
    assert "max_completion_tokens" not in body
    assert body["enable_thinking"] is False
    assert "thinking" not in body
    assert [msg["role"] for msg in body["messages"]] == ["system", "user", "assistant", "user"]
    assert body["messages"][-1]["content"] == "current message"


@pytest.mark.parametrize("purpose", ["router", "mood"])
def test_router_and_mood_use_cheaper_model(monkeypatch, purpose):
    requests = []
    with setup_transport(monkeypatch, capture(requests, "low")):
        CHAT("classify", [], "message", purpose=purpose)
    assert json.loads(requests[0].content)["model"] == "cheap-router-model"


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


def test_missing_configuration_names_the_variables(monkeypatch):
    monkeypatch.setattr(configure, "load_config", lambda: None)
    with pytest.raises(RuntimeError, match="HEARTBOT_API_KEY"):
        CHAT("system", [], "message")


def test_dialogue_thinks_at_the_configured_effort(monkeypatch):
    requests = []
    with setup_transport(monkeypatch, capture(requests, "可见回复", reasoning_content="private hidden reasoning")):
        reply = CHAT("system", [], "message")
    assert reply == "可见回复"
    body = json.loads(requests[0].content)
    assert body["enable_thinking"] is True
    assert body["reasoning_effort"] == "low"


@pytest.mark.parametrize("purpose", ["router", "mood", "memory", "evaluator"])
def test_classification_routing_and_memory_never_think(monkeypatch, purpose):
    requests = []
    with setup_transport(monkeypatch, capture(requests, "low"), reasoning_effort="high"):
        CHAT("classify", [], "message", purpose=purpose)
    body = json.loads(requests[0].content)
    assert body["enable_thinking"] is False
    assert "reasoning_effort" not in body


def test_deepseek_fields_follow_the_base_url(monkeypatch):
    requests = []
    with setup_transport(monkeypatch, capture(requests), base_url="https://api.deepseek.com"):
        CHAT("system", [], "message")
        CHAT("classify", [], "message", purpose="router")
    dialogue, router = (json.loads(request.content) for request in requests)
    assert str(requests[0].url) == "https://api.deepseek.com/chat/completions"
    assert dialogue["thinking"] == {"type": "enabled"} and dialogue["reasoning_effort"] == "low"
    assert router["thinking"] == {"type": "disabled"} and "reasoning_effort" not in router
    assert "enable_thinking" not in dialogue


def test_openai_reasoning_model_gets_its_token_field_and_no_temperature(monkeypatch):
    requests = []
    with setup_transport(monkeypatch, capture(requests), base_url="https://api.openai.com/v1",
                         model="gpt-5.2-mini"):
        CHAT("system", [], "message", max_tokens=300)
    body = json.loads(requests[0].content)
    assert body["reasoning_effort"] == "low"
    assert body["max_completion_tokens"] == 300
    assert "max_tokens" not in body and "temperature" not in body


def test_unknown_host_gets_the_standard_field_only_when_thinking(monkeypatch):
    requests = []
    with setup_transport(monkeypatch, capture(requests), base_url="http://localhost:8000/v1"):
        CHAT("system", [], "message")
        CHAT("classify", [], "message", purpose="router")
    dialogue, router = (json.loads(request.content) for request in requests)
    assert dialogue["reasoning_effort"] == "low"
    assert not {"reasoning_effort", "reasoning", "enable_thinking", "thinking"} & router.keys()
