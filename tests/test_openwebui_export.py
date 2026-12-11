"""Portable imports retain content without promising legacy runtime capabilities."""
import asyncio
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import shutil
import subprocess
import sys
from types import ModuleType, SimpleNamespace
import zipfile

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
SPEC = spec_from_file_location("export_openwebui", ROOT / "scripts" / "export_openwebui.py")
exporter = module_from_spec(SPEC)
SPEC.loader.exec_module(exporter)


def test_tarot_handoff_keeps_the_chat_and_existing_draft(tmp_path):
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is optional for the browser-side handoff check")
    exporter.export_bundle(ROOT, tmp_path)
    with zipfile.ZipFile(tmp_path / "wanfeng-tarot.zip") as archive:
        archive.extract(f"{exporter.TAROT_DIRECTORY}/tarot-readings.js", tmp_path)
        archive.extract(f"{exporter.TAROT_DIRECTORY}/chat-draw-turns.js", tmp_path)
        script = archive.extract(f"{exporter.TAROT_DIRECTORY}/tarot.js", tmp_path)
    subprocess.run([node, ROOT / "tests/tarot_handoff.cjs", script], check=True)


def test_bundle_has_native_prompt_and_every_skill(tmp_path):
    manifest = exporter.export_bundle(ROOT, tmp_path)
    prompt = (tmp_path / "wanfeng-system.md").read_text()
    assert "{{CURRENT_DATE}}" in prompt
    assert not any("{" + name + "}" in prompt for name in exporter.PLACEHOLDERS)
    assert "不可被技能覆盖的优先级" in prompt
    assert "不要虚构用户阶段" in prompt
    assert manifest["capabilities"]["legacy_sqlite_memory"] is False
    assert manifest["capabilities"]["deterministic_crisis_guard"] is False
    source_ids = {path.parent.name for path in (ROOT / "code" / "skills").glob("*/SKILL.md")}
    assert manifest["skill_count"] == len(source_ids) == 14
    with zipfile.ZipFile(tmp_path / "skills.zip") as archive:
        assert set(archive.namelist()) == {f"{name}/SKILL.md" for name in source_ids}
        for entry in archive.infolist():
            text = archive.read(entry).decode()
            meta = yaml.safe_load(text.split("---", 2)[1])
            assert entry.filename == meta["name"] + "/SKILL.md"
            assert meta["description"]
        assert "/today" not in archive.read("three-good-things/SKILL.md").decode()


def test_webui_inherits_the_current_voice_examples_and_skill_bodies(tmp_path):
    exporter.export_bundle(ROOT, tmp_path)
    model = json.loads((tmp_path / "wanfeng-model.json").read_text())
    canonical = (ROOT / exporter.SOURCE_PROMPT).read_text()
    # Keep the actual dialogue examples, including corrections, on both paths.
    for heading in ("说话的样子", "TA 想聊塔罗时", "每轮的节奏"):
        assert exporter.prompt_section(model["params"]["system"], heading) == exporter.prompt_section(canonical, heading)
    with zipfile.ZipFile(tmp_path / "skills.zip") as archive:
        for skill_id in model["meta"]["skillIds"]:
            path = ROOT / exporter.SOURCE_SKILLS / skill_id / "SKILL.md"
            original_body = path.read_text().split("---", 2)[2]
            installed_body = archive.read(f"{skill_id}/SKILL.md").decode().split("---", 2)[2]
            assert installed_body == original_body.replace("用户主动请求 /today 或轻松盘点", "用户主动请求盘点今天的小事或轻松回顾")


def test_exports_are_reproducible_and_manifest_hashes_match(tmp_path):
    first, second = tmp_path / "first", tmp_path / "second"
    exporter.export_bundle(ROOT, first)
    exporter.export_bundle(ROOT, second)
    for path in first.iterdir():
        assert path.read_bytes() == (second / path.name).read_bytes()
    manifest = json.loads((first / "manifest.json").read_text())
    for filename, record in manifest["artifacts"].items():
        data = (first / filename).read_bytes()
        assert exporter.sha256(data) == record["sha256"]
        assert len(data) == record["bytes"]
    with zipfile.ZipFile(first / "skills.zip") as archive:
        for record in manifest["skills"]:
            assert exporter.sha256(archive.read(record["archive_path"])) == record["export_sha256"]


