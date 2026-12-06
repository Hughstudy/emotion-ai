import json

import pytest

import heartbot


def add_dialogue(conn):
    conn.executemany("INSERT INTO messages(ts,role,content) VALUES(?,?,?)", [
        (heartbot.now(), "user", "我今晚散步了，觉得很有用，下次还可以这样。"),
        (heartbot.now(), "assistant", "[skill:small-step]\n这一步是你自己选择的。"),
    ])
    conn.commit()


def memory_counts(conn):
    return tuple(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in ("profile", "episodes", "sessions"))


@pytest.mark.parametrize("output", [
    "not json", "[]", '{"events":"not a list"}',
    '{"events":[{"content":"散步了","tags":{}}]}',
    '{"profile_updates":{"stage":"invented"},"stage":"not-a-stage"}',
])
def test_malformed_consolidation_cannot_partially_write(conn, monkeypatch, output):
    add_dialogue(conn)
    before = memory_counts(conn)
    monkeypatch.setattr(heartbot, "chat", lambda *a, **k: output)
    assert heartbot.consolidate(conn) is False
    assert memory_counts(conn) == before


def test_consolidation_keeps_positive_feedback_and_is_idempotent(conn, monkeypatch):
    add_dialogue(conn)
    result = {
        "events": [{"content": "今晚散步", "tags": "生活"}],
        "profile_updates": {"偏好": "建议前先询问意愿"},
        "stage": "rebuilding",
        "mood_note": "散步后稍有放松",
        "skill_feedback": {"有用的技能": ["small-step"], "没用的技能": [], "用户纠正": ""},
    }
    calls = []

    def model(*args, **kwargs):
        calls.append(args)
        return json.dumps(result, ensure_ascii=False)

    monkeypatch.setattr(heartbot, "chat", model)
    assert heartbot.consolidate(conn) is True
    first = memory_counts(conn)
    assert heartbot.get_profile(conn)["偏好"] == "建议前先询问意愿"
    feedback = conn.execute("SELECT content FROM episodes WHERE kind='skill_feedback'").fetchall()
    assert len(feedback) == 1 and "small-step" in feedback[0][0]
    assert heartbot.consolidate(conn) is True
    assert memory_counts(conn) == first
    assert len(calls) == 1


def test_empty_consolidation_needs_no_model(conn):
    assert heartbot.consolidate(conn) is True


def test_invalid_stored_stage_does_not_break_chat(conn):
    conn.execute("INSERT INTO profile(key,value,updated_at) VALUES(?,?,?)", ("stage", "invalid-old-value", heartbot.now()))
    assert "晚风" in heartbot.build_system(conn, "medium")


def test_concurrent_consolidation_does_not_duplicate_memory(conn, monkeypatch):
    add_dialogue(conn)
    last_id = conn.execute("SELECT MAX(id) FROM messages").fetchone()[0]

    def another_request_finished(*args, **kwargs):
        # Simulate another request completing while this request waits for LLM.
        conn.execute("INSERT INTO episodes(ts,kind,content,tags) VALUES(?,?,?,?)", (heartbot.now(), "event", "今晚散步", "生活"))
        conn.execute("INSERT INTO sessions(started,summary) VALUES(?,?)", (heartbot.now(), json.dumps({"last_message_id": last_id})))
        conn.commit()
        return '{"events":[{"content":"今晚散步","tags":"生活"}]}'

    monkeypatch.setattr(heartbot, "chat", another_request_finished)
    assert heartbot.consolidate(conn) is True
    assert conn.execute("SELECT COUNT(*) FROM episodes").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == 1


def test_reset_while_consolidating_does_not_restore_deleted_memory(conn, monkeypatch):
    add_dialogue(conn)

    def memory_was_reset(*args, **kwargs):
        conn.execute("DELETE FROM messages")
        conn.commit()
        return '{"events":[{"content":"今晚散步","tags":"生活"}]}'

    monkeypatch.setattr(heartbot, "chat", memory_was_reset)
    assert heartbot.consolidate(conn) is False
    assert memory_counts(conn) == (0, 0, 0)
