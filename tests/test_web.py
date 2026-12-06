import sqlite3

import pytest

import app
import heartbot


@pytest.fixture
def client():
    app.app.config.update(TESTING=True)
    with app.app.test_client() as client:
        yield client


def test_web_uses_unified_safety_flow(client):
    response = client.post("/api/chat", json={"text": "我不想活了"})
    assert response.status_code == 200
    data = response.get_json()
    assert data["reply"]
    assert data.get("safety") == "crisis" or data.get("crisis") is True


def test_web_error_does_not_expose_provider_body(client, monkeypatch):
    secret = "sk-live-sensitive-token"

    def broken(*args, **kwargs):
        raise RuntimeError(f"Authorization: Bearer {secret}")

    monkeypatch.setattr(heartbot, "respond", broken)
    response = client.post("/api/chat", json={"text": "今天有点难过"})
    assert response.status_code >= 500
    assert secret not in response.get_data(as_text=True)


def test_history_does_not_show_internal_skill_tags(client, conn):
    conn.execute("INSERT INTO messages(ts,role,content) VALUES(?,?,?)", (heartbot.now(), "assistant", "[skill:hold-space]\n今晚慢慢说。"))
    conn.commit()
    response = client.get("/api/history")
    assert response.status_code == 200
    assert response.get_json()[-1]["content"] == "今晚慢慢说。"


@pytest.mark.parametrize("payload", [["not", "object"], {"text": 23}])
def test_malformed_chat_json_is_a_client_error(client, payload):
    assert client.post("/api/chat", json=payload).status_code == 400


def test_web_closes_database_on_response(client, monkeypatch, tmp_path):
    connections = []

    class TrackedConnection(sqlite3.Connection):
        was_closed = False

        def close(self):
            self.was_closed = True
            return super().close()

    def create_db():
        connection = sqlite3.connect(tmp_path / "tracked.db", factory=TrackedConnection)
        connection.executescript(heartbot.SCHEMA)
        connections.append(connection)
        return connection

    monkeypatch.setattr(heartbot, "db", create_db)
    assert client.post("/api/chat", json={"text": "我不想活了"}).status_code == 200
    assert connections
    assert all(connection.was_closed for connection in connections)
