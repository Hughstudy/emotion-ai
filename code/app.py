#!/usr/bin/env python3
"""Local Flask UI; all conversation turns use the same LangGraph engine."""
from contextlib import closing
from pathlib import Path
from flask import Flask, request, jsonify
import heartbot

app = Flask(__name__)
app.json.ensure_ascii = False
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024


@app.get("/")
def index():
    return Path(__file__).with_name("index.html").read_text(encoding="utf-8")


@app.post("/api/chat")
def api_chat():
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not isinstance(data.get("text"), str):
        return jsonify({"error": "text 必须是字符串"}), 400
    user = data["text"].strip()
    if not user or len(user) > 12000:
        return jsonify({"error": "请输入 1—12000 字的消息"}), 400
    try:
        with closing(heartbot.db()) as conn:
            result = heartbot.respond(conn, user)
    except Exception:
        # Provider bodies may contain credentials or private prompt data.
        return jsonify({"reply": "暂时无法生成回复，请稍后重试。"}), 503
    return jsonify({"reply": result["reply"], "skill": result["skill"], "mood": result["mood"],
                    "safety": result["safety"], "crisis": result["safety"] == "crisis"})


@app.post("/api/bye")
def api_bye():
    with closing(heartbot.db()) as conn:
        ok = heartbot.consolidate(conn)
    return jsonify({"ok": ok}), 200 if ok else 503


@app.get("/api/history")
def api_history():
    with closing(heartbot.db()) as conn:
        rows = conn.execute("SELECT role,content FROM messages ORDER BY id DESC LIMIT 50").fetchall()[::-1]
    return jsonify([{"role": role, "content": heartbot.clean_message(content)} for role, content in rows])


@app.get("/api/profile")
def api_profile():
    with closing(heartbot.db()) as conn:
        return jsonify(heartbot.get_profile(conn))


if __name__ == "__main__":
    import configure
    if not configure.load_config():
        configure.prompt_config()
    app.run(host="127.0.0.1", port=8899, debug=False)
