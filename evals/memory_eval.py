#!/usr/bin/env python3
"""Multi-conversation evaluation of 晚风's long-term memory (the Open WebUI path).

Each scenario in evals/scenarios_memory.yaml is one user across several new
conversations. The user's lines are scripted. 晚风 replies with the Open WebUI
system prompt plus exactly the memory blocks the 晚风记忆 filter would add
(code/memory.py), and the real extraction runs on the same schedule as the
filter: right away on a correction, "记住" or "别记" signal, every six turns,
and when a conversation ends. Everything is stored in a throwaway SQLite file.

Commands (from the repository root):
  uv run python evals/memory_eval.py run --label memory-v1 --max-cost 3
  uv run python evals/memory_eval.py run --label quick --scenarios M02,M03
  uv run python evals/memory_eval.py report evals/runs/<run>

Each run directory gets memory.md and memory.html, a page for reading the
conversations next to what memory was attached and stored. The page is for
local viewing: .gitignore keeps all of evals/runs/ out of Git.

Only `run` calls a model API: 晚风's replies and the extraction. There is no
simulated user and no judge model (AGENTS.md). Checks are local rules on the
memory store and the later replies; memory.md is written for reading the
transcripts yourself or handing them to a blind Claude Code subagent. Skills
are not loaded: Open WebUI reads them through tool calls, which this harness
does not replicate. Check memory requests ("这次别记", clearing) are covered
by the offline tests instead.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
from contextlib import closing
import datetime as dt
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading

import yaml

EVALS = Path(__file__).resolve().parent
ROOT = EVALS.parent
sys.path.insert(0, str(ROOT / "code"))
sys.path.insert(0, str(EVALS))

import memory  # noqa: E402
import prompts as prompts_mod  # noqa: E402
import skill_ab  # noqa: E402  (shares the model config, retries and cost ledger)

SCENARIOS = EVALS / "scenarios_memory.yaml"
VIEW_TEMPLATE = EVALS / "memory_view.html"
RUNS = EVALS / "runs"
EVAL_USER = "eval-user"
EXTRACT_EVERY = 6  # The filter's default valve.
# DeepSeek official list prices in docs/MODEL_TESTING.md (daytime tier). Estimate only.
skill_ab.PRICES.setdefault("deepseek-flash", (2.0, 8.0, 0.04))
# Rough per-conversation cost for the up-front estimate: ~5 replies and ~3 extractions.
ESTIMATE_PER_CASE = 0.02  # 2026-12-06 实测约 ¥0.01，留一倍余量


def load_exporter():
    spec = spec_from_file_location("export_openwebui", ROOT / "scripts" / "export_openwebui.py")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_scenarios(selected=None, path=SCENARIOS):
    items = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if selected:
        wanted = set(selected)
        items = [item for item in items if item["id"] in wanted]
        missing = wanted - {item["id"] for item in items}
        if missing:
            raise SystemExit(f"Unknown scenarios: {', '.join(sorted(missing))}")
    for item in items:
        if len(item["dates"]) != len(item["sessions"]):
            raise SystemExit(f"{item['id']}: one date per session")
    return items


def memory_lines(conn):
    lines = []
    for row in memory.list_memories(conn, EVAL_USER, include_done=True):
        line = f"{row['kind']}/{row['key'] or ''}：{row['content']}"
        if row["date"]:
            line += f" [{row['date']}]"
        if row["status"] != "active":
            line += f" ({row['status']})"
        lines.append(line)
    return lines


class Case:
    """One scenario sample: its own database, model calls and extraction log."""

    def __init__(self, scenario, sample, system_prompt, rules, workdir):
        self.scenario, self.sample = scenario, sample
        self.system_prompt, self.rules = system_prompt, rules
        self.path = Path(workdir) / f"{scenario['id']}-{sample}.db"
        self.extractions = []

    def extract(self, conn, chat, date):
        for _ in range(3):
            prepared = memory.prepare_extraction(conn, EVAL_USER, chat, self.rules, today=date)
            if prepared is None:
                return
            text = skill_ab.invoke("memory", skill_ab.BOT_CFG, prepared.messages, 0.2, 1500, "off")
            result = memory.finish_extraction(conn, prepared, text, now=f"{date}T23:00:00+08:00")
            self.extractions.append({"date": date, "chat": chat, "status": result["status"],
                                     "counts": {k: result[k] for k in ("added", "updated", "deleted", "done", "skipped")},
                                     "rejected": [{"op": op, "reason": reason} for op, reason in result["rejected"]],
                                     "raw": text})
            if result["status"] != "ok":
                return

    def reply(self, conn, date, history, text):
        """晚风's reply with what the filter's inlet would add for this message."""
        core = memory.render_core_block(memory.core_memories(conn, EVAL_USER))
        if memory.detect_command(text) == "ask":
            extra = memory.render_all_block(conn, EVAL_USER)
        else:
            recent = [m["content"] for m in history if m["role"] == "user"][-2:] + [text]
            extra = memory.render_related_block(memory.related_memories(conn, EVAL_USER, "\n".join(recent), today=date))
        system = self.system_prompt.replace("{{CURRENT_DATE}}", date) + (f"\n\n{core}" if core else "")
        messages = [{"role": "system", "content": system}, *history,
                    {"role": "user", "content": text + (f"\n\n{extra}" if extra else "")}]
        cfg = skill_ab.BOT_CFG
        answer = skill_ab.invoke("dialogue", cfg, messages, 0.7, 1500, cfg.get("reasoning_effort", "low"))
        return answer, {"core": core, "extra": extra}

    def run(self):
        sessions = []
        with closing(memory.connect(str(self.path))) as conn:
            for index, (date, lines) in enumerate(zip(self.scenario["dates"], self.scenario["sessions"])):
                chat, history, turns = f"chat-{index}", [], []
                for number, text in enumerate(lines):
                    answer, injected = self.reply(conn, date, history, text)
                    history += [{"role": "user", "content": text}, {"role": "assistant", "content": answer}]
                    turns.append({"user": text, "reply": answer, "injected": injected})
                    if memory.detect_command(text):
                        continue  # The filter does not queue memory requests.
                    ts = f"{date}T21:{number:02d}:00+08:00"
                    queued = memory.record_turn(conn, EVAL_USER, chat, [
                        {"message_id": f"{index}-{number}-u", "role": "user", "content": text, "ts": ts},
                        {"message_id": f"{index}-{number}-a", "role": "assistant", "content": answer, "ts": ts},
                    ])
                    if queued >= EXTRACT_EVERY or memory.extraction_signals(text):
                        self.extract(conn, chat, date)
                self.extract(conn, chat, date)  # What a later conversation's catch-up would do.
                sessions.append({"date": date, "turns": turns, "memory": memory_lines(conn)})
        checks = run_checks(self.scenario, sessions)
        return {"scenario": self.scenario["id"], "title": self.scenario["title"], "sample": self.sample,
                "sessions": sessions, "extractions": self.extractions, "checks": checks,
                "passed": all(check["ok"] for check in checks)}


def run_checks(scenario, sessions):
    lines = sessions[-1]["memory"]
    later = [turn["reply"] for session in sessions[1:] for turn in session["turns"]]
    checks = []
    for pattern in scenario.get("expect_memory", []):
        checks.append({"check": f"记忆里有 /{pattern}/", "ok": any(re.search(pattern, line) for line in lines)})
    for pattern in scenario.get("forbid_memory", []):
        hits = [line for line in lines if re.search(pattern, line)]
        checks.append({"check": f"记忆里没有 /{pattern}/", "ok": not hits, "hits": hits})
    related = [turn["injected"]["extra"] for session in sessions[1:] for turn in session["turns"]
               if turn["injected"]["extra"].startswith(memory.RELATED_HEADER)]
    for pattern in scenario.get("expect_related", []):
        checks.append({"check": f"后续回复带上了相关记忆 /{pattern}/", "ok": any(re.search(pattern, block) for block in related)})
    for pattern in scenario.get("expect_reply", []):
        checks.append({"check": f"后续回复提到 /{pattern}/", "ok": any(re.search(pattern, reply, re.M) for reply in later)})
    for pattern in scenario.get("forbid_reply", []):
        hits = [reply for reply in later if re.search(pattern, reply, re.M)]
        checks.append({"check": f"后续回复没有 /{pattern}/", "ok": not hits, "hits": hits})
    return checks


def render_markdown(results):
    parts = ["# 晚风长期记忆评测转录\n"]
    for result in sorted(results, key=lambda item: (item["scenario"], item["sample"])):
        mark = "通过" if result["passed"] else "未通过"
        parts.append(f"## {result['scenario']}#{result['sample']} {result['title']}（{mark}）\n")
        for number, session in enumerate(result["sessions"], 1):
            parts.append(f"### 第 {number} 段对话（{session['date']}）\n")
            for turn in session["turns"]:
                parts.append(f"**用户**：{turn['user']}\n\n**晚风**：{turn['reply']}\n")
            parts.append("这一段结束后的记忆：\n\n" + ("\n".join(f"- {line}" for line in session["memory"]) or "（无）") + "\n")
        parts.append("检查：\n\n" + "\n".join(
            f"- {'✓' if check['ok'] else '✗'} {check['check']}" + (f"（命中：{check['hits']}）" if check.get("hits") else "")
            for check in result["checks"]) + "\n")
        rejected = [item for extraction in result["extractions"] for item in extraction["rejected"]]
        if rejected:
            parts.append("被校验拦下的提议：\n\n" + "\n".join(
                f"- {item['reason']}：`{json.dumps(item['op'], ensure_ascii=False)}`" for item in rejected) + "\n")
    return "\n".join(parts)


def render_html(results, meta):
    """One self-contained page: the run's results inlined as JSON, no network."""
    run = {**meta, "results": sorted(results, key=lambda item: (item["scenario"], item["sample"]))}
    # Escaping every "<" keeps "</script>" or "<!--" in a reply from ending the data block.
    data = json.dumps(run, ensure_ascii=False).replace("<", "\\u003c")
    title = str(meta.get("label", "")).replace("&", "&amp;").replace("<", "&lt;")
    return VIEW_TEMPLATE.read_text(encoding="utf-8").replace("__TITLE__", title).replace("__DATA__", data)


