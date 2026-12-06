"""Every test is offline and uses an isolated SQLite database."""
import os
from pathlib import Path
import socket
import sys

import pytest

CODE = Path(__file__).resolve().parents[1] / "code"
sys.path.insert(0, str(CODE))


@pytest.fixture(autouse=True)
def isolate_runtime(monkeypatch, tmp_path):
    import configure
    import heartbot
    import llm

    # Do not accidentally use a developer's real credentials or memories.
    for key in list(os.environ):
        if key.startswith(("SILICONFLOW_", "SILICON_FLOW_", "OPENAI_", "HEARTBOT_", "LANGSMITH_", "LANGCHAIN_")):
            monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr(configure, "CONFIG_PATH", str(tmp_path / "config.json"))
    if hasattr(configure, "ENV_PATH"):
        monkeypatch.setattr(configure, "ENV_PATH", tmp_path / ".env")
    monkeypatch.setattr(heartbot, "DB_PATH", str(tmp_path / "test.db"))

    def forbidden(*args, **kwargs):
        raise AssertionError("Offline tests must not invoke a real model or connect to the network")

    monkeypatch.setattr(heartbot, "chat", forbidden)
    monkeypatch.setattr(llm, "chat", forbidden)
    monkeypatch.setattr(socket, "create_connection", forbidden)
    monkeypatch.setattr(socket.socket, "connect", forbidden)


@pytest.fixture
def conn():
    import heartbot

    database = heartbot.db()
    try:
        yield database
    finally:
        database.close()
