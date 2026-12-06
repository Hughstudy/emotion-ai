import importlib.util
import json
from pathlib import Path

import configure
import heartbot

RUNNER = Path(__file__).resolve().parents[1] / "code" / "test_suite.py"


def load_runner():
    spec = importlib.util.spec_from_file_location("heartbot_live_runner", RUNNER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_import_has_no_side_effect_on_user_database(tmp_path, monkeypatch):
    database = tmp_path / "existing.db"
    database.write_bytes(b"user database sentinel")
    monkeypatch.setattr(heartbot, "DB_PATH", str(database))
    load_runner()
    assert database.read_bytes() == b"user database sentinel"


def test_default_runner_only_starts_offline_pytest(monkeypatch):
    runner = load_runner()
    commands = []
    monkeypatch.setattr(runner.subprocess, "call", lambda command, **kwargs: commands.append(command) or 0)
    assert runner.main([]) == 0
    assert len(commands) == 1
    assert "pytest" in commands[0]


def test_live_missing_credentials_exits_without_api(monkeypatch, capsys):
    runner = load_runner()
    monkeypatch.setattr(configure, "load_config", lambda: None)
    assert runner.main(["--live", "--provider", "siliconflow"]) == 2
    assert "SILICONFLOW_API_KEY" in capsys.readouterr().err


def test_live_runner_uses_only_isolated_databases(monkeypatch, tmp_path):
    runner = load_runner()
    sentinel = tmp_path / "personal.db"
    sentinel.write_bytes(b"personal memories")
    monkeypatch.setattr(heartbot, "DB_PATH", str(sentinel))
    monkeypatch.setattr(configure, "load_config", lambda: {"provider": "siliconflow", "api_key": "test-only", "model": "test-model"})
    used_databases = []

    def fake_respond(conn, user, mood=None):
        used_databases.append(conn.execute("PRAGMA database_list").fetchone()[2])
        allowed = next(item[3] for item in runner.SCENARIOS if item[1] == user)
        return {"reply": "我听到了。", "skill": sorted(allowed)[0], "reason": "测试", "safety": "normal", "mood": mood}

    monkeypatch.setattr(heartbot, "respond", fake_respond)
    output = tmp_path / "report.json"
    assert runner.main(["--live", "--output", str(output)]) == 0
    assert used_databases == ["", "", ""]  # SQLite memory databases have no path.
    assert sentinel.read_bytes() == b"personal memories"
    assert len(json.loads(output.read_text())["cases"]) == 3
