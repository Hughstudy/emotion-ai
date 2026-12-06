"""Portable imports retain content without promising legacy runtime capabilities."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import zipfile

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
SPEC = spec_from_file_location("export_openwebui", ROOT / "scripts" / "export_openwebui.py")
exporter = module_from_spec(SPEC)
SPEC.loader.exec_module(exporter)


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


def test_model_config_uses_prompt_native_skills_and_thinking_switch(tmp_path):
    manifest = exporter.export_bundle(ROOT, tmp_path)
    config = json.loads((tmp_path / "wanfeng-model.json").read_text())
    assert config["base_model_id"] == "deepseek-ai/DeepSeek-V4.1-Flash"
    assert config["params"]["system"] == (tmp_path / "wanfeng-system.md").read_text()
    assert config["params"]["custom_params"] == {"enable_thinking": False}
    assert config["params"]["function_calling"] == "native"
    assert set(config["meta"]["skillIds"]) == {record["id"] for record in manifest["skills"]}
    assert config["meta"]["capabilities"]["builtin_tools"] is True
    assert {key for key, enabled in config["meta"]["builtinTools"].items() if enabled} == {"skills"}
    assert "只读权限保证" in config["params"]["system"]
    assert len(config["meta"]["suggestion_prompts"]) == 4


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
