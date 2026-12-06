#!/usr/bin/env python3
"""Run a pinned, localhost-only Open WebUI with the Wanfeng prompt and skills.

The UI talks directly to SiliconFlow; this script only configures and starts it.
It never reads .zshrc, stores provider keys, or accesses the old HeartBot database.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen
import zipfile

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "code"))
import configure
from export_openwebui import build_bundle

VERSION = "0.13.5"
RUNTIME = ROOT / ".openwebui"
GENERATED = ROOT / "openwebui" / "generated"
EXECUTABLE = ROOT / ".venv-openwebui" / "bin" / "open-webui"


def server_environment(config: dict, port: int, runtime: Path = RUNTIME) -> dict:
    """Build explicit provider-scoped settings; caller owns secret-file creation."""
    if config.get("provider") != "siliconflow":
        raise ValueError("此入口使用硅基流动，请设置 HEARTBOT_PROVIDER=siliconflow")
    env = dict(os.environ)
    env.update({
        "DATA_DIR": str(runtime / "data"),
        "HF_HOME": str(runtime / "cache" / "huggingface"),
        "XDG_CACHE_HOME": str(runtime / "cache"),
        "WEBUI_NAME": "晚风",
        "WEBUI_AUTH": "False",
        "ENABLE_SIGNUP": "False",
        "ENABLE_PERSISTENT_CONFIG": "False",
        "DEFAULT_LOCALE": "zh-CN",
        "DEFAULT_MODELS": "wanfeng",
        "ENABLE_OLLAMA_API": "False",
        "ENABLE_OPENAI_API": "True",
        "OPENAI_API_BASE_URL": config["base_url"],
        "OPENAI_API_BASE_URLS": config["base_url"],
        "OPENAI_API_KEY": config["api_key"],
        "OPENAI_API_KEYS": config["api_key"],
        "OPENAI_API_CONFIGS": json.dumps({"0": {
            "enable": True, "model_ids": [config["model"]],
            "connection_type": "external",
        }}),
        "ENABLE_SKILL_LAZY_LOADING": "True",
        # One skill-read round, then a final answer; Open WebUI defaults to 1024.
        "CHAT_RESPONSE_MAX_TOOL_CALL_ITERATIONS": "1",
        "ENABLE_TITLE_GENERATION": "False",
        "ENABLE_TAGS_GENERATION": "False",
        "ENABLE_FOLLOW_UP_GENERATION": "False",
        "ENABLE_AUTOCOMPLETE_GENERATION": "False",
        "ENABLE_SEARCH_QUERY_GENERATION": "False",
        "ENABLE_RETRIEVAL_QUERY_GENERATION": "False",
        "ENABLE_MEMORY_BACKGROUND_REVIEW": "False",
        "ENABLE_MEMORIES": "False",
        "ENABLE_WEB_SEARCH": "False",
        "ENABLE_CODE_EXECUTION": "False",
        "ENABLE_CODE_INTERPRETER": "False",
        "ENABLE_IMAGE_GENERATION": "False",
        "ENABLE_AUTOMATIONS": "False",
        "ENABLE_COMMUNITY_SHARING": "False",
        "ENABLE_VERSION_UPDATE_CHECK": "False",
        "ENABLE_EVALUATION_ARENA_MODELS": "False",
        "ENABLE_DIRECT_CONNECTIONS": "False",
        "ENABLE_CHANNELS": "False",
        "ENABLE_NOTES": "False",
        "ENABLE_CALENDAR": "False",
        "OFFLINE_MODE": "True",  # Disables model downloads, not configured cloud APIs.
        "RAG_EMBEDDING_MODEL_AUTO_UPDATE": "False",
        "RAG_EMBEDDING_MODEL": "",
        "ENABLE_RAG_HYBRID_SEARCH": "False",
        "WHISPER_MODEL_AUTO_UPDATE": "False",
        "WHISPER_MODEL": "",
        "ANONYMIZED_TELEMETRY": "False",
        "DO_NOT_TRACK": "True",
        "SCARF_NO_ANALYTICS": "True",
        "CORS_ALLOW_ORIGIN": f"http://127.0.0.1:{port};http://localhost:{port}",
        "AIOHTTP_CLIENT_TIMEOUT": str(int(config.get("timeout", 60))),
    })
    return env


class LocalAPI:
    def __init__(self, port: int):
        self.base = f"http://127.0.0.1:{port}"
        self.token = None

    def request(self, path: str, data=None, *, missing_ok=False):
        headers = {"Content-Type": "application/json"}
        if self.token:
            headers["Authorization"] = "Bearer " + self.token
        body = None if data is None else json.dumps(data, ensure_ascii=False).encode()
        request = Request(self.base + path, data=body, headers=headers)
        try:
            with urlopen(request, timeout=15) as response:
                return json.load(response)
        except HTTPError as exc:
            if missing_ok and exc.code == 404:
                return None
            # Do not include server bodies: they can contain prompts or credentials.
            raise RuntimeError(f"Open WebUI API {path.split('?')[0]} 返回 HTTP {exc.code}") from None

    def signin(self):
        config = self.request("/api/config")
        if config.get("features", {}).get("auth", True):
            raise RuntimeError("此脚本只初始化专用的本机单用户实例，不会登录其他已有实例")
        result = self.request("/api/v1/auths/signin", {"email": "admin@localhost", "password": "admin"})
        self.token = result["token"]


def skill_forms(bundle: Path):
    with zipfile.ZipFile(bundle / "skills.zip") as archive:
        for name in sorted(archive.namelist()):
            if not name.endswith("/SKILL.md"):
                continue
            content = archive.read(name).decode("utf-8")
            frontmatter = yaml.safe_load(content.split("---", 2)[1])
            yield {
                "id": frontmatter["name"], "name": frontmatter["name"],
                "description": frontmatter["description"], "content": content,
                "meta": {}, "is_active": True, "access_grants": [],
            }


def model_needs_sync(existing: dict, desired: dict) -> bool:
    """Compare editable values, accounting for Open WebUI 0.13.5's defaults.

    ModelMeta serializes omitted optional fields as null; GET also derives a
    chat-variable schema. Neither difference should create a model revision.
    The update API explicitly preserves images, voice avatars and model controls
    when omitted, so compare those using the same semantics.
    """
    for key in ("name", "base_model_id", "is_active"):
        if existing.get(key) != desired.get(key):
            return True
    current_params = dict(existing.get("params") or {})
    target_params = dict(desired.get("params") or {})
    if "model_controls" not in target_params:
        current_params.pop("model_controls", None)
    if current_params != target_params:
        return True
    current_meta = dict(existing.get("meta") or {})
    target_meta = dict(desired.get("meta") or {})
    for meta in (current_meta, target_meta):
        meta.pop("chat_variables_schema", None)
    for key in ("profile_image_url", "background_image_url", "voice_avatar"):
        if key not in target_meta:
            current_meta.pop(key, None)
    # Defaults are top-level nullable ModelMeta fields, not nested request params.
    current_meta = {key: value for key, value in current_meta.items() if value is not None}
    target_meta = {key: value for key, value in target_meta.items() if value is not None}
    return current_meta != target_meta


def sync_resources(api: LocalAPI, bundle: Path, *, overwrite=False, model_id=None) -> dict:
    """Create missing resources; explicit sync may update only this bundle's IDs."""
    api.signin()
    counts = {"created": 0, "updated": 0, "kept": 0}
    for form in skill_forms(bundle):
        existing = api.request(f"/api/v1/skills/id/{quote(form['id'])}", missing_ok=True)
        if existing is None:
            api.request("/api/v1/skills/create", form)
            counts["created"] += 1
        elif overwrite and any(existing.get(key) != form[key] for key in ("name", "description", "content", "is_active")):
            update = {**form, "expected_version_id": existing.get("version_id"), "commit_message": "同步晚风仓库技能"}
            api.request(f"/api/v1/skills/id/{quote(form['id'])}/update", update)
            counts["updated"] += 1
        else:
            counts["kept"] += 1
    model = json.loads((bundle / "wanfeng-model.json").read_text(encoding="utf-8"))
    if model_id:
        model["base_model_id"] = model_id
    existing = api.request(f"/api/v1/models/model?id={quote(model['id'])}", missing_ok=True)
    if existing is None:
        api.request("/api/v1/models/create", model)
        counts["created"] += 1
    elif overwrite and model_needs_sync(existing, model):
        api.request("/api/v1/models/model/update", {**model, "commit_message": "同步晚风仓库配置"})
        counts["updated"] += 1
    else:
        counts["kept"] += 1
    return counts


