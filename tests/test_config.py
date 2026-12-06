import json
from pathlib import Path

import pytest

import configure


@pytest.mark.parametrize("url,expected", [
    ("https://api.siliconflow.cn/v1", "https://api.siliconflow.cn/v1"),
    ("https://api.siliconflow.cn/v1/", "https://api.siliconflow.cn/v1"),
    ("https://api.siliconflow.cn/v1/chat/completions", "https://api.siliconflow.cn/v1"),
    ("http://localhost:11434/v1/chat/completions/", "http://localhost:11434/v1"),
])
def test_legacy_endpoint_is_normalized_for_sdk(url, expected):
    assert configure.normalize_base_url(url) == expected


def test_siliconflow_environment_configuration(monkeypatch):
    monkeypatch.setenv("HEARTBOT_PROVIDER", "siliconflow")
    monkeypatch.setenv("SILICONFLOW_API_KEY", "siliconflow-test-key")
    monkeypatch.setenv("SILICONFLOW_MODEL", "Qwen/test-model")
    config = configure.load_config()
    assert config["provider"] == "siliconflow"
    assert config["api_key"] == "siliconflow-test-key"
    assert config["model"] == "Qwen/test-model"
    assert config["base_url"] == "https://api.siliconflow.cn/v1"


def test_explicit_provider_does_not_inherit_other_provider_secret(monkeypatch):
    Path(configure.CONFIG_PATH).write_text(json.dumps({"provider": "openai", "api_key": "openai-secret", "base_url": "https://api.openai.com/v1", "model": "old-model"}))
    monkeypatch.setenv("HEARTBOT_PROVIDER", "siliconflow")
    monkeypatch.setenv("SILICONFLOW_MODEL", "Qwen/test-model")
    try:
        config = configure.load_config()
    except (ValueError, RuntimeError):
        return  # A missing provider-specific credential may be rejected early.
    assert not config or config.get("api_key") != "openai-secret"


def test_environment_overrides_same_provider_file(monkeypatch):
    Path(configure.CONFIG_PATH).write_text(json.dumps({"provider": "siliconflow", "api_key": "old-key", "base_url": "https://api.siliconflow.cn/v1/chat/completions", "model": "old-model"}))
    monkeypatch.setenv("SILICONFLOW_API_KEY", "new-key")
    monkeypatch.setenv("SILICONFLOW_MODEL", "new-model")
    config = configure.load_config()
    assert config["api_key"] == "new-key"
    assert config["model"] == "new-model"
    assert config["base_url"] == "https://api.siliconflow.cn/v1"


def test_legacy_config_remains_usable():
    Path(configure.CONFIG_PATH).write_text(json.dumps({"api_key": "local-test-key", "base_url": "http://localhost:11434/v1/chat/completions", "model": "local-model", "thinking_disabled": False}))
    config = configure.load_config()
    assert config["model"] == "local-model"
    assert config["api_key"] == "local-test-key"
    assert config["base_url"] == "http://localhost:11434/v1"


def test_existing_shell_aliases_are_supported(monkeypatch):
    monkeypatch.setenv("SILICON_FLOW_API_KEY", "shell-alias-key")
    monkeypatch.setenv("SILICON_FLOW_BASE_URL", "https://api.siliconflow.cn/v1/chat/completions")
    monkeypatch.setenv("SILICON_FLOW_MODEL", "alias-model")
    config = configure.load_config()
    assert config["provider"] == "siliconflow"
    assert config["api_key"] == "shell-alias-key"
    assert config["base_url"] == "https://api.siliconflow.cn/v1"
    assert config["model"] == "alias-model"


def test_shell_alias_overrides_dotenv_canonical_key(monkeypatch):
    Path(configure.ENV_PATH).write_text("SILICONFLOW_API_KEY=dotenv-key\nSILICONFLOW_MODEL=dotenv-model\n")
    monkeypatch.setenv("SILICON_FLOW_API_KEY", "shell-key")
    monkeypatch.setenv("SILICON_FLOW_MODEL", "shell-model")
    config = configure.load_config()
    assert config["api_key"] == "shell-key"
    assert config["model"] == "shell-model"


def test_canonical_shell_name_wins_when_both_aliases_exist(monkeypatch):
    monkeypatch.setenv("SILICONFLOW_API_KEY", "canonical-key")
    monkeypatch.setenv("SILICON_FLOW_API_KEY", "alias-key")
    assert configure.load_config()["api_key"] == "canonical-key"
