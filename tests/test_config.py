import json
from pathlib import Path

import pytest

import configure


@pytest.mark.parametrize("url,expected", [
    ("https://api.deepseek.com", "https://api.deepseek.com"),
    ("https://api.siliconflow.cn/v1/", "https://api.siliconflow.cn/v1"),
    ("https://api.siliconflow.cn/v1/chat/completions", "https://api.siliconflow.cn/v1"),
    ("http://localhost:11434/v1/chat/completions/", "http://localhost:11434/v1"),
])
def test_legacy_endpoint_is_normalized_for_sdk(url, expected):
    assert configure.normalize_base_url(url) == expected


@pytest.mark.parametrize("url", ["api.deepseek.com", "ftp://example.com/v1",
                                 "https://user:secret@example.com/v1", "https://example.com/v1?key=secret"])
def test_unsafe_or_invalid_base_url_is_rejected(url):
    with pytest.raises(ValueError):
        configure.normalize_base_url(url)


def test_no_key_means_not_configured():
    assert configure.load_config() is None


def test_defaults_target_deepseek_and_think_at_low(monkeypatch):
    monkeypatch.setenv("HEARTBOT_API_KEY", "test-only-key")
    config = configure.load_config()
    assert config["base_url"] == configure.DEFAULT_BASE_URL == "https://api.deepseek.com"
    assert config["model"] == config["router_model"] == configure.DEFAULT_MODEL
    assert config["reasoning_effort"] == "low"
    assert (config["timeout"], config["max_retries"]) == (60, 1)


def test_environment_selects_any_compatible_service(monkeypatch):
    monkeypatch.setenv("HEARTBOT_BASE_URL", "https://openrouter.ai/api/v1/")
    monkeypatch.setenv("HEARTBOT_API_KEY", "test-only-key")
    monkeypatch.setenv("HEARTBOT_MODEL", "deepseek/deepseek-v4-flash")
    monkeypatch.setenv("HEARTBOT_ROUTER_MODEL", "qwen/qwen3.6-flash")
    monkeypatch.setenv("HEARTBOT_REASONING_EFFORT", " High ")
    config = configure.load_config()
    assert config["base_url"] == "https://openrouter.ai/api/v1"
    assert config["model"] == "deepseek/deepseek-v4-flash"
    assert config["router_model"] == "qwen/qwen3.6-flash"
    assert config["reasoning_effort"] == "high"


def test_dotenv_is_read_and_process_environment_wins(monkeypatch):
    Path(configure.ENV_PATH).write_text("HEARTBOT_API_KEY=dotenv-key\nHEARTBOT_MODEL=dotenv-model\n")
    assert configure.load_config()["api_key"] == "dotenv-key"
    monkeypatch.setenv("HEARTBOT_MODEL", "shell-model")
    config = configure.load_config()
    assert (config["api_key"], config["model"]) == ("dotenv-key", "shell-model")


def test_interactive_file_config_remains_usable():
    Path(configure.CONFIG_PATH).write_text(json.dumps({
        "api_key": "local-test-key", "base_url": "http://localhost:11434/v1/chat/completions",
        "model": "local-model", "reasoning_effort": "off",
    }))
    config = configure.load_config()
    assert config["base_url"] == "http://localhost:11434/v1"
    assert (config["api_key"], config["model"], config["reasoning_effort"]) == ("local-test-key", "local-model", "off")


def test_a_file_key_is_never_sent_to_an_environment_url(monkeypatch):
    Path(configure.CONFIG_PATH).write_text(json.dumps({
        "api_key": "file-secret", "base_url": "https://api.deepseek.com", "model": "deepseek-flash",
    }))
    monkeypatch.setenv("HEARTBOT_BASE_URL", "https://other-service.example/v1")
    assert configure.load_config() is None
    monkeypatch.setenv("HEARTBOT_API_KEY", "env-key")
    config = configure.load_config()
    assert (config["base_url"], config["api_key"]) == ("https://other-service.example/v1", "env-key")


def test_an_environment_key_alone_keeps_the_default_url(monkeypatch):
    Path(configure.CONFIG_PATH).write_text(json.dumps({"api_key": "file-secret", "base_url": "https://file.example/v1"}))
    monkeypatch.setenv("HEARTBOT_API_KEY", "env-key")
    config = configure.load_config()
    assert (config["base_url"], config["api_key"]) == (configure.DEFAULT_BASE_URL, "env-key")


def test_retired_siliconflow_variables_are_ignored(monkeypatch):
    monkeypatch.setenv("SILICONFLOW_API_KEY", "old-name-key")
    monkeypatch.setenv("SILICON_FLOW_API_KEY", "old-alias-key")
    assert configure.load_config() is None


@pytest.mark.parametrize("name,value", [
    ("HEARTBOT_REASONING_EFFORT", "fast"),
    ("HEARTBOT_REASONING_EFFORT", "xhigh"),
    ("HEARTBOT_TIMEOUT", "0"),
    ("HEARTBOT_MAX_RETRIES", "9"),
])
def test_invalid_settings_are_rejected(monkeypatch, name, value):
    monkeypatch.setenv("HEARTBOT_API_KEY", "test-only-key")
    monkeypatch.setenv(name, value)
    with pytest.raises(ValueError):
        configure.load_config()