def serve(port: int):
    if not EXECUTABLE.exists():
        raise RuntimeError("先安装：uv venv --python 3.12 .venv-openwebui，然后 uv pip install --python .venv-openwebui/bin/python -r openwebui/requirements.txt")
    config = configure.load_config()
    if not config:
        raise RuntimeError("没有硅基流动密钥；请从已加载 .zshrc 的终端启动，或填写项目 .env")
    with socket.socket() as sock:
        if sock.connect_ex(("127.0.0.1", port)) == 0:
            raise RuntimeError(f"本机端口 {port} 已占用；使用 --port 选择其他端口，或对已有实例执行 sync")
    RUNTIME.mkdir(mode=0o700, exist_ok=True)
    RUNTIME.chmod(0o700)
    secret_path = RUNTIME / "secret.key"
    if not secret_path.exists():
        fd = os.open(secret_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "w") as handle:
            handle.write(secrets.token_hex(32))
    env = server_environment(config, port)
    env["WEBUI_SECRET_KEY"] = secret_path.read_text().strip()
    process = subprocess.Popen([str(EXECUTABLE), "serve", "--host", "127.0.0.1", "--port", str(port)], env=env, cwd=RUNTIME)
    try:
        api = LocalAPI(port)
        deadline = time.monotonic() + 180
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError("Open WebUI 启动失败，请查看上方启动日志")
            try:
                if api.request("/health").get("status"):
                    break
            except (URLError, OSError, RuntimeError):
                pass
            time.sleep(0.5)
        else:
            raise RuntimeError("Open WebUI 启动超时")
        counts = sync_resources(api, GENERATED, model_id=config["model"])
        print(f"晚风已就绪：http://127.0.0.1:{port}/?model=wanfeng；资源：{counts}", flush=True)
        print("按 Ctrl+C 停止。修改源提示词后，另开终端运行同一脚本的 sync 命令。", flush=True)
        process.wait()
    except KeyboardInterrupt:
        pass
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("start", "sync", "export"), nargs="?", default="start")
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535:
        parser.error("port 必须在 1–65535 之间")
    try:
        build_bundle(ROOT, GENERATED)
        if args.command == "export":
            print(f"已生成可导入资源：{GENERATED}")
        elif args.command == "sync":
            config = configure.load_config()
            print(sync_resources(LocalAPI(args.port), GENERATED, overwrite=True, model_id=config["model"] if config else None))
        else:
            serve(args.port)
    except (RuntimeError, ValueError, URLError, OSError) as exc:
        print(f"启动或同步失败：{exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