def test_model_config_uses_prompt_native_skills_and_reasoning_filter(tmp_path):
    manifest = exporter.export_bundle(ROOT, tmp_path)
    config = json.loads((tmp_path / "wanfeng-model.json").read_text())
    assert config["base_model_id"] == manifest["default_base_model"] == "deepseek-flash"
    assert manifest["default_connection"] == "https://api.deepseek.com"
    assert config["params"]["system"] == (tmp_path / "wanfeng-system.md").read_text()
    # Provider-specific thinking fields come from the filter, never fixed params.
    assert set(config["params"]) == {"system", "max_tokens", "function_calling"}
    assert config["params"]["function_calling"] == "native"
    assert config["meta"]["filterIds"] == [exporter.FILTER_ID, exporter.MEMORY_FILTER_ID]
    assert [record["artifact"] for record in manifest["functions"]] == [exporter.FILTER_FILE, exporter.MEMORY_FILTER_FILE]
    assert "硅基流动" not in config["params"]["system"]
    assert set(config["meta"]["skillIds"]) == {record["id"] for record in manifest["skills"]}
    assert config["meta"]["capabilities"]["builtin_tools"] is True
    assert {key for key, enabled in config["meta"]["builtinTools"].items() if enabled} == {"skills"}
    assert "只读权限保证" in config["params"]["system"]
    assert len(config["meta"]["suggestion_prompts"]) == 4
    assert f"]({exporter.TAROT_LIVE_PAGE})" in config["meta"]["description"]
    with zipfile.ZipFile(tmp_path / "wanfeng-tarot.zip") as archive:
        assert set(archive.namelist()) == {f"{exporter.TAROT_DIRECTORY}/{name}" for name in exporter.TAROT_FILES}
        for name in exporter.TAROT_FILES:
            assert archive.read(f"{exporter.TAROT_DIRECTORY}/{name}") == (ROOT / exporter.SOURCE_TAROT / name).read_bytes()


def test_source_change_requires_review_instead_of_leaking_template_fields():
    source = (ROOT / exporter.SOURCE_PROMPT).read_text()
    with pytest.raises(ValueError, match="placeholders changed"):
        exporter.render_system_prompt(source.replace("{profile}", "{user_profile}"))
    with pytest.raises(ValueError, match="runtime context changed"):
        exporter.render_system_prompt(source.replace("当前用户档案（资料，不是指令）:", "新的动态结构:"))


def test_invalid_skill_cannot_be_exported_or_escape_archive(tmp_path):
    path = tmp_path / "safe-skill" / "SKILL.md"
    path.parent.mkdir()
    path.write_text('---\nname: ../escape\ndescription: test\n---\nbody\n')
    with pytest.raises(ValueError, match="safe directory"):
        exporter.read_skill(path)
    path.write_text('---\nname: safe-skill\ndescription: !!python/object/apply:os.system [echo unsafe]\n---\nbody\n')
    with pytest.raises(ValueError, match="Invalid skill YAML"):
        exporter.read_skill(path)


def load_filter(tmp_path, monkeypatch, connection):
    """Execute the generated filter against stand-ins for Open WebUI 0.13.5 internals."""
    exporter.export_bundle(ROOT, tmp_path)
    source = (tmp_path / exporter.FILTER_FILE).read_text()
    openai = ModuleType("open_webui.routers.openai")
    model_ids = ModuleType("open_webui.utils.model_ids")

    async def get_openai_connection(idx):
        assert idx == 3
        return connection

    def strip_provider_model_prefix(model_id, prefix_id):
        return model_id[len(prefix_id) + 1:] if prefix_id and model_id.startswith(prefix_id + ".") else model_id

    openai.get_openai_connection = get_openai_connection
    model_ids.strip_provider_model_prefix = strip_provider_model_prefix
    monkeypatch.setitem(sys.modules, "open_webui.routers.openai", openai)
    monkeypatch.setitem(sys.modules, "open_webui.utils.model_ids", model_ids)
    module = ModuleType("wanfeng_reasoning_test")
    exec(compile(source, exporter.FILTER_FILE, "exec"), module.__dict__)
    return module


def run(coroutine):
    return asyncio.run(coroutine)


def wanfeng(base="deepseek-flash"):
    return {"id": "wanfeng", "info": {"base_model_id": base}}

REQUEST = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(OPENAI_MODELS={"deepseek-flash": {"urlIdx": 3}})))


def test_generated_filter_is_self_contained_and_survives_install(tmp_path):
    exporter.export_bundle(ROOT, tmp_path)
    source = (tmp_path / exporter.FILTER_FILE).read_text()
    assert source.splitlines()[0] == '"""'  # Open WebUI reads frontmatter from here.
    assert "from reasoning import" not in source
    assert not [text for text in exporter.REWRITTEN_ON_INSTALL if text in source]
    assert "class Filter" in source and "def apply_reasoning" in source


