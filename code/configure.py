#!/usr/bin/env python3
"""Engine config for any OpenAI-compatible Chat Completions service.

Process environment > project .env > code/config.json. The Base URL and API
key always come from the same source, so a key is never sent to an endpoint it
was not configured for. Thinking parameters are mapped per provider by
reasoning.py from the Base URL.
"""
import getpass
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import dotenv_values

import reasoning

HERE = Path(__file__).resolve().parent
CONFIG_PATH = HERE / "config.json"
ENV_PATH = HERE.parent / ".env"
DEFAULT_BASE_URL = "https://api.deepseek.com"
DEFAULT_MODEL = "deepseek-flash"
CONNECTION_VARIABLES = ("HEARTBOT_BASE_URL", "HEARTBOT_API_KEY")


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


def normalize_effort(value):
    effort = str(value).strip().lower()
    if effort not in reasoning.EFFORTS:
        raise ValueError("HEARTBOT_REASONING_EFFORT 应为 off、low、medium 或 high")
    return effort


def load_config():
    cfg = {}
    if Path(CONFIG_PATH).exists():
        try:
            cfg = json.loads(Path(CONFIG_PATH).read_text(encoding="utf-8"))
        except (ValueError, OSError):
            raise ValueError("无法读取 code/config.json，请检查 JSON 格式") from None
        if not isinstance(cfg, dict):
            raise ValueError("code/config.json 必须是 JSON 对象")
    env = {**dotenv_values(ENV_PATH, interpolate=False), **os.environ}
    # Either variable set means the environment owns the whole connection.
    source = env if any(env.get(name) for name in CONNECTION_VARIABLES) else {
        "HEARTBOT_BASE_URL": cfg.get("base_url"), "HEARTBOT_API_KEY": cfg.get("api_key"),
    }
    api_key = str(source.get("HEARTBOT_API_KEY") or "").strip()
    if not api_key:
        return None
    model = env.get("HEARTBOT_MODEL") or cfg.get("model") or DEFAULT_MODEL
    selected = {
        "base_url": normalize_base_url(source.get("HEARTBOT_BASE_URL") or DEFAULT_BASE_URL),
        "api_key": api_key,
        "model": model,
        "router_model": env.get("HEARTBOT_ROUTER_MODEL") or cfg.get("router_model") or model,
        "reasoning_effort": normalize_effort(
            env.get("HEARTBOT_REASONING_EFFORT") or cfg.get("reasoning_effort") or reasoning.DEFAULT_EFFORT),
        "timeout": float(env.get("HEARTBOT_TIMEOUT") or cfg.get("timeout", 60)),
        "max_retries": int(env.get("HEARTBOT_MAX_RETRIES") or cfg.get("max_retries", 1)),
    }
    if not 0 < selected["timeout"] <= 300 or not 0 <= selected["max_retries"] <= 5:
        raise ValueError("timeout 应为 (0, 300] 秒，max_retries 应为 0–5")
    return selected


def save_config(cfg):
    fd = os.open(CONFIG_PATH, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        os.fchmod(handle.fileno(), 0o600)
        json.dump(cfg, handle, ensure_ascii=False, indent=2)
    print(f"已保存到 {CONFIG_PATH}（已被 git 忽略）")


def prompt_config():
    print("晚风 HeartBot — OpenAI 兼容接口配置（DeepSeek、OpenRouter、硅基流动、OpenAI 等）")
    base = normalize_base_url(input(f"Base URL [{DEFAULT_BASE_URL}]: ").strip() or DEFAULT_BASE_URL)
    key = getpass.getpass("API Key（不回显）: ").strip()
    if not key:
        raise ValueError("API Key 不能为空；本地兼容服务可填其要求的占位值")
    model = input(f"模型 ID [{DEFAULT_MODEL}，以平台可用列表为准]: ").strip() or DEFAULT_MODEL
    effort = normalize_effort(
        input(f"思考强度 off/low/medium/high [{reasoning.DEFAULT_EFFORT}]: ").strip() or reasoning.DEFAULT_EFFORT)
    cfg = {"base_url": base, "api_key": key, "model": model, "reasoning_effort": effort}
    save_config(cfg)
    return cfg


if __name__ == "__main__":
    existing = load_config()
    if existing:
        print(f"当前服务: {existing['base_url']}，模型: {existing['model']}")
        print("环境变量和项目 .env 优先于交互配置文件。")
        if input("重新写入文件配置？[y/N]: ").strip().lower() != "y":
            raise SystemExit(0)
    prompt_config()
