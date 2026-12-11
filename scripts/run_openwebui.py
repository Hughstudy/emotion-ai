#!/usr/bin/env python3
"""Run a pinned, localhost-only Open WebUI with the Wanfeng prompt and skills.

The model connection (Base URL and API key) is entered in Open WebUI's admin
settings and saved only in the local .openwebui database. This script passes no
credentials or endpoints from the shell, never reads .zshrc and never accesses
the old HeartBot database.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess
import sys
from tempfile import NamedTemporaryFile
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen
import zipfile

import yaml

ROOT = Path(__file__).resolve().parents[1]
from export_openwebui import (CHAT_GAME_SCRIPT, DEFAULT_CONNECTION, FILTER_FILE, FILTER_ID, FILTERS,
                              MEMORY_FILTER_FILE, MEMORY_FILTER_ID, TAROT_DIRECTORY,
                              TAROT_FILES, TAROT_LIVE_PAGE, TAROT_PAGE, build_bundle)

VERSION = "0.13.5"
RUNTIME = ROOT / ".openwebui"
GENERATED = ROOT / "openwebui" / "generated"
EXECUTABLE = ROOT / ".venv-openwebui" / "bin" / "open-webui"
# Open WebUI reads dozens of *_API_KEY / *_BASE_URL variables (models, search,
# speech, storage). None of them may reach it from the user's shell profile.
CREDENTIAL_NAME = re.compile(r"(KEYS?|TOKENS?|SECRET|PASSWORD|BASE_URLS?|API_CONFIGS)$")
PROVIDER_PREFIXES = ("OPENAI_", "OLLAMA_", "SILICONFLOW_", "SILICON_FLOW_", "HEARTBOT_",
                     "DEEPSEEK_", "OPENROUTER_")
# A new installation with no base models has no model description yet.
OLD_TAROT_INVITATIONS = (
    f"[抽一张塔罗牌]({TAROT_PAGE})，看看今天哪句话对你有共鸣。",
    f"[去牌桌玩一局]({TAROT_PAGE})，或留在这里和晚风聊聊。",
)
TAROT_BANNER = {
    "id": "wanfeng-tarot", "type": "info", "dismissible": True, "timestamp": 0,
    "content": f"[边抽边聊]({TAROT_LIVE_PAGE})，或直接跟晚风说说今天的事。",
}


def inherited_environment() -> dict:
    return {name: value for name, value in os.environ.items()
            if not CREDENTIAL_NAME.search(name) and not name.startswith(PROVIDER_PREFIXES)}


def server_environment(port: int, runtime: Path) -> dict:
    """Server settings without shell credentials; caller owns secret-file creation."""
    env = inherited_environment()
    env.update({
        "DATA_DIR": str(runtime / "data"),
        # Only public assets live in this mount. The database and signing key
        # stay outside it. 0.13.5 also copies its stock assets here at startup.
        "STATIC_DIR": str(runtime / "static"),
        "HF_HOME": str(runtime / "cache" / "huggingface"),
        "XDG_CACHE_HOME": str(runtime / "cache"),
        "WEBUI_NAME": "晚风",
        "WEBUI_AUTH": "False",
        "ENABLE_SIGNUP": "False",
        # Admin-UI settings, the connection included, persist in the local
        # database and win over these values, which only seed a first start.
        "ENABLE_PERSISTENT_CONFIG": "True",
        "DEFAULT_LOCALE": "zh-CN",
        "DEFAULT_MODELS": "wanfeng",
        "ENABLE_OLLAMA_API": "False",
        "ENABLE_OPENAI_API": "True",
        # A prefilled connection without a key; the user edits it in the UI.
        "OPENAI_API_BASE_URL": DEFAULT_CONNECTION,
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


def replace_public_file(destination: Path, content: bytes):
    # Readers see the previous complete file until the replacement is ready.
    with NamedTemporaryFile(dir=destination.parent, delete=False) as handle:
        handle.write(content)
    Path(handle.name).replace(destination)


def install_tarot_page(bundle: Path, runtime: Path):
    """Install the card game and its chat entry into the instance's public mount."""
    target = runtime / "static" / TAROT_DIRECTORY
    target.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(bundle / "wanfeng-tarot.zip") as archive:
        for name in TAROT_FILES:
            content = archive.read(f"{TAROT_DIRECTORY}/{name}")
            destination = target / name
            if destination.is_file() and destination.read_bytes() == content:
                continue
            replace_public_file(destination, content)

    # The pinned frontend loads /static/loader.js on every app page. Keep any
    # existing initializer, including a final line comment or an omitted semicolon.
    loader = target.parent / "loader.js"
    current = loader.read_bytes() if loader.exists() else b""
    entry = f';void import("/static/{TAROT_DIRECTORY}/{CHAT_GAME_SCRIPT}");'.encode()
    if entry not in current.splitlines():
        replace_public_file(loader, current + b"\n" + entry + b"\n")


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


