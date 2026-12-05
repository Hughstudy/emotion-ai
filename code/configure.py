#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
configure.py — 首次运行配置：OpenAI 兼容 API
交互式输入 base_url / API key / 模型名，写入 config.json（已被 .gitignore 忽略，不会提交）。
"""
import json, os, getpass

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(HERE, "config.json")

def normalize_base_url(url):
    """接受多种写法: https://api.openai.com/v1 / .../v4 / 带 /chat/completions 的完整地址"""
    url = url.strip().rstrip("/")
    if url.endswith("/chat/completions"):
        return url
    return url + "/chat/completions"

def prompt_config():
    print("晚风 HeartBot — API 配置（OpenAI 兼容接口）")
    print("支持任何 /v1/chat/completions 兼容服务（OpenAI / GLM / DeepSeek / Ollama / vLLM 等）\n")
    base = input("Base URL (如 https://api.openai.com/v1): ").strip()
    while not base:
        base = input("Base URL 不能为空，请重新输入: ").strip()
    key = getpass.getpass("API Key (输入时不回显): ").strip()
    model = input("模型名 (如 gpt-4o-mini，直接回车用默认 gpt-4o-mini): ").strip() or "gpt-4o-mini"
    td = input("是否禁用推理模式 thinking? (zai/GLM coding 端点需要，其他填 n) [y/N]: ").strip().lower() == "y"
    cfg = {"base_url": normalize_base_url(base), "api_key": key, "model": model, "thinking_disabled": td}
    save_config(cfg)
    return cfg

def save_config(cfg):
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    os.chmod(CONFIG_PATH, 0o600)
    print(f"\n已保存到 {CONFIG_PATH}（不会提交到 git）")

def load_config():
    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, encoding="utf-8") as f:
            cfg = json.load(f)
        if "chat/completions" not in cfg.get("base_url", ""):
            cfg["base_url"] = normalize_base_url(cfg["base_url"])
        return cfg
    return None

if __name__ == "__main__":
    existing = load_config()
    if existing:
        print(f"已有配置: base_url={existing['base_url']} model={existing['model']}")
        if input("重新配置? [y/N]: ").strip().lower() != "y":
            raise SystemExit(0)
    prompt_config()
    print("完成。现在可以运行: python heartbot.py")
