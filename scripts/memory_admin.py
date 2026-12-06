#!/usr/bin/env python3
"""View, export, delete or pause 晚风's long-term memory on this machine.

Works on the SQLite file the 晚风记忆 filter writes, by default
.openwebui/data/wanfeng_memory.db. No model, network or Open WebUI process is
involved; it is safe to run while Open WebUI is up.

Usage:
    uv run python scripts/memory_admin.py list [--all]
    uv run python scripts/memory_admin.py export > memory.json
    uv run python scripts/memory_admin.py delete 12 15
    uv run python scripts/memory_admin.py reset [--yes]
    uv run python scripts/memory_admin.py pause
    uv run python scripts/memory_admin.py resume
"""
from __future__ import annotations

import argparse
from contextlib import closing
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "code"))
import memory  # noqa: E402

DEFAULT_DB = ROOT / ".openwebui" / "data" / "wanfeng_memory.db"
KIND_NAMES = {"profile": "背景", "person": "重要的人", "preference": "沟通偏好", "avoid": "少提",
              "feedback": "做法反馈", "event": "经历", "mood": "情绪", "plan": "计划"}
STATUS_NAMES = {"muted": "（不主动提）", "done": "（已过去）"}


def pick_user(conn, wanted: str | None) -> str:
    users = memory.user_ids(conn)
    if wanted:
        return wanted
    if len(users) == 1:
        return users[0]
    if not users:
        raise SystemExit("还没有任何记忆。")
    raise SystemExit("有多个用户，请用 --user 指定：" + "、".join(users))


def describe(row: dict) -> str:
    label = KIND_NAMES.get(row["kind"], row["kind"])
    if row["key"]:
        label += "/" + row["key"]
    when = f" [{row['date']}]" if row["date"] else ""
    return f"m{row['id']:<5} {label}{when}：{row['content']}{STATUS_NAMES.get(row['status'], '')}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("list", "export", "delete", "reset", "pause", "resume"))
    parser.add_argument("ids", nargs="*", help="delete 用：记忆编号，例如 12 或 m12")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--user", help="Open WebUI 用户 ID；只有一个用户时可省略")
    parser.add_argument("--all", action="store_true", help="list 时也显示已经过去的计划")
    parser.add_argument("--yes", action="store_true", help="reset 时不再询问")
    args = parser.parse_args(argv)
    if not args.db.exists():
        print(f"没有找到记忆数据库：{args.db}", file=sys.stderr)
        return 1
    with closing(memory.connect(str(args.db))) as conn:
        user_id = pick_user(conn, args.user)
        if args.command == "list":
            rows = memory.list_memories(conn, user_id, include_done=args.all)
            paused = "（记忆已暂停）" if not memory.memory_enabled(conn, user_id) else ""
            print(f"用户 {user_id}，共 {len(rows)} 条{paused}")
            for row in rows:
                print(describe(row))
        elif args.command == "export":
            rows = memory.list_memories(conn, user_id, include_done=True)
            json.dump({"user_id": user_id, "memories": rows}, sys.stdout, ensure_ascii=False, indent=2)
            print()
        elif args.command == "delete":
            if not args.ids:
                parser.error("delete 需要至少一个编号")
            for raw in args.ids:
                memory_id = int(raw.lower().removeprefix("m")) if raw.lower().removeprefix("m").isdigit() else None
                ok = memory_id is not None and memory.delete_memory(conn, user_id, memory_id)
                print(f"{raw}：{'已删除' if ok else '没有这条'}")
        elif args.command == "reset":
            if not args.yes and input("会删除这个用户的全部记忆，不能恢复。输入 yes 确认：").strip() != "yes":
                print("已取消。")
                return 1
            print(f"已清空 {memory.reset_user(conn, user_id)} 条记忆。")
        else:
            memory.set_user_paused(conn, user_id, args.command == "pause")
            print("记忆已暂停：不再记住新内容，也不再带上旧记忆。" if args.command == "pause" else "记忆已恢复。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
