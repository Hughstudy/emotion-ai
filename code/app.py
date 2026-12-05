#!/usr/bin/env venv/bin/python
# -*- coding: utf-8 -*-
"""HeartBot Web — 手机友好的聊天界面 (Flask)"""
import os
from flask import Flask, request, jsonify
import heartbot

app = Flask(__name__)
app.config["JSON_AS_ASCII"] = False

@app.get("/")
def index():
    return open(os.path.join(os.path.dirname(__file__), "index.html"), encoding="utf-8").read()

@app.post("/api/chat")
def api_chat():
    data = request.get_json(force=True)
    user = (data.get("text") or "").strip()
    if not user:
        return jsonify({"reply": ""})
    conn = heartbot.db()
    level = heartbot.classify(user)
    if level == "crisis":
        conn.execute("INSERT INTO messages(ts,role,content) VALUES(?,?,?)", (heartbot.now(),"user",user))
        conn.execute("INSERT INTO messages(ts,role,content) VALUES(?,?,?)", (heartbot.now(),"assistant",heartbot.CRISIS_RESPONSE))
        conn.commit()
        return jsonify({"reply": heartbot.CRISIS_RESPONSE, "crisis": True})
    if heartbot.is_mood_checkin(user):
        try:
            reply = heartbot.chat(
                "你是晚风。用户刚完成一次一句话情绪打卡（崩溃/低落/一般/还行/不错 五档）。回复规则: 1-2句，接住这个状态，不追问、不建议、不分析。如果状态很差(哭/低落)，表示今晚随时在；如果状态好(还行/不错)，具体地肯定，不夸张。",
                heartbot.build_context(conn), user)
        except Exception:
            reply = "收到。今晚我都在。"
        conn.execute("INSERT INTO messages(ts,role,content) VALUES(?,?,?)", (heartbot.now(),"user",user))
        conn.execute("INSERT INTO messages(ts,role,content) VALUES(?,?,?)", (heartbot.now(),"assistant",reply))
        conn.execute("INSERT INTO episodes(ts,kind,content,tags) VALUES(?,?,?,?)", (heartbot.now(),"mood",user,"打卡"))
        conn.commit()
        return jsonify({"reply": reply})
    mood = heartbot.mood_of(user)
    system = heartbot.build_system(conn, mood)
    parts = heartbot.build_context(conn)
    try:
        reply = heartbot.chat(system, parts, user)
    except Exception as e:
        return jsonify({"reply": f"（我这边出了点问题：{e}）"}), 500
    conn.execute("INSERT INTO messages(ts,role,content) VALUES(?,?,?)", (heartbot.now(),"user",user))
    conn.execute("INSERT INTO messages(ts,role,content) VALUES(?,?,?)", (heartbot.now(),"assistant",reply))
    conn.commit()
    return jsonify({"reply": reply})

@app.post("/api/bye")
def api_bye():
    conn = heartbot.db()
    heartbot.consolidate(conn)
    return jsonify({"ok": True})

@app.get("/api/history")
def api_history():
    conn = heartbot.db()
    msgs = conn.execute("SELECT role,content FROM messages ORDER BY id DESC LIMIT 50").fetchall()[::-1]
    return jsonify([{"role": r, "content": c} for r, c in msgs])

@app.get("/api/profile")
def api_profile():
    conn = heartbot.db()
    return jsonify(heartbot.get_profile(conn))

if __name__ == "__main__":
    import configure
    if not configure.load_config():
        print("首次使用：先配置API（OpenAI兼容）")
        configure.prompt_config()
    app.run(host="127.0.0.1", port=8899, debug=False)
