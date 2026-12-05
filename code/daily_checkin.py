#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
晚风每日主动消息生成器（供cron调用，只写本地文件，不自动推送——推送是产品决策，先人工审）
证据: 负性情绪在生理夜间达峰、傍晚最低(Emens et al. 2020 circadian rhythm in negative affect)。
→ 晚间check-in更有价值不是安慰，深夜低峰已过。
用法: ./venv/bin/python daily_checkin.py [--hour 21]
输出: checkin_msg.txt (一条不追问、不带链接的问候)
"""
import sys, json, sqlite3, datetime, heartbot

def make_checkin(hour=None):
    conn = heartbot.db()
    prof = heartbot.get_profile(conn)
    eps = conn.execute(
        "SELECT content FROM episodes WHERE kind='mood' ORDER BY id DESC LIMIT 7"
    ).fetchall()
    recent_moods = [c for (c,) in eps]
    stage = prof.get("stage", "rumination")
    today = datetime.date.today().strftime("%m月%d日")
    system = f"""你是晚风，失恋陪伴AI。写今天{today}给用户的主动问候，一条消息，规则:
- 30-60字，像朋友顺口一问，不像通知
- 绝不追问、绝不带问号结尾的连环追问，最多一个轻问题或干脆没有
- 结合TA的阶段({stage})和最近情绪走势({'、'.join(recent_moods[-3:]) if recent_moods else '无记录'})，别提"打卡""任务"这类产品词
- 反刍期: 只表示在，不催进步；重建期: 可以轻轻提一件TA自己的事
- 不发心灵鸡汤，不用感叹号开头的口号
只输出这条消息本身。"""
    try:
        msg = heartbot.chat(system, [], f"生成{today}的问候", temperature=0.8)
        return msg.strip()
    except Exception as e:
        return f"（生成失败: {e}）"

if __name__ == "__main__":
    hour = sys.argv[sys.argv.index("--hour")+1] if "--hour" in sys.argv else None
    msg = make_checkin(hour)
    with open("checkin_msg.txt", "w", encoding="utf-8") as f:
        f.write(msg)
    print(msg)
