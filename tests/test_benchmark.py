import json

from langchain_core.messages import AIMessage

import benchmark_models
import configure
import llm

REAL_CHAT = llm.chat


def test_benchmark_is_offline_without_explicit_live(capsys):
    assert benchmark_models.main([]) == 0
    assert "未调用 API" in capsys.readouterr().out


def test_benchmark_records_graph_calls_and_usage(monkeypatch, tmp_path):
    monkeypatch.setattr(configure, "load_config", lambda: {"provider": "siliconflow", "api_key": "test-secret", "base_url": "https://api.siliconflow.cn/v1", "model": "initial-model"})
    monkeypatch.setattr(llm, "chat", REAL_CHAT)
    configurations = []

    def create_model(config, temperature, max_tokens):
        configurations.append(config)

        class Model:
            def invoke(self, messages):
                content = '{"skill":"hold-space","reason":"测试选择"}' if max_tokens == 200 else "我听到了。"
                return AIMessage(content=content, usage_metadata={"input_tokens": 10, "output_tokens": 3, "total_tokens": 13}, response_metadata={"finish_reason": "stop"})

        return Model()

    monkeypatch.setattr(llm, "create_model", create_model)
    output = tmp_path / "benchmark.json"
    assert benchmark_models.main(["--live", "--output", str(output)]) == 0
    report = json.loads(output.read_text())
    assert report["call_count"] == 9
    assert len(report["cases"]) == 5
    assert report["reported_usage"] == {"input_tokens": 90, "output_tokens": 27, "total_tokens": 117}
    assert report["calls_missing_usage"] == 0
    assert report["prompts_unchanged"]
    assert all(config["max_retries"] == 0 for config in configurations)
    assert all(config["model"] == benchmark_models.DEFAULT_MODEL for config in configurations)
    assert "test-secret" not in output.read_text()
    assert report["cases"][0]["reason"] == "high-emotion-guard"
    assert report["cases"][1]["reason"] == "测试选择"


def test_native_instruct_omits_thinking_switch():
    config = {"model": "Qwen/Qwen3-30B-A3B-Instruct-2507", "enable_thinking": False}
    assert "enable_thinking" not in benchmark_models.apply_thinking_policy(config)
    assert config["enable_thinking"] is False
