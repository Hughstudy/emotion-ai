#!/usr/bin/env python3
"""Process environment > project .env > legacy config.json; provider-scoped keys."""
import getpass
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import dotenv_values

HERE = Path(__file__).resolve().parent
CONFIG_PATH = HERE / "config.json"
ENV_PATH = HERE.parent / ".env"
SILICONFLOW_BASE_URL = "https://api.siliconflow.cn/v1"
SILICONFLOW_MODEL = "deepseek-ai/DeepSeek-V4.1-Flash"


def normalize_base_url(url):
    """ChatOpenAI wants the API root; accept old full completion URLs too."""
    url = str(url).strip().rstrip("/")
    if url.endswith("/chat/completions"):
        url = url[:-len("/chat/completions")]
    parsed = urlsplit(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("Base URL 必须是有效的 http(s) API 地址")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("Base URL 不允许包含凭据、查询参数或片段")
    return url


def _provider_for_url(url):
    host = (urlsplit(str(url)).hostname or "").lower()
    return "siliconflow" if host in {"api.siliconflow.cn", "api.siliconflow.com"} else "openai"


def _bool(value, name):
    if isinstance(value, bool):
        return value
    if str(value).lower() in ("1", "true", "yes", "y"):
        return True
    if str(value).lower() in ("0", "false", "no", "n"):
        return False
    raise ValueError(f"{name} 应为 true 或 false")


def load_config():
    cfg = {}
    if Path(CONFIG_PATH).exists():
        try:
            cfg = json.loads(Path(CONFIG_PATH).read_text(encoding="utf-8"))
        except (ValueError, OSError):
            raise ValueError("无法读取 code/config.json，请检查 JSON 格式") from None
        if not isinstance(cfg, dict):
            raise ValueError("code/config.json 必须是 JSON 对象")
    file_env = dotenv_values(ENV_PATH, interpolate=False)
    env = {**file_env, **os.environ}
    # Support the user's existing shell naming as well as the documented alias.
    for suffix in ("API_KEY", "BASE_URL", "MODEL", "ROUTER_MODEL", "ENABLE_THINKING"):
        for source in (os.environ, file_env):
            value = source.get("SILICONFLOW_" + suffix) or source.get("SILICON_FLOW_" + suffix)
            if value:
                env["SILICONFLOW_" + suffix] = value
                break
    file_provider = cfg.get("provider") or _provider_for_url(cfg.get("base_url", ""))
    provider = env.get("HEARTBOT_PROVIDER") or (
        "siliconflow" if env.get("SILICONFLOW_API_KEY") else file_provider
    )
    provider = provider.strip().lower()
    if provider not in {"siliconflow", "openai"}:
        raise ValueError("HEARTBOT_PROVIDER 只支持 siliconflow 或 openai（兼容接口）")
    # Switching provider must not reuse a different service's URL, model or secret.
    selected = dict(cfg) if provider == file_provider else {}
    prefix = "SILICONFLOW" if provider == "siliconflow" else "OPENAI"
    default_base = SILICONFLOW_BASE_URL if provider == "siliconflow" else "https://api.openai.com/v1"
    default_model = SILICONFLOW_MODEL if provider == "siliconflow" else "gpt-4o-mini"
    selected.update(
        provider=provider,
        base_url=normalize_base_url(env.get(prefix + "_BASE_URL") or selected.get("base_url") or default_base),
        api_key=env.get(prefix + "_API_KEY") or selected.get("api_key") or "",
        model=env.get(prefix + "_MODEL") or selected.get("model") or default_model,
    )
    if not selected["api_key"].strip():
        return None
    if provider == "openai" and _provider_for_url(selected["base_url"]) == "siliconflow":
        raise ValueError("硅基流动地址请使用 HEARTBOT_PROVIDER=siliconflow 和 SILICONFLOW_API_KEY")
    selected["router_model"] = env.get(prefix + "_ROUTER_MODEL") or selected.get("router_model") or selected["model"]
    selected["timeout"] = float(env.get("HEARTBOT_TIMEOUT") or selected.get("timeout", 60))
    selected["max_retries"] = int(env.get("HEARTBOT_MAX_RETRIES") or selected.get("max_retries", 1))
    if not 0 < selected["timeout"] <= 300 or not 0 <= selected["max_retries"] <= 5:
        raise ValueError("timeout 应为 (0, 300] 秒，max_retries 应为 0–5")
    if provider == "siliconflow":
        default_thinking = False if selected["model"] == SILICONFLOW_MODEL else None
        thinking = env.get("SILICONFLOW_ENABLE_THINKING", selected.get("enable_thinking", default_thinking))
        if thinking is not None and str(thinking).strip():
            selected["enable_thinking"] = _bool(thinking, "SILICONFLOW_ENABLE_THINKING")
        else:
            selected.pop("enable_thinking", None)
    if "thinking_disabled" in selected:
        selected["thinking_disabled"] = _bool(selected["thinking_disabled"], "thinking_disabled")
    return selected


def save_config(cfg):
    fd = os.open(CONFIG_PATH, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        os.fchmod(handle.fileno(), 0o600)
        json.dump(cfg, handle, ensure_ascii=False, indent=2)
    print(f"已保存到 {CONFIG_PATH}（已被 git 忽略）")


def prompt_config():
    print("晚风 HeartBot — 硅基流动 / OpenAI 兼容接口配置")
    choice = input("服务 [1 硅基流动 / 2 其他 OpenAI 兼容接口，默认 1]: ").strip()
    provider = "openai" if choice == "2" else "siliconflow"
    default_base = SILICONFLOW_BASE_URL if provider == "siliconflow" else "https://api.openai.com/v1"
    base = normalize_base_url(input(f"Base URL [{default_base}]: ").strip() or default_base)
    key = getpass.getpass("API Key（不回显）: ").strip()
    if not key:
        raise ValueError("API Key 不能为空；本地兼容服务可填其要求的占位值")
    default_model = SILICONFLOW_MODEL if provider == "siliconflow" else "gpt-4o-mini"
    model = input(f"模型 ID [{default_model}，以平台可用列表为准]: ").strip() or default_model
    cfg = {"provider": provider, "base_url": base, "api_key": key, "model": model}
    if provider == "siliconflow":
        if input("该模型支持关闭思考时，是否关闭？[y/N]: ").strip().lower() == "y":
            cfg["enable_thinking"] = False
    else:
        cfg["thinking_disabled"] = input("是否使用 GLM thinking disabled 扩展？[y/N]: ").strip().lower() == "y"
    save_config(cfg)
    return cfg


if __name__ == "__main__":
    existing = load_config()
    if existing:
        print(f"当前服务: {existing['provider']}，模型: {existing['model']}")
        print("环境变量和项目 .env 优先于交互配置文件。")
        if input("重新写入文件配置？[y/N]: ").strip().lower() != "y":
            raise SystemExit(0)
    prompt_config()