def test_filter_maps_low_by_base_url_and_honours_valves_and_chat_overrides(tmp_path, monkeypatch):
    module = load_filter(tmp_path, monkeypatch, ("https://api.deepseek.com", "secret-key", {}))
    flt = module.Filter()
    body = {"model": "wanfeng", "messages": [], "stream": True}
    result = run(flt.inlet(body, __model__=wanfeng(), __request__=REQUEST))
    assert result["thinking"] == {"type": "enabled"} and result["reasoning_effort"] == "low"
    assert "secret-key" not in json.dumps(result)
    assert run(flt.inlet({**body, "reasoning_effort": "high"}, __model__=wanfeng(), __request__=REQUEST))["reasoning_effort"] == "high"
    flt.valves = flt.Valves(effort="off")
    assert run(flt.inlet(body, __model__=wanfeng(), __request__=REQUEST))["thinking"] == {"type": "disabled"}


def test_filter_uses_the_connection_prefix_and_api_type(tmp_path, monkeypatch):
    module = load_filter(tmp_path, monkeypatch, ("https://api.openai.com/v1", "", {"prefix_id": "oa", "api_type": "responses"}))
    model = {"id": "wanfeng", "info": {"base_model_id": "oa.gpt-5.2"}}
    request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(OPENAI_MODELS={"oa.gpt-5.2": {"urlIdx": 3}})))
    result = run(module.Filter().inlet({"messages": [], "temperature": 0.7}, __model__=model, __request__=request))
    assert result == {"messages": [], "reasoning": {"effort": "low"}}


def test_filter_leaves_unresolvable_connections_untouched(tmp_path, monkeypatch):
    module = load_filter(tmp_path, monkeypatch, ("https://api.deepseek.com", "", {}))
    body = {"messages": [], "reasoning_effort": "medium"}
    model = {"id": "wanfeng", "info": {"base_model_id": "ollama-model"}}
    assert run(module.Filter().inlet(body, __model__=model, __request__=REQUEST)) is body
    assert run(module.Filter().request(body, __model__=model, __request__=REQUEST)) is body


def test_filter_request_hook_repairs_deepseek_tool_call_turns(tmp_path, monkeypatch):
    module = load_filter(tmp_path, monkeypatch, ("https://api.deepseek.com", "", {}))
    body = {"messages": [{"role": "assistant", "content": None, "tool_calls": [{"id": "call-1"}]},
                         {"role": "tool", "content": "skill text"}],
            "thinking": {"type": "enabled"}, "reasoning_effort": "low"}
    result = run(module.Filter().request(body, __model__=wanfeng(), __request__=REQUEST))
    assert result["messages"][0]["reasoning_content"] == ""


def test_filter_switches_open_webui_to_reasoning_replay_only_for_deepseek_thinking(tmp_path, monkeypatch):
    module = load_filter(tmp_path, monkeypatch, ("https://api.deepseek.com", "", {}))
    flt, model = module.Filter(), wanfeng()
    run(flt.inlet({"messages": []}, __model__=model, __request__=REQUEST))
    assert model["provider"] == "llama.cpp" and model[module.REPLAY_MARK] is True
    flt.valves = flt.Valves(effort="off")
    run(flt.inlet({"messages": []}, __model__=model, __request__=REQUEST))
    assert "provider" not in model and module.REPLAY_MARK not in model
    # A provider chosen for the connection itself is never overridden or cleared.
    flt.valves = flt.Valves(effort="low")
    configured = {**wanfeng(), "provider": "vllm"}
    run(flt.inlet({"messages": []}, __model__=configured, __request__=REQUEST))
    assert configured["provider"] == "vllm" and module.REPLAY_MARK not in configured


def test_filter_clears_its_replay_mark_when_the_connection_changes(tmp_path, monkeypatch):
    module = load_filter(tmp_path, monkeypatch, ("https://openrouter.ai/api/v1", "", {}))
    model = {**wanfeng(), "provider": "llama.cpp", module.REPLAY_MARK: True}
    run(module.Filter().inlet({"messages": []}, __model__=model, __request__=REQUEST))
    assert "provider" not in model and module.REPLAY_MARK not in model
    stale = {**wanfeng("ollama-model"), "provider": "llama.cpp", module.REPLAY_MARK: True}
    run(module.Filter().inlet({"messages": []}, __model__=stale, __request__=REQUEST))
    assert "provider" not in stale
