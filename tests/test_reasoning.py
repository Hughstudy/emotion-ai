"""Thinking-effort fields per provider, chosen from the Base URL host."""
import pytest

import reasoning

OPENAI = "https://api.openai.com/v1"
OPENROUTER = "https://openrouter.ai/api/v1"
SILICONFLOW = "https://api.siliconflow.cn/v1"
DEEPSEEK = "https://api.deepseek.com"
ZHIPU = "https://open.bigmodel.cn/api/paas/v4"


@pytest.mark.parametrize("url,provider", [
    (OPENAI, "openai"),
    (OPENROUTER, "openrouter"),
    (SILICONFLOW, "siliconflow"),
    ("https://api.siliconflow.com/v1/", "siliconflow"),
    (DEEPSEEK, "deepseek"),
    ("https://dashscope.aliyuncs.com/compatible-mode/v1", "dashscope"),
    ("https://ws-1.cn-beijing.maas.aliyuncs.com/compatible-mode/v1", "dashscope"),
    ("https://ark.cn-beijing.volces.com/api/v3", "volcengine"),
    (ZHIPU, "zhipu"),
    ("https://api.z.ai/api/paas/v4", "zhipu"),
    ("https://generativelanguage.googleapis.com/v1beta/openai/", "generic"),
    ("http://localhost:11434/v1", "generic"),
    # Look-alike hosts are not the provider.
    ("https://api.deepseek.com.evil.example/v1", "generic"),
    ("https://notopenrouter.ai/api/v1", "generic"),
])
def test_provider_is_recognised_by_host(url, provider):
    assert reasoning.provider_for(url) == provider


@pytest.mark.parametrize("url,model,expected", [
    (OPENAI, "gpt-5.2-mini", {"reasoning_effort": "low"}),
    (OPENAI, "o4-mini", {"reasoning_effort": "low"}),
    (OPENROUTER, "deepseek/deepseek-v4-flash", {"reasoning": {"effort": "low"}}),
    (SILICONFLOW, "deepseek-ai/DeepSeek-V4.1-Flash", {"enable_thinking": True, "reasoning_effort": "low"}),
    (DEEPSEEK, "deepseek-flash", {"thinking": {"type": "enabled"}, "reasoning_effort": "low"}),
    ("https://ark.cn-beijing.volces.com/api/v3", "doubao-seed-2-1-pro",
     {"thinking": {"type": "enabled"}, "reasoning_effort": "low"}),
    ("https://generativelanguage.googleapis.com/v1beta/openai/", "gemini-3-flash", {"reasoning_effort": "low"}),
])
def test_low_effort_fields(url, model, expected):
    assert reasoning.reasoning_params(url, model, "low") == expected


@pytest.mark.parametrize("url,model,expected", [
    (OPENAI, "gpt-5.2", {"reasoning_effort": "none"}),
    (OPENAI, "gpt-5", {"reasoning_effort": "low"}),  # GPT-5 has no "none".
    (OPENAI, "o3", {"reasoning_effort": "low"}),
    (OPENAI, "gpt-6.2-sol", {"reasoning_effort": "low"}),
    (OPENROUTER, "qwen/qwen3.6-plus", {"reasoning": {"effort": "none"}}),
    (SILICONFLOW, "deepseek-ai/DeepSeek-V4.1-Flash", {"enable_thinking": False}),
    (DEEPSEEK, "deepseek-flash", {"thinking": {"type": "disabled"}}),
    (ZHIPU, "glm-5.2", {"thinking": {"type": "disabled"}}),
    ("http://localhost:8000/v1", "local-model", {}),
])
def test_off_uses_each_providers_own_switch(url, model, expected):
    assert reasoning.reasoning_params(url, model, "off") == expected


@pytest.mark.parametrize("model", ["gpt-4o", "gpt-4.1-mini", "gpt-5-chat-latest", "openai/gpt-4o"])
def test_openai_models_without_reasoning_get_nothing(model):
    assert reasoning.reasoning_params(OPENAI, model, "low") == {}
    assert reasoning.reasoning_params(OPENAI, model, "off") == {}


def test_instruct_models_have_no_thinking_switch():
    model = "Qwen/Qwen3-30B-A3B-Instruct-2507"
    assert reasoning.reasoning_params(SILICONFLOW, model, "low") == {}
    assert reasoning.reasoning_params(SILICONFLOW, model, "off") == {}


