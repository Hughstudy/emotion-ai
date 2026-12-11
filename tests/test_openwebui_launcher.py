"""Offline checks for the pinned Open WebUI bootstrap API contract."""
from copy import deepcopy
import json
from pathlib import Path
import sys
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit
import zipfile

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import run_openwebui as launcher

FILTER = launcher.FILTER_ID
MEMORY = launcher.MEMORY_FILTER_ID


@pytest.fixture
def bundle(tmp_path):
    with zipfile.ZipFile(tmp_path / "skills.zip", "w") as archive:
        for name in ("hold-space", "small-step"):
            archive.writestr(f"{name}/SKILL.md", f"---\nname: {name}\ndescription: 陪伴技能\n---\n先倾听。\n")
    model = {
        "id": "wanfeng", "name": "晚风", "base_model_id": "default-model",
        "params": {"system": "温和倾听。", "max_tokens": 2048},
        "meta": {"description": "陪伴", "skillIds": ["hold-space", "small-step"], "filterIds": [FILTER, MEMORY]},
        "is_active": True, "access_grants": [],
    }
    (tmp_path / "wanfeng-model.json").write_text(json.dumps(model), encoding="utf-8")
    for name in (launcher.FILTER_FILE, launcher.MEMORY_FILTER_FILE):
        (tmp_path / name).write_text('"""\ntitle: test\n"""\nclass Filter:\n    pass\n', encoding="utf-8")
    with zipfile.ZipFile(tmp_path / "wanfeng-tarot.zip", "w") as archive:
        for name in launcher.TAROT_FILES:
            archive.writestr(f"{launcher.TAROT_DIRECTORY}/{name}", f"test {name}")
    return tmp_path


class FakeAPI:
    """Mimic 0.13.5's flat SkillDetailResponse, default-filled ModelMeta and functions API."""

    def __init__(self):
        self.skills = {}
        self.models = {}
        self.functions = {}
        self.banners = []
        self.available = []
        self.writes = []
        self.signins = 0

    def signin(self):
        self.signins += 1

    def request(self, path, data=None, *, missing_ok=False):
        if data is None:
            if path == "/api/v1/configs/banners":
                value = self.banners
            elif path.startswith("/api/v1/skills/id/"):
                value = self.skills.get(path.rsplit("/", 1)[1])
            elif path.startswith("/api/v1/models/model?"):
                value = self.models.get(parse_qs(urlsplit(path).query)["id"][0])
            elif path == "/api/v1/functions/":
                return [{key: value for key, value in function.items() if key != "content"}
                        for function in self.functions.values()]
            elif path.startswith("/api/v1/functions/id/"):
                value = self.functions.get(path.rsplit("/", 1)[1])
                if value is None:  # 0.13.5 reports an unknown function as 401.
                    raise RuntimeError(f"Open WebUI API {path} 返回 HTTP 401")
            elif path == "/api/models":
                value = {"data": [{"id": model_id} for model_id in self.available]}
            else:
                raise AssertionError(path)
            assert value is not None or missing_ok
            return deepcopy(value)
        self.writes.append((path, deepcopy(data)))
        value = deepcopy(data)
        if path == "/api/v1/configs/banners":
            self.banners = value["banners"]
            return deepcopy(self.banners)
        if path.startswith("/api/v1/functions/"):
            if path == "/api/v1/functions/create":
                assert value["id"] not in self.functions
                self.functions[value["id"]] = {**value, "type": "filter", "is_active": False, "is_global": False}
            elif path.endswith("/toggle"):
                function = self.functions[path.split("/")[-2]]
                function["is_active"] = not function["is_active"]
            elif path.endswith("/update"):
                self.functions[path.split("/")[-2]].update(value)
            else:
                raise AssertionError(path)
            return deepcopy(self.functions[path.split("/")[-2]] if "/id/" in path else self.functions[value["id"]])
        value.update(user_id="local-admin", created_at=1, updated_at=2, write_access=True)
        if path.startswith("/api/v1/skills/"):
            previous = self.skills.get(value["id"])
            if path != "/api/v1/skills/create":
                assert value.pop("expected_version_id") == previous["version_id"]
            value.pop("commit_message", None)
            value["version_id"] = f"version-{len(self.writes)}"
            value["meta"] = {"i18n": None, "tags": [], **value["meta"]}
            self.skills[value["id"]] = value
        elif path in ("/api/v1/models/create", "/api/v1/models/model/update"):
            value.pop("commit_message", None)
            for key in ("profile_image_url", "background_image_url", "description", "i18n",
                        "capabilities", "knowledge", "subagents", "voice", "voice_avatar"):
                value["meta"].setdefault(key, None)
            # GET enriches meta independently of its persisted value.
            value["meta"]["chat_variables_schema"] = {"example": {"type": "string"}}
            self.models[value["id"]] = value
        else:
            raise AssertionError(path)
        return deepcopy(value)


