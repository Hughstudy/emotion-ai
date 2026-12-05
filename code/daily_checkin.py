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
    from prompts import DAILY_SYSTEM_TEMPLATE
    system = DAILY_SYSTEM_TEMPLATE.format(today=today, stage=stage, recent_moods=('、'.join(recent_moods[-3:]) if recent_moods else '无记录'))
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
