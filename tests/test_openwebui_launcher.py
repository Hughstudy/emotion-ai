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


@pytest.fixture
def config():
    return {
        "provider": "siliconflow", "api_key": "siliconflow-test-key",
        "base_url": "https://api.siliconflow.cn/v1",
        "model": "deepseek-ai/DeepSeek-V4.1-Flash", "timeout": 60,
    }


@pytest.fixture
def bundle(tmp_path):
    with zipfile.ZipFile(tmp_path / "skills.zip", "w") as archive:
        for name in ("hold-space", "small-step"):
            archive.writestr(f"{name}/SKILL.md", f"---\nname: {name}\ndescription: 陪伴技能\n---\n先倾听。\n")
    model = {
        "id": "wanfeng", "name": "晚风", "base_model_id": "original-model",
        "params": {"system": "温和倾听。", "custom_params": {"enable_thinking": False}},
        "meta": {"description": "陪伴", "skillIds": ["hold-space", "small-step"]},
        "is_active": True, "access_grants": [],
    }
    (tmp_path / "wanfeng-model.json").write_text(json.dumps(model), encoding="utf-8")
    return tmp_path


class FakeAPI:
    """Mimic 0.13.5's flat SkillDetailResponse and default-filled ModelMeta."""

    def __init__(self):
        self.skills = {}
        self.models = {}
        self.writes = []
        self.signins = 0

    def signin(self):
        self.signins += 1

    def request(self, path, data=None, *, missing_ok=False):
        if data is None:
            if path.startswith("/api/v1/skills/id/"):
                value = self.skills.get(path.rsplit("/", 1)[1])
            elif path.startswith("/api/v1/models/model?"):
                value = self.models.get(parse_qs(urlsplit(path).query)["id"][0])
            else:
                raise AssertionError(path)
            assert value is not None or missing_ok
            return deepcopy(value)
        self.writes.append((path, deepcopy(data)))
        value = deepcopy(data)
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


def test_server_environment_overrides_foreign_provider_and_disables_extra_generation(monkeypatch, config, tmp_path):
    foreign = {
        "OPENAI_API_KEY": "unrelated-key", "OPENAI_API_KEYS": "unrelated-key;another-key",
        "OPENAI_API_BASE_URL": "https://unrelated.invalid/v1",
        "OPENAI_API_BASE_URLS": "https://unrelated.invalid/v1",
        "OPENAI_API_CONFIGS": '{"0":{"model_ids":["expensive-model"]}}',
        "WEBUI_AUTH": "True", "ENABLE_TITLE_GENERATION": "True",
    }
    for key, value in foreign.items():
        monkeypatch.setenv(key, value)
    env = launcher.server_environment(config, 8123, tmp_path)
    assert env["OPENAI_API_KEY"] == env["OPENAI_API_KEYS"] == config["api_key"]
    assert env["OPENAI_API_BASE_URL"] == env["OPENAI_API_BASE_URLS"] == config["base_url"]
    connection = json.loads(env["OPENAI_API_CONFIGS"])["0"]
    assert connection["model_ids"] == [config["model"]]
    assert config["api_key"] not in env["OPENAI_API_CONFIGS"]
    assert env["WEBUI_AUTH"] == env["ENABLE_PERSISTENT_CONFIG"] == "False"
    assert env["CORS_ALLOW_ORIGIN"] == "http://127.0.0.1:8123;http://localhost:8123"
    assert env["RAG_EMBEDDING_MODEL"] == env["WHISPER_MODEL"] == ""
    assert env["OFFLINE_MODE"] == env["ENABLE_SKILL_LAZY_LOADING"] == "True"
    assert env["CHAT_RESPONSE_MAX_TOOL_CALL_ITERATIONS"] == "1"
    for key in ("ENABLE_TITLE_GENERATION", "ENABLE_TAGS_GENERATION", "ENABLE_FOLLOW_UP_GENERATION",
                "ENABLE_AUTOCOMPLETE_GENERATION", "ENABLE_SEARCH_QUERY_GENERATION",
                "ENABLE_RETRIEVAL_QUERY_GENERATION", "ENABLE_MEMORY_BACKGROUND_REVIEW", "ENABLE_MEMORIES"):
        assert env[key] == "False"
    assert launcher.os.environ["OPENAI_API_KEY"] == "unrelated-key"
    with pytest.raises(ValueError, match="siliconflow"):
        launcher.server_environment({**config, "provider": "openai"}, 8123, tmp_path)


def test_first_boot_creates_resources_and_regular_restart_preserves_edits(bundle):
    api = FakeAPI()
    assert launcher.sync_resources(api, bundle, model_id="selected-model") == {"created": 3, "updated": 0, "kept": 0}
    assert api.models["wanfeng"]["base_model_id"] == "selected-model"
    assert [path for path, _ in api.writes] == [
        "/api/v1/skills/create", "/api/v1/skills/create", "/api/v1/models/create",
    ]
    api.skills["hold-space"]["content"] = "用户编辑的技能"
    api.models["wanfeng"]["params"]["system"] = "用户编辑的提示词"
    snapshot = deepcopy((api.skills, api.models))
    api.writes.clear()
    assert launcher.sync_resources(api, bundle, model_id="changed-config-model") == {"created": 0, "updated": 0, "kept": 3}
    assert not api.writes
    assert (api.skills, api.models) == snapshot


def test_explicit_sync_updates_changed_values_once_and_uses_skill_version(bundle):
    api = FakeAPI()
    launcher.sync_resources(api, bundle)
    api.skills["hold-space"]["content"] = "旧内容"
    previous_version = api.skills["hold-space"]["version_id"]
    api.models["wanfeng"]["params"]["system"] = "旧提示词"
    api.writes.clear()
    assert launcher.sync_resources(api, bundle, overwrite=True) == {"created": 0, "updated": 2, "kept": 1}
    assert api.writes[0][0] == "/api/v1/skills/id/hold-space/update"
    assert api.writes[0][1]["expected_version_id"] == previous_version
    assert api.writes[1][0] == "/api/v1/models/model/update"
    api.writes.clear()
    assert launcher.sync_resources(api, bundle, overwrite=True) == {"created": 0, "updated": 0, "kept": 3}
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
    existing["params"]["custom_params"]["enable_thinking"] = True
    assert launcher.model_needs_sync(existing, desired)
    existing["params"]["custom_params"]["enable_thinking"] = False
    existing["meta"]["skillIds"].append("unexpected-skill")
    assert launcher.model_needs_sync(existing, desired)


def test_server_and_api_only_use_loopback(monkeypatch, config, tmp_path):
    executable = tmp_path / "open-webui"
    executable.touch()
    runtime = tmp_path / "runtime"
    calls = []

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
    monkeypatch.setattr(launcher.configure, "load_config", lambda: config)
    monkeypatch.setattr(launcher.socket, "socket", Socket)
    monkeypatch.setattr(launcher.subprocess, "Popen", lambda command, **kwargs: calls.append((command, kwargs)) or Process())
    monkeypatch.setattr(launcher.LocalAPI, "request", lambda self, path: {"status": True})
    monkeypatch.setattr(launcher, "sync_resources", lambda *args, **kwargs: {"created": 3})
    launcher.serve(8123)
    command, kwargs = calls[0]
    assert command == [str(executable), "serve", "--host", "127.0.0.1", "--port", "8123"]
    assert kwargs["cwd"] == runtime
    assert launcher.LocalAPI(8123).base == "http://127.0.0.1:8123"
    assert config["api_key"] not in command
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