def test_server_environment_passes_no_shell_credentials_and_persists_ui_settings(monkeypatch, tmp_path):
    inherited = {
        "OPENAI_API_KEY": "unrelated-key", "OPENAI_API_KEYS": "unrelated-key;another-key",
        "OPENAI_API_BASE_URL": "https://unrelated.invalid/v1",
        "OPENAI_API_BASE_URLS": "https://unrelated.invalid/v1",
        "OPENAI_API_CONFIGS": '{"0":{"model_ids":["expensive-model"]}}',
        "SILICON_FLOW_API_KEY": "old-provider-key", "HEARTBOT_API_KEY": "engine-key",
        "GEMINI_API_KEY": "gemini-key", "TAVILY_API_KEY": "search-key", "GITHUB_TOKEN": "repo-token",
        "WEBUI_AUTH": "True", "ENABLE_TITLE_GENERATION": "True",
        "PATH": "/usr/bin:/bin", "HOME": "/Users/test",
    }
    for key, value in inherited.items():
        monkeypatch.setenv(key, value)
    env = launcher.server_environment(8123, tmp_path)
    leaked = [value for key, value in inherited.items() if "KEY" in key or "TOKEN" in key or "unrelated" in value]
    assert not [value for value in env.values() if any(secret in value for secret in leaked)]
    assert not {"OPENAI_API_KEY", "OPENAI_API_KEYS", "OPENAI_API_BASE_URLS", "OPENAI_API_CONFIGS"} & env.keys()
    assert env["OPENAI_API_BASE_URL"] == launcher.DEFAULT_CONNECTION
    assert env["PATH"] == "/usr/bin:/bin" and env["HOME"] == "/Users/test"
    assert env["ENABLE_PERSISTENT_CONFIG"] == "True"
    assert env["WEBUI_AUTH"] == "False"
    assert env["CORS_ALLOW_ORIGIN"] == "http://127.0.0.1:8123;http://localhost:8123"
    assert env["RAG_EMBEDDING_MODEL"] == env["WHISPER_MODEL"] == ""
    assert env["OFFLINE_MODE"] == env["ENABLE_SKILL_LAZY_LOADING"] == "True"
    assert env["CHAT_RESPONSE_MAX_TOOL_CALL_ITERATIONS"] == "1"
    for key in ("ENABLE_TITLE_GENERATION", "ENABLE_TAGS_GENERATION", "ENABLE_FOLLOW_UP_GENERATION",
                "ENABLE_AUTOCOMPLETE_GENERATION", "ENABLE_SEARCH_QUERY_GENERATION",
                "ENABLE_RETRIEVAL_QUERY_GENERATION", "ENABLE_MEMORY_BACKGROUND_REVIEW", "ENABLE_MEMORIES"):
        assert env[key] == "False"
    assert launcher.os.environ["OPENAI_API_KEY"] == "unrelated-key"


def test_first_boot_creates_resources_and_regular_restart_preserves_edits(bundle):
    api = FakeAPI()
    existing_banner = {"id": "local-message", "content": "已有公告"}
    api.banners.append(existing_banner)
    assert launcher.sync_resources(api, bundle) == {"created": 6, "updated": 0, "kept": 0}
    assert [path for path, _ in api.writes] == [
        "/api/v1/configs/banners",
        "/api/v1/skills/create", "/api/v1/skills/create",
        "/api/v1/functions/create", f"/api/v1/functions/id/{FILTER}/toggle",
        "/api/v1/functions/create", f"/api/v1/functions/id/{MEMORY}/toggle", "/api/v1/models/create",
    ]
    assert api.banners == [existing_banner, launcher.TAROT_BANNER]
    assert f"]({launcher.TAROT_LIVE_PAGE})" in api.banners[-1]["content"]
    assert api.banners[-1]["dismissible"]
    assert api.functions[FILTER]["is_active"] is True and api.functions[MEMORY]["is_active"] is True
    assert api.models["wanfeng"]["meta"]["filterIds"] == [FILTER, MEMORY]
    api.skills["hold-space"]["content"] = "用户编辑的技能"
    api.models["wanfeng"]["params"]["system"] = "用户编辑的提示词"
    api.models["wanfeng"]["base_model_id"] = "user-chosen-model"
    api.functions[FILTER]["is_active"] = False  # Switched off in the UI.
    snapshot = deepcopy((api.skills, api.models, api.functions))
    api.writes.clear()
    assert launcher.sync_resources(api, bundle) == {"created": 0, "updated": 0, "kept": 6}
    assert not api.writes
    assert (api.skills, api.models, api.functions) == snapshot