def sync_filter(api: LocalAPI, bundle: Path, counts: dict, spec: dict, *, overwrite=False):
    """Install one bundled filter; explicit sync also updates and re-enables it."""
    content = (bundle / spec["file"]).read_text(encoding="utf-8")
    form = {"id": spec["id"], "name": spec["name"], "content": content,
            "meta": {"description": spec["description"]}}
    # 0.13.5 answers an unknown function ID with 401, not 404: check the list first.
    listed = api.request("/api/v1/functions/") or []
    existing = (api.request(f"/api/v1/functions/id/{spec['id']}")
                if any(item.get("id") == spec["id"] for item in listed) else None)
    if existing is None:
        api.request("/api/v1/functions/create", form)
        counts["created"] += 1
        active = False  # Open WebUI creates functions disabled.
    elif overwrite and (existing.get("content") != content or existing.get("name") != spec["name"]):
        api.request(f"/api/v1/functions/id/{spec['id']}/update", form)
        counts["updated"] += 1
        active = existing.get("is_active")
    else:
        counts["kept"] += 1
        # A regular start keeps a filter the user switched off in the UI.
        active = existing.get("is_active") or not overwrite
    if not active:
        api.request(f"/api/v1/functions/id/{spec['id']}/toggle", {})


def sync_resources(api: LocalAPI, bundle: Path, *, overwrite=False) -> dict:
    """Create missing resources; explicit sync may update only this bundle's IDs."""
    api.signin()
    counts = {"created": 0, "updated": 0, "kept": 0}
    # WEBUI_BANNERS is only a first-run seed. Add our link through the native
    # API so older installations also show it and existing announcements stay.
    banners = api.request("/api/v1/configs/banners")
    invitation = next((item for item in banners if item["id"] == TAROT_BANNER["id"]), None)
    if invitation is None:
        api.request("/api/v1/configs/banners", {"banners": [*banners, TAROT_BANNER]})
        counts["created"] += 1
    elif overwrite and invitation.get("content") in OLD_TAROT_INVITATIONS:
        invitation["content"] = TAROT_BANNER["content"]
        api.request("/api/v1/configs/banners", {"banners": banners})
        counts["updated"] += 1
    else:
        counts["kept"] += 1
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
    for spec in FILTERS:
        sync_filter(api, bundle, counts, spec, overwrite=overwrite)
    model = json.loads((bundle / "wanfeng-model.json").read_text(encoding="utf-8"))
    existing = api.request(f"/api/v1/models/model?id={quote(model['id'])}", missing_ok=True)
    if existing and existing.get("base_model_id"):
        # The base model belongs to the user's connection, chosen in the UI.
        model["base_model_id"] = existing["base_model_id"]
    if existing is None:
        api.request("/api/v1/models/create", model)
        counts["created"] += 1
    elif overwrite and model_needs_sync(existing, model):
        api.request("/api/v1/models/model/update", {**model, "commit_message": "同步晚风仓库配置"})
        counts["updated"] += 1
    else:
        counts["kept"] += 1
    return counts


def setup_hint(api: LocalAPI, port: int) -> str | None:
    """Explain the one-time UI setup while no connection offers Wanfeng's base model."""
    model = api.request("/api/v1/models/model?id=wanfeng", missing_ok=True) or {}
    listed = api.request("/api/models")
    entries = listed.get("data", []) if isinstance(listed, dict) else listed
    available = {entry.get("id") for entry in entries if isinstance(entry, dict)}
    base = model.get("base_model_id")
    if base in available:
        return None
    return (
        "首次使用还差两步：\n"
        f"  1. 打开 http://127.0.0.1:{port}/admin/settings/connections ，在「OpenAI 接口」的连接里填写接口地址（Base URL）和 API 密钥"
        "（只保存在本机 .openwebui/，不会进入仓库）。\n"
        f"  2. 如果该服务没有晚风当前的基础模型 {base}，到 工作空间 → 模型 → 晚风 → 编辑，在「基础模型（来自）」里选择后保存。"
    )


def print_setup_hint(api: LocalAPI, port: int):
    try:
        hint = setup_hint(api, port)
    except (URLError, OSError, RuntimeError):
        return  # Advisory only: a slow model list must not stop the server.
    if hint:
        print(hint, flush=True)


def serve(port: int):
    if not EXECUTABLE.exists():
        raise RuntimeError("先安装：uv venv --python 3.12 .venv-openwebui，然后 uv pip install --python .venv-openwebui/bin/python -r openwebui/requirements.txt")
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
    env = server_environment(port, RUNTIME)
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
        # Open WebUI recopies its stock loader on startup, before /health.
        install_tarot_page(GENERATED, RUNTIME)
        counts = sync_resources(api, GENERATED)
        print(f"晚风已就绪：http://127.0.0.1:{port}/?model=wanfeng；资源：{counts}", flush=True)
        print(f"边抽边聊：http://127.0.0.1:{port}{TAROT_LIVE_PAGE}", flush=True)
        print_setup_hint(api, port)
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
            api = LocalAPI(args.port)
            install_tarot_page(GENERATED, RUNTIME)
            print(sync_resources(api, GENERATED, overwrite=True))
            print_setup_hint(api, args.port)
        else:
            serve(args.port)
    except (RuntimeError, ValueError, URLError, OSError) as exc:
        print(f"启动或同步失败：{exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