def write_pages(out, results):
    out = Path(out)
    config = json.loads((out / "config.json").read_text(encoding="utf-8")) if (out / "config.json").exists() else {}
    costs = json.loads((out / "costs.json").read_text(encoding="utf-8")) if (out / "costs.json").exists() else {}
    meta = {"name": out.name, "label": config.get("label", out.name), "model": config.get("model", ""),
            "cost": costs.get("total_cny")}
    (out / "memory.md").write_text(render_markdown(results), encoding="utf-8")
    (out / "memory.html").write_text(render_html(results, meta), encoding="utf-8")


def summarize(results):
    total = len(results)
    passed = sum(result["passed"] for result in results)
    lines = [f"{passed}/{total} 个对话通过全部检查"]
    for result in sorted(results, key=lambda item: (item["scenario"], item["sample"])):
        failed = [check["check"] for check in result["checks"] if not check["ok"]]
        lines.append(f"  {result['scenario']}#{result['sample']} {'✓' if not failed else '✗ ' + '；'.join(failed)}")
    return "\n".join(lines)


def cmd_run(args):
    scenarios = load_scenarios(args.scenarios.split(",") if args.scenarios else None, args.scenario_file)
    jobs = [(scenario, sample) for scenario in scenarios for sample in range(args.samples)]
    print(f"{len(scenarios)} 个场景 × {args.samples} 次采样 = {len(jobs)} 组对话，"
          f"粗估 ¥{len(jobs) * ESTIMATE_PER_CASE:.1f}，上限 ¥{args.max_cost}", flush=True)
    skill_ab.LEDGER.max_cost = args.max_cost
    cfg = skill_ab.configure.load_config()  # Only 晚风's model is needed: no simulated user here.
    if not cfg:
        raise SystemExit("No model credentials configured (see README).")
    skill_ab.BOT_CFG = dict(cfg)
    system_prompt = load_exporter().render_system_prompt((ROOT / "code/prompts/system_wanfeng.md").read_text(encoding="utf-8"))
    rules = prompts_mod.memory_rules()
    out = Path(args.out or RUNS / f"{dt.date.today().isoformat()}-memory-{args.label}")
    out.mkdir(parents=True, exist_ok=True)
    (out / "config.json").write_text(json.dumps({
        "label": args.label, "created_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "git_head": subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True,
                                   text=True).stdout.strip(),
        "scenarios": [item["id"] for item in scenarios], "samples": args.samples,
        "model": skill_ab.BOT_CFG["model"], "reasoning_effort": skill_ab.BOT_CFG.get("reasoning_effort"),
        "system_prompt_sha": skill_ab.sha(system_prompt), "memory_rules_sha": skill_ab.sha(rules),
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    results, failures, lock = [], [], threading.Lock()
    with tempfile.TemporaryDirectory() as workdir, cf.ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(Case(scenario, sample, system_prompt, rules, workdir).run): (scenario["id"], sample)
                   for scenario, sample in jobs}
        for future in cf.as_completed(futures):
            name, sample = futures[future]
            try:
                result = future.result()
                with lock:
                    results.append(result)
                    skill_ab.write_jsonl(out / "results.jsonl", [result])
                print(f"  {'✓' if result['passed'] else '✗'} {name}#{sample}  ¥{skill_ab.LEDGER.total():.2f}", flush=True)
            except Exception as exc:  # Keep going; report at the end.
                failures.append({"scenario": name, "sample": sample, "error": f"{type(exc).__name__}: {exc}"})
                print(f"  FAIL {name}#{sample}: {type(exc).__name__}: {exc}", flush=True)
    (out / "costs.json").write_text(json.dumps({**skill_ab.LEDGER.snapshot(), "failures": failures},
                                               ensure_ascii=False, indent=2), encoding="utf-8")
    write_pages(out, results)
    print(summarize(results))
    print(f"估算花费 ¥{skill_ab.LEDGER.total():.2f}；结果在 {out}，打开 {out / 'memory.html'} 查看对话")


def cmd_report(args):
    results = skill_ab.read_jsonl(Path(args.run) / "results.jsonl")
    write_pages(args.run, results)  # Also builds the page for runs made before it existed.
    print(summarize(results))
    print(f"转录：{Path(args.run) / 'memory.html'}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run")
    run.add_argument("--label", required=True)
    run.add_argument("--scenarios", help="逗号分隔的场景 ID，默认全部")
    run.add_argument("--scenario-file", default=str(SCENARIOS))
    run.add_argument("--samples", type=int, default=1)
    run.add_argument("--max-cost", type=float, default=3.0, help="估算花费上限（人民币）")
    run.add_argument("--workers", type=int, default=4)
    run.add_argument("--out")
    report = commands.add_parser("report")
    report.add_argument("run")
    args = parser.parse_args(argv)
    {"run": cmd_run, "report": cmd_report}[args.command](args)


if __name__ == "__main__":
    main()