def test_explicit_sync_updates_content_but_keeps_the_chosen_base_model(bundle):
    api = FakeAPI()
    launcher.sync_resources(api, bundle)
    api.skills["hold-space"]["content"] = "旧内容"
    previous_version = api.skills["hold-space"]["version_id"]
    api.models["wanfeng"]["params"]["system"] = "旧提示词"
    api.models["wanfeng"]["base_model_id"] = "user-chosen-model"
    api.functions[FILTER]["content"] = "旧过滤器"
    api.functions[FILTER]["is_active"] = False
    api.writes.clear()
    assert launcher.sync_resources(api, bundle, overwrite=True) == {"created": 0, "updated": 3, "kept": 3}
    paths = [path for path, _ in api.writes]
    assert paths == ["/api/v1/skills/id/hold-space/update", f"/api/v1/functions/id/{FILTER}/update",
                     f"/api/v1/functions/id/{FILTER}/toggle", "/api/v1/models/model/update"]
    assert api.writes[0][1]["expected_version_id"] == previous_version
    assert api.models["wanfeng"]["base_model_id"] == "user-chosen-model"
    assert api.models["wanfeng"]["params"]["system"] == "温和倾听。"
    assert api.functions[FILTER]["is_active"] is True
    api.writes.clear()
    assert launcher.sync_resources(api, bundle, overwrite=True) == {"created": 0, "updated": 0, "kept": 6}
    assert not api.writes


@pytest.mark.parametrize("old_invitation", launcher.OLD_TAROT_INVITATIONS)
def test_upgrade_updates_the_old_game_invitation_and_preserves_local_banner_edits(bundle, old_invitation):
    api = FakeAPI()
    other = {"id": "local", "content": "自己的公告。"}
    old = {**launcher.TAROT_BANNER, "content": old_invitation, "dismissible": False}
    api.banners = [other, old]
    launcher.sync_resources(api, bundle)
    assert api.banners == [other, old]
    launcher.sync_resources(api, bundle, overwrite=True)
    assert api.banners == [other, {**old, "content": launcher.TAROT_BANNER["content"]}]
    api.banners[1]["content"] = "本机写的邀请。"
    api.writes.clear()
    launcher.sync_resources(api, bundle, overwrite=True)
    assert not api.writes


def test_comparison_preserves_api_managed_fields_but_detects_nested_changes(bundle):
    api = FakeAPI()
    launcher.sync_resources(api, bundle)
    desired = json.loads((bundle / "wanfeng-model.json").read_text())
    existing = api.models["wanfeng"]
    existing["meta"]["profile_image_url"] = "/static/user-avatar.png"
    existing["meta"]["voice_avatar"] = {"file_id": "user-avatar"}
    existing["params"]["model_controls"] = {"thinking": {"default": "off"}}
    assert not launcher.model_needs_sync(existing, desired)
    existing["params"]["custom_params"] = {"enable_thinking": True}
    assert launcher.model_needs_sync(existing, desired)
    del existing["params"]["custom_params"]
    existing["meta"]["filterIds"] = []
    assert launcher.model_needs_sync(existing, desired)


def test_setup_hint_only_until_a_connection_offers_the_base_model(bundle):
    api = FakeAPI()
    launcher.sync_resources(api, bundle)
    hint = launcher.setup_hint(api, 8123)
    assert "http://127.0.0.1:8123/admin/settings/connections" in hint
    assert "default-model" in hint
    api.available = ["other-model", "default-model"]
    assert launcher.setup_hint(api, 8123) is None


def test_setup_hint_never_breaks_start(monkeypatch, capsys):
    def slow(*args):
        raise TimeoutError("model list timed out")

    monkeypatch.setattr(launcher, "setup_hint", slow)
    launcher.print_setup_hint(object(), 8123)
    assert capsys.readouterr().out == ""


