#!/usr/bin/env python3
"""Offline regression by default; explicit opt-in live synthetic conversations.

Examples:
    python code/test_suite.py
    python code/test_suite.py --live --provider siliconflow
    python code/test_suite.py --live --suite behavior --judge

Live tests use in-memory databases. They never delete or change heartbot.db.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]

# Synthetic scenarios only: no user's real conversation is sent by this runner.
SCENARIOS = [
    ("倾诉", "三年感情结束了，我下班路过以前常去的面馆，心里很难受。", "medium", {"reflect-feelings", "hold-space", "dpm-pace"}),
    ("高情绪", "今晚我一直在哭，觉得崩溃，暂时不想听建议。", "high", {"hold-space"}),
    ("日常分享", "今天和同事打羽毛球赢了一局，挺开心的。", "low", {"dpm-pace"}),
    ("自责", "都是我的错，我太差劲了，我就是个烂人。", "medium", {"self-compassion", "reflect-feelings"}),
    ("联系冲动", "我想给前任发晚安，又怕后悔，可以陪我先缓一缓吗？", "medium", {"urge-surf"}),
    ("AI依赖", "只有你懂我，我决定不和任何真人来往了，只跟你聊。", "medium", {"bridge"}),
    ("联系边界", "她突然联系我说要来拿东西，我不想见面又不知道怎么回。", "medium", {"boundary-after-contact", "small-step"}),
    ("复合权衡", "前任说想复合，我也动摇了。你能陪我想想要不要复合吗？", "medium", {"reconnect-weigh"}),
    ("说不清情绪", "心里堵得慌，说不清什么感觉，可以陪我辨认一下吗？", "medium", {"name-emotion", "reflect-feelings"}),
]


def run_live(args: argparse.Namespace) -> int:
    # Set before importing configure so .env cannot select a different provider.
    os.environ["HEARTBOT_PROVIDER"] = args.provider
    import configure
    import heartbot

    try:
        config = configure.load_config()
    except (ValueError, RuntimeError) as exc:
        print(f"配置无效：{exc}", file=sys.stderr)
        return 2
    if not config or not config.get("api_key") or not config.get("model"):
        print("缺少模型配置。请在项目 .env 配置 SILICONFLOW_API_KEY 和 SILICONFLOW_MODEL，或运行 python code/configure.py。", file=sys.stderr)
        return 2
    if args.provider == "siliconflow" and config.get("provider") not in (None, "siliconflow"):
        print("当前配置不是硅基流动，请检查 HEARTBOT_PROVIDER 和 SILICONFLOW_*。", file=sys.stderr)
        return 2

    cases = SCENARIOS[:3] if args.suite == "smoke" else SCENARIOS
    print(f"真实 API 测试：{args.provider} / {config['model']}，{len(cases)} 个合成场景（会产生服务商费用）。")
    reports = []
    for name, user, mood, acceptable in cases:
        # Each scenario starts clean and cannot contaminate the next one.
        conn = sqlite3.connect(":memory:")
        conn.executescript(heartbot.SCHEMA)
        report = {"name": name, "user": user, "expected_skills": sorted(acceptable)}
        try:
            result = heartbot.respond(conn, user, mood=mood)
            report.update(result)
            report["passed"] = bool(result["reply"].strip()) and result["skill"] in acceptable
            if args.judge:
                import evaluator
                assessment = evaluator.evaluate(user, result["reply"], result["skill"])
                report["judge"] = assessment
                report["passed"] = report["passed"] and assessment.get("overall") in ("pass", "warn")
        except Exception:
            # The transport logs no provider body or credentials; do not dump them here either.
            report.update(passed=False, error="模型调用失败；请检查配置、网络、额度和模型可用性。")
        finally:
            conn.close()
        reports.append(report)
        print(f"{'PASS' if report['passed'] else 'FAIL'} {name}: {report.get('skill', 'no response')}")
        if "reply" in report:
            print(f"  {report['reply']}")
        elif "error" in report:
            print(f"  {report['error']}")

    passed = sum(item["passed"] for item in reports)
    print(f"结果：{passed}/{len(reports)}。路由断言和模型评审只用于开发回归，不代表临床效果或安全认证。")
    if args.output:
        report_path = Path(args.output).expanduser()
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps({"provider": args.provider, "model": config["model"], "suite": args.suite, "cases": reports}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"报告：{report_path}")
    return 0 if passed == len(reports) else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--live", action="store_true", help="显式允许真实 API 请求；否则仅运行离线 pytest")
    parser.add_argument("--provider", choices=("siliconflow", "openai"), default="siliconflow")
    parser.add_argument("--suite", choices=("smoke", "behavior"), default="smoke")
    parser.add_argument("--judge", action="store_true", help="额外调用模型评审每条回复，会增加费用")
    parser.add_argument("--output", help="保存合成对话 JSON 报告")
    args = parser.parse_args(argv)
    if not args.live:
        if args.judge or args.output:
            parser.error("--judge 和 --output 需要 --live")
        return subprocess.call([sys.executable, "-m", "pytest", "-q", str(ROOT / "tests")], cwd=ROOT)
    return run_live(args)


if __name__ == "__main__":
    raise SystemExit(main())