def test_zhipu_medium_becomes_high_and_responses_api_uses_reasoning_object():
    assert reasoning.reasoning_params(ZHIPU, "glm-5.4", "medium")["reasoning_effort"] == "high"
    assert reasoning.reasoning_params(OPENAI, "gpt-6.2-sol", "low", api="responses") == {"reasoning": {"effort": "low"}}


def test_apply_replaces_conflicting_fields_and_keeps_the_rest():
    body = {"model": "deepseek-flash", "messages": [], "stream": True, "temperature": 0.7,
            "reasoning_effort": "high", "enable_thinking": True, "thinking_budget": 512}
    result = reasoning.apply_reasoning(body, DEEPSEEK, "deepseek-flash", "low")
    assert result == {"model": "deepseek-flash", "messages": [], "stream": True, "temperature": 0.7,
                      "thinking": {"type": "enabled"}, "reasoning_effort": "low"}
    assert body["reasoning_effort"] == "high"  # The input is not mutated.


def test_apply_drops_sampling_that_openai_reasoning_models_refuse():
    body = {"messages": [], "temperature": 0.7, "top_p": 0.9}
    assert "temperature" not in reasoning.apply_reasoning(body, OPENAI, "gpt-5.2", "low")
    assert reasoning.apply_reasoning(body, OPENAI, "gpt-5.2", "off")["temperature"] == 0.7
    assert reasoning.apply_reasoning(body, OPENAI, "gpt-4o", "low")["temperature"] == 0.7
    assert reasoning.apply_reasoning(body, DEEPSEEK, "deepseek-flash", "low")["temperature"] == 0.7


@pytest.mark.parametrize("effort", ["xhigh", "max", "", None])
def test_untranslated_values_pass_through(effort):
    body = {"messages": [], "reasoning_effort": "xhigh"}
    assert reasoning.apply_reasoning(body, OPENROUTER, "x-ai/grok-4.7", effort) is body


def test_none_is_an_alias_for_off():
    assert reasoning.normalize_effort(" None ") == "off"
    assert reasoning.reasoning_params(DEEPSEEK, "deepseek-flash", "none") == {"thinking": {"type": "disabled"}}


def test_openai_chat_tools_force_none_from_gpt_5_4():
    body = {"messages": [], "tools": [{"type": "function"}], "reasoning_effort": "low"}
    assert reasoning.prepare_tool_turns(body, OPENAI, "gpt-5.4-mini")["reasoning_effort"] == "none"
    assert reasoning.prepare_tool_turns(body, OPENAI, "gpt-5.2")["reasoning_effort"] == "low"
    assert reasoning.prepare_tool_turns(body, OPENAI, "gpt-5.4-mini", api="responses")["reasoning_effort"] == "low"
    assert reasoning.prepare_tool_turns({**body, "tools": []}, OPENAI, "gpt-5.4-mini")["reasoning_effort"] == "low"


def test_deepseek_tool_call_turns_get_reasoning_content():
    call = {"role": "assistant", "content": None, "tool_calls": [{"id": "call-1"}]}
    kept = {"role": "assistant", "content": None, "tool_calls": [{"id": "call-2"}], "reasoning_content": "kept"}
    body = {"messages": [{"role": "user", "content": "hi"}, call, {"role": "tool", "content": "skill"}, kept],
            "thinking": {"type": "enabled"}}
    messages = reasoning.prepare_tool_turns(body, DEEPSEEK, "deepseek-flash")["messages"]
    assert messages[1]["reasoning_content"] == ""
    assert messages[3]["reasoning_content"] == "kept"
    assert "reasoning_content" not in messages[0] and "reasoning_content" not in call
    disabled = {**body, "thinking": {"type": "disabled"}}
    assert "reasoning_content" not in reasoning.prepare_tool_turns(disabled, DEEPSEEK, "deepseek-flash")["messages"][1]
    assert "reasoning_content" not in reasoning.prepare_tool_turns(body, SILICONFLOW, "deepseek-ai/DeepSeek-V4.1-Flash")["messages"][1]


def test_module_stays_inlinable_into_open_webui():
    source = open(reasoning.__file__, encoding="utf-8").read()
    imports = [line for line in source.splitlines() if line.startswith(("import ", "from "))]
    assert imports == ["import re", "from urllib.parse import urlsplit"]