def test_sync_refreshes_only_bundled_public_files(bundle, tmp_path):
    runtime = tmp_path / "runtime"
    target = runtime / "static" / launcher.TAROT_DIRECTORY
    target.mkdir(parents=True)
    (target / "index.html").write_text("old page")
    loader = target.parent / "loader.js"
    loader.write_bytes(b"initBrand() // keep this")
    with zipfile.ZipFile(bundle / "wanfeng-tarot.zip", "a") as archive:
        archive.writestr("extra.txt", "private")
    launcher.install_tarot_page(bundle, runtime)
    assert {path.name for path in target.iterdir()} == set(launcher.TAROT_FILES)
    assert (target / "index.html").read_text() == "test index.html"
    assert set((runtime / "static").iterdir()) == {target, loader}
    entry = f';void import("/static/{launcher.TAROT_DIRECTORY}/{launcher.CHAT_GAME_SCRIPT}");'
    assert loader.read_text() == "initBrand() // keep this\n" + entry + "\n"
    first_install = loader.stat()
    launcher.install_tarot_page(bundle, runtime)
    assert loader.stat().st_ino == first_install.st_ino


def test_server_and_api_only_use_loopback(monkeypatch, tmp_path, bundle):
    executable = tmp_path / "open-webui"
    executable.touch()
    runtime = tmp_path / "runtime"
    calls = []
    monkeypatch.setenv("OPENAI_API_KEY", "shell-secret")

    class Socket:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def connect_ex(self, address):
            assert address == ("127.0.0.1", 8123)
            return 1

    class Process:
        returncode = None

        def poll(self):
            return self.returncode

        def wait(self, **kwargs):
            self.returncode = 0
            return 0

    monkeypatch.setattr(launcher, "EXECUTABLE", executable)
    monkeypatch.setattr(launcher, "RUNTIME", runtime)
    monkeypatch.setattr(launcher, "GENERATED", bundle)
    monkeypatch.setattr(launcher.socket, "socket", Socket)
    def start_webui(command, **kwargs):
        calls.append((command, kwargs))
        # The real server replaces its runtime loader before answering /health.
        static = Path(kwargs["env"]["STATIC_DIR"])
        static.mkdir(parents=True, exist_ok=True)
        (static / "loader.js").write_text("// stock")
        return Process()

    monkeypatch.setattr(launcher.subprocess, "Popen", start_webui)
    monkeypatch.setattr(launcher.LocalAPI, "request", lambda self, path: {"status": True})
    monkeypatch.setattr(launcher, "sync_resources", lambda *args, **kwargs: {"created": 4})
    monkeypatch.setattr(launcher, "setup_hint", lambda *args: None)
    launcher.serve(8123)
    command, kwargs = calls[0]
    assert command == [str(executable), "serve", "--host", "127.0.0.1", "--port", "8123"]
    assert kwargs["cwd"] == runtime
    # Every state path follows the runtime folder, the database included.
    assert kwargs["env"]["DATA_DIR"] == str(runtime / "data")
    assert kwargs["env"]["STATIC_DIR"] == str(runtime / "static")
    assert Path(kwargs["env"]["STATIC_DIR"], launcher.TAROT_DIRECTORY, "index.html").is_file()
    loader = Path(kwargs["env"]["STATIC_DIR"], "loader.js").read_text()
    assert loader.startswith("// stock\n") and launcher.CHAT_GAME_SCRIPT in loader
    assert kwargs["env"]["XDG_CACHE_HOME"] == str(runtime / "cache")
    assert "shell-secret" not in json.dumps(kwargs["env"])
    assert launcher.LocalAPI(8123).base == "http://127.0.0.1:8123"
    assert (runtime / "secret.key").stat().st_mode & 0o777 == 0o600


def test_missing_resource_does_not_hide_permissions_or_error_body(monkeypatch):
    api = launcher.LocalAPI(8123)

    def error(code):
        def raise_error(*args, **kwargs):
            raise HTTPError(api.base, code, "private-server-body", {}, None)
        return raise_error

    monkeypatch.setattr(launcher, "urlopen", error(404))
    assert api.request("/api/v1/models/model?id=wanfeng", missing_ok=True) is None
    monkeypatch.setattr(launcher, "urlopen", error(401))
    with pytest.raises(RuntimeError, match="HTTP 401") as exc:
        api.request("/api/v1/models/model?id=wanfeng", missing_ok=True)
    assert "private-server-body" not in str(exc.value)


def test_signin_refuses_other_instances_with_auth_enabled(monkeypatch):
    api = launcher.LocalAPI(8123)
    monkeypatch.setattr(api, "request", lambda path, data=None: {"features": {"auth": True}})
    with pytest.raises(RuntimeError, match="专用的本机单用户实例"):
        api.signin()
    assert api.token is None
