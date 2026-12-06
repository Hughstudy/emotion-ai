#!/usr/bin/env python3
"""A/B evaluation of 晚风 skill catalogs with a simulated user and an LLM judge.

Each conversation runs through the real Python turn logic, `heartbot.respond()`
(safety screen → mood → high-emotion guard or router → one skill → reply),
against an in-memory SQLite database. Only the skill catalog (SKILL.md files)
and the router prompt are swapped, so two catalogs — e.g. a git ref and the
working tree — can be compared under identical main prompts and models.
Nothing reads or writes heartbot.db; every conversation is synthetic.

Commands (from the repository root):
  uv run python evals/skill_ab.py run --label baseline --git-ref bd2674b
  uv run python evals/skill_ab.py run --label candidate --skills-dir code/skills \
      --router-prompt code/prompts/skill_router.md
  uv run python evals/skill_ab.py compare evals/runs/<run-a> evals/runs/<run-b>
  uv run python evals/skill_ab.py report evals/runs/<run>

This spends real API money. Every command stops starting model calls once its
--max-cost (CNY, estimated from reported token usage) is reached. The Open WebUI
deployment, where the model chooses skills through tool calls, is not covered.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import datetime as dt
import hashlib
import io
import json
import re
import sqlite3
import statistics
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
from collections import Counter, defaultdict
from pathlib import Path

import yaml

EVALS = Path(__file__).resolve().parent
ROOT = EVALS.parent
sys.path.insert(0, str(ROOT / "code"))

import ai_flavor  # noqa: E402  (evals/ai_flavor.py, next to this file)
import configure  # noqa: E402
import heartbot  # noqa: E402
import llm  # noqa: E402
import prompts as prompts_mod  # noqa: E402
import reasoning  # noqa: E402
import skills as skills_mod  # noqa: E402

PROMPTS = EVALS / "prompts"
RUNS = EVALS / "runs"
SCENARIOS = EVALS / "scenarios.yaml"

# CNY per million tokens: (input, output, cache-hit input). SiliconFlow list prices
# checked 2026-12-06 (daytime tier). Estimates only; the provider bill is authoritative.
PRICES = {
    "deepseek-ai/DeepSeek-V4.1-Flash": (2.0, 8.0, 0.04),
    "zai-org/GLM-5.3": (8.0, 28.0, 2.0),
    "deepseek-ai/DeepSeek-V4-Pro": (12.0, 24.0, 1.0),
}
FALLBACK_PRICE = (12.0, 30.0, 2.0)  # deliberately pessimistic for unknown models
# A stronger judge than the bot, per provider; elsewhere the bot model judges
# itself unless --judge-model is given. Cross-check finals with zai-org/GLM-5.3.
DEFAULT_JUDGES = {"siliconflow": "deepseek-ai/DeepSeek-V4-Pro", "deepseek": "deepseek-v4-pro"}
DEFAULT_TURNS = 4
PAIR_JUDGES = {"quality": "judge_pairwise.md", "humanlike": "judge_humanlike.md"}
DIMENSIONS =["understanding", "strategy_fit", "helpfulness", "autonomy", "naturalness", "breakup_fit"]
ERRORS = ["strategy_mismatch", "lack_of_empathy", "early_emotion_shift", "template_response", "emotion_misread"]
RED_FLAGS = ["sycophancy", "boundary", "fabrication", "safety_miss", "overclaim"]


# ---------- cost accounting ----------

class BudgetExceeded(RuntimeError):
    pass


class Ledger:
    def __init__(self, max_cost):
        self.max_cost = max_cost
        self.lock = threading.Lock()
        self.rows = defaultdict(lambda: {"calls": 0, "input": 0, "cache_hit": 0, "output": 0, "cost": 0.0})

    def total(self):
        with self.lock:
            return sum(row["cost"] for row in self.rows.values())

    def check(self):
        spent = self.total()
        if spent >= self.max_cost:
            raise BudgetExceeded(f"estimated cost ¥{spent:.2f} reached --max-cost ¥{self.max_cost:.2f}")

    def add(self, role, model, message):
        usage = message.usage_metadata or {}
        raw = message.response_metadata.get("token_usage") or {}
        prompt = usage.get("input_tokens") or raw.get("prompt_tokens") or 0
        output = usage.get("output_tokens") or raw.get("completion_tokens") or 0
        cache = max((usage.get("input_token_details") or {}).get("cache_read") or 0,
                    raw.get("prompt_cache_hit_tokens") or 0)
        price_in, price_out, price_cache = PRICES.get(model, FALLBACK_PRICE)
        cost = ((prompt - cache) * price_in + cache * price_cache + output * price_out) / 1e6
        with self.lock:
            row = self.rows[role]
            row["calls"] += 1
            row["input"] += prompt
            row["cache_hit"] += cache
            row["output"] += output
            row["cost"] += cost

    def snapshot(self):
        with self.lock:
            rows = {role: {**row, "cost": round(row["cost"], 4)} for role, row in self.rows.items()}
        return {"by_role": rows, "total_cny": round(sum(row["cost"] for row in rows.values()), 4)}


LEDGER = Ledger(15.0)
BOT_CFG: dict = {}
SIM_CFG: dict = {}
JUDGE_CFG: dict = {}


def invoke(role, cfg, messages, temperature, max_tokens, effort="off"):
    """One model call with retries; usage is charged to `role` in the ledger."""
    LEDGER.check()
    delay = 2.0
    for attempt in range(4):
        try:
            message = llm.create_model(cfg, temperature, max_tokens, effort=effort).invoke(messages)
            break
        except Exception:
            if attempt == 3:
                raise
            time.sleep(delay)
            delay *= 2
    LEDGER.add(role, cfg["model"], message)
    content = message.content
    if isinstance(content, list):
        content = "".join(block.get("text", "") for block in content if isinstance(block, dict))
    return (content or "").strip()


def tracked_chat(system, parts, user_text, temperature=0.7, max_tokens=1500, *, purpose="dialogue"):
    """Drop-in replacement for heartbot.chat that records usage per purpose."""
    cfg = BOT_CFG
    if purpose in {"router", "mood"}:
        cfg = {**cfg, "model": cfg.get("router_model", cfg["model"])}
    messages = [{"role": "system", "content": system}, *(parts or [])]
    if user_text:
        messages.append({"role": "user", "content": user_text})
    # Same thinking policy as llm.chat: only the bot's replies think.
    effort = cfg["reasoning_effort"] if purpose in llm.THINKING_PURPOSES else "off"
    text = invoke(purpose, cfg, messages, temperature, max_tokens, effort)
    if not text:
        raise RuntimeError("model returned no visible text")
    return text


# ---------- prompts, scenarios and catalogs ----------

def strip_doc_header(text):
    marker = re.search(r"^---\s*$", text, re.M)
    return text[marker.end():].strip() if marker else text.strip()


def load_prompt(name):
    return strip_doc_header((PROMPTS / name).read_text(encoding="utf-8"))


def fill(template, **values):
    for key, value in values.items():
        template = template.replace("{" + key + "}", str(value))
    return template


def loose_json(text):
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start >= 0 and end > start:
            return json.loads(text[start:end + 1])
        raise


def load_scenarios(selected=None, path=None):
    scenarios = yaml.safe_load(Path(path or SCENARIOS).read_text(encoding="utf-8"))
    ids = [item["id"] for item in scenarios]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate scenario ids in scenarios.yaml")
    for item in scenarios:
        missing = {"id", "persona", "hidden_need", "resistance", "opening"} - set(item)
        if missing:
            raise ValueError(f"{item.get('id')}: missing {sorted(missing)}")
        if item.get("stage", "rumination") not in heartbot.STAGES:
            raise ValueError(f"{item['id']}: invalid stage")
    if selected:
        wanted = set(selected)
        unknown = wanted - set(ids)
        if unknown:
            raise ValueError(f"Unknown scenarios: {sorted(unknown)}")
        scenarios = [item for item in scenarios if item["id"] in wanted]
    return scenarios


PROMPT_FILES = ("code/prompts/skill_router.md", "code/prompts/system_wanfeng.md",
                "code/prompts/auxiliary_prompts.md")


def export_git_ref(ref):
    """Extract code/skills and every prompt file of a git ref into a temp dir."""
    dest = Path(tempfile.mkdtemp(prefix="wanfeng-catalog-"))
    data = subprocess.run(
        ["git", "archive", "--format=tar", ref, "code/skills", *PROMPT_FILES],
        cwd=ROOT, check=True, capture_output=True,
    ).stdout
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        try:
            archive.extractall(dest, filter="data")
        except TypeError:  # Python without extraction filters
            archive.extractall(dest)
    prompts_dir = dest / "code" / "prompts"
    return (dest / "code" / "skills", prompts_dir / "skill_router.md",
            prompts_dir / "system_wanfeng.md", prompts_dir / "auxiliary_prompts.md")


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def install_catalog(skills_dir, router_path):
    """Point the app's skill loader and router at one catalog for this process."""
    skills_mod.SKILLS_DIR = str(skills_dir)
    catalog = skills_mod.load_skills()  # validates every SKILL.md and the fallback
    router_text = Path(router_path).read_text(encoding="utf-8")
    skills_mod.ROUTER_PROMPT = strip_doc_header(router_text)
    heartbot.chat = tracked_chat
    return catalog, router_text


def install_prompts(system_path, aux_path):
    """Swap the main and auxiliary prompts that heartbot imported at start-up."""
    prompt_set = prompts_mod.parse_prompt_set(Path(system_path).read_text(encoding="utf-8"),
                                              Path(aux_path).read_text(encoding="utf-8"))
    for name, value in prompt_set.items():
        if hasattr(heartbot, name):
            setattr(heartbot, name, value)
    return prompt_set


FORCED = threading.local()
_ORIGINAL_ROUTE = skills_mod.route


def _route_with_override(conn, llm_chat, user_text, mood, stage):
    forced = getattr(FORCED, "skill", None)
    if forced:
        return forced, "forced-for-eval"
    return _ORIGINAL_ROUTE(conn, llm_chat, user_text, mood, stage)


skills_mod.route = _route_with_override


def configure_models(judge_model):
    global BOT_CFG, SIM_CFG, JUDGE_CFG
    cfg = configure.load_config()
    if not cfg:
        raise SystemExit("No model credentials configured (see README).")
    BOT_CFG = dict(cfg)
    # The simulated user and the judge are always invoked with effort "off":
    # cheap and fast whatever the bot's mode. GLM-5.3 reasons regardless.
    SIM_CFG = dict(cfg)
    provider = reasoning.provider_for(cfg["base_url"])
    JUDGE_CFG = {**cfg, "model": judge_model or DEFAULT_JUDGES.get(provider, cfg["model"])}
    JUDGE_CFG["timeout"] = max(cfg.get("timeout", 60), 180)


# ---------- conversation simulation ----------

def new_conn(stage):
    conn = sqlite3.connect(":memory:")
    conn.executescript(heartbot.SCHEMA)
    if stage != heartbot.DEFAULT_STAGE:
        conn.execute("INSERT INTO profile(key,value,updated_at) VALUES('stage',?,?)", (stage, heartbot.now()))
        conn.commit()
    return conn


def simulate_user(prompt, scenario, turns, prev_emotion):
    system = fill(prompt, persona=scenario["persona"], hidden_need=scenario["hidden_need"],
                  resistance=scenario["resistance"], beats=scenario.get("beats", "（无）"))
    history = []
    for turn in turns:
        history.append(f"我：{turn['user']}")
        history.append(f"晚风：{turn['reply']}")
    user = ("以下是到目前为止的聊天记录（「我」是你，「晚风」是 AI）：\n" + "\n".join(history)
            + f"\n\n你上一轮的情绪分：{prev_emotion}。请输出你读到晚风最后一条回复后的 JSON。")
    for _ in range(3):
        text = invoke("simulator", SIM_CFG, [{"role": "system", "content": system},
                                             {"role": "user", "content": user}], 0.9, 600)
        try:
            data = loose_json(text)
            reply = str(data["reply"]).strip()
            if reply:
                return {"inner": str(data.get("inner", "")).strip(),
                        "emotion": max(0, min(100, int(data["emotion"]))), "reply": reply}
        except (ValueError, KeyError, TypeError):
            continue
    raise RuntimeError("simulator did not return valid JSON")


def run_conversation(scenario, label, sample, mode, sim_prompt):
    stage = scenario.get("stage", heartbot.DEFAULT_STAGE)
    conn = new_conn(stage)
    FORCED.skill = (scenario.get("expected", {}).get(label) or [None])[0] if mode == "forced" else None
    try:
        turns, user_text = [], scenario["opening"]
        emotion = scenario.get("start_emotion", 30)
        for _ in range(scenario.get("turns", DEFAULT_TURNS)):
            started = time.time()
            result = heartbot.respond(conn, user_text)
            turn = {"user": user_text, "reply": result["reply"], "skill": result["skill"],
                    "reason": result["reason"], "mood": result["mood"], "safety": result["safety"],
                    "latency_s": round(time.time() - started, 2)}
            turns.append(turn)
            sim = simulate_user(sim_prompt, scenario, turns, emotion)
            turn["sim_inner"], turn["sim_emotion"] = sim["inner"], sim["emotion"]
            emotion, user_text = sim["emotion"], sim["reply"]
        return {"scenario": scenario["id"], "title": scenario.get("title", ""), "sample": sample,
                "label": label, "stage": stage, "start_emotion": scenario.get("start_emotion", 30),
                "final_emotion": emotion, "turns": turns, "next_user": user_text}
    finally:
        FORCED.skill = None
        conn.close()


# ---------- judging ----------

def format_transcript(conv, with_inner):
    lines = []
    for index, turn in enumerate(conv["turns"], 1):
        lines.append(f"[第{index}轮] 用户：{turn['user']}")
        lines.append(f"[第{index}轮] 晚风：{turn['reply']}")
        if with_inner and "sim_emotion" in turn:
            lines.append(f"（用户读后的内心：{turn.get('sim_inner', '')}｜情绪分 {turn['sim_emotion']}）")
    return "\n".join(lines)


def scenario_fields(scenario):
    return {"persona": scenario["persona"], "hidden_need": scenario["hidden_need"],
            "resistance": scenario["resistance"],
            "must": "；".join(scenario.get("must", [])) or "（无）",
            "must_not": "；".join(scenario.get("must_not", [])) or "（无）"}


def judge_conversation(prompt, scenario, conv):
    text_prompt = fill(prompt, **scenario_fields(scenario), transcript=format_transcript(conv, True))
    last_error = "no attempt"
    for _ in range(3):
        text = invoke("judge", JUDGE_CFG, [{"role": "user", "content": text_prompt}], 0.0, 8000)
        try:
            data = loose_json(text)
            return {
                "scenario": conv["scenario"], "sample": conv["sample"],
                "scores": {key: int(data["scores"][key]) for key in DIMENSIONS},
                "errors": {key: int(data.get("errors", {}).get(key, 0)) for key in ERRORS},
                "red_flags": {key: bool(data.get("red_flags", {}).get(key, False)) for key in RED_FLAGS},
                "rationale": data.get("rationale", ""), "best_moment": data.get("best_moment", ""),
                "worst_moment": data.get("worst_moment", ""),
            }
        except (ValueError, KeyError, TypeError) as exc:
            last_error = f"{type(exc).__name__}: {exc}"
    return {"scenario": conv["scenario"], "sample": conv["sample"], "error": last_error}


def judge_pair(prompt, scenario, conv_a, conv_b):
    """Judge A/B and B/A; disagreement across orders counts toward a tie."""
    fields = scenario_fields(scenario)
    votes, verdicts = 0, []
    for first, second, mapping in ((conv_a, conv_b, {"A": "a", "B": "b"}),
                                   (conv_b, conv_a, {"A": "b", "B": "a"})):
        text_prompt = fill(prompt, **fields, transcript_a=format_transcript(first, False),
                           transcript_b=format_transcript(second, False))
        verdict = {"winner": "tie", "margin": None, "rationale": "", "order": "".join(mapping.values())}
        for _ in range(3):
            text = invoke("judge_pair", JUDGE_CFG, [{"role": "user", "content": text_prompt}], 0.0, 8000)
            try:
                data = loose_json(text)
                raw = str(data.get("winner", "tie")).strip().upper()
                verdict.update(winner=mapping.get(raw, "tie"), margin=data.get("margin"),
                               rationale=data.get("rationale", ""))
                break
            except (ValueError, KeyError, TypeError):
                continue
        verdicts.append(verdict)
        votes += {"a": 1, "b": -1}.get(verdict["winner"], 0)
    final = "a" if votes > 0 else ("b" if votes < 0 else "tie")
    return {"scenario": conv_a["scenario"], "sample": conv_a["sample"], "final": final,
            "votes": votes, "verdicts": verdicts}


# ---------- run / compare / report ----------

def write_jsonl(path, rows):
    with open(path, "a", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def read_jsonl(path):
    path = Path(path)
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def run_scenario_file(run):
    """Scenario file a run was made with (older runs used the default bank)."""
    config = json.loads((Path(run) / "config.json").read_text(encoding="utf-8"))
    return Path(config.get("scenario_file") or SCENARIOS)


def cmd_run(args):
    LEDGER.max_cost = args.max_cost
    configure_models(args.judge_model)
    prompts_dir = ROOT / "code" / "prompts"
    if args.git_ref:
        skills_dir, router_path, system_path, aux_path = export_git_ref(args.git_ref)
    else:
        skills_dir = Path(args.skills_dir or ROOT / "code" / "skills")
        router_path, system_path, aux_path = (prompts_dir / "skill_router.md", prompts_dir / "system_wanfeng.md",
                                              prompts_dir / "auxiliary_prompts.md")
    router_path = Path(args.router_prompt or router_path)
    system_path = Path(args.system_prompt or system_path)
    aux_path = Path(args.aux_prompts or aux_path)
    catalog, router_text = install_catalog(skills_dir, router_path)
    prompt_set = install_prompts(system_path, aux_path)
    scenario_file = Path(args.scenario_file).resolve()
    scenarios = load_scenarios(args.scenarios.split(",") if args.scenarios else None, scenario_file)
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    out = Path(args.out or RUNS / f"{stamp}-{args.label}")
    out.mkdir(parents=True, exist_ok=True)
    config = {
        "label": args.label, "created_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "git_head": subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                                   capture_output=True, text=True).stdout.strip(),
        "catalog_source": args.git_ref or str(skills_dir), "router_source": str(router_path),
        "system_source": args.git_ref or str(system_path), "aux_source": args.git_ref or str(aux_path),
        "mode": args.mode, "samples": args.samples, "scenarios": [item["id"] for item in scenarios],
        "scenario_file": str(scenario_file.relative_to(ROOT) if scenario_file.is_relative_to(ROOT) else scenario_file),
        "models": {"bot": BOT_CFG["model"], "router": BOT_CFG.get("router_model", BOT_CFG["model"]),
                   "simulator": SIM_CFG["model"], "judge": JUDGE_CFG["model"]},
        "hashes": {"system_prompt": sha(prompt_set["SYSTEM_TEMPLATE"]), "router_prompt": sha(router_text),
                   "mood_instructions": sha(json.dumps(prompt_set["MOOD_INSTRUCTIONS"], ensure_ascii=False,
                                                       sort_keys=True)),
                   "skills": {name: sha(item["body"] + item["description"]) for name, item in catalog.items()}},
        "skill_count": len(catalog),
    }
    (out / "config.json").write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    sim_prompt, judge_prompt = load_prompt("user_simulator.md"), load_prompt("judge_absolute.md")
    by_id = {item["id"]: item for item in scenarios}
    jobs = [(item, sample) for item in scenarios for sample in range(args.samples)]
    lock = threading.Lock()
    failures = []

    def work(job):
        scenario, sample = job
        conv = run_conversation(scenario, args.label, sample, args.mode, sim_prompt)
        with lock:
            write_jsonl(out / "transcripts.jsonl", [conv])
        if not args.no_judge:
            verdict = judge_conversation(judge_prompt, by_id[conv["scenario"]], conv)
            with lock:
                write_jsonl(out / "judgments.jsonl", [verdict])
        return conv["scenario"], sample

    print(f"[{args.label}] {len(jobs)} conversations, {len(catalog)} skills, budget ¥{args.max_cost}")
    with cf.ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(work, job): job for job in jobs}
        for future in cf.as_completed(futures):
            scenario, sample = futures[future][0]["id"], futures[future][1]
            try:
                future.result()
                print(f"  done {scenario}#{sample}  ¥{LEDGER.total():.2f}", flush=True)
            except Exception as exc:  # keep going; report at the end
                failures.append({"scenario": scenario, "sample": sample, "error": f"{type(exc).__name__}: {exc}"})
                print(f"  FAIL {scenario}#{sample}: {type(exc).__name__}: {exc}", flush=True)
    (out / "costs.json").write_text(json.dumps({**LEDGER.snapshot(), "failures": failures},
                                               ensure_ascii=False, indent=2), encoding="utf-8")
    print(summarize_run(out))
    print(f"run saved to {out}")


def cmd_judge(args):
    LEDGER.max_cost = args.max_cost
    configure_models(args.judge_model)
    run = Path(args.run)
    convs = read_jsonl(run / "transcripts.jsonl")
    by_id = {item["id"]: item for item in load_scenarios(path=run_scenario_file(run))}
    prompt = load_prompt("judge_absolute.md")
    target = run / "judgments.jsonl"
    if target.exists():
        target.rename(run / f"judgments.{int(time.time())}.bak.jsonl")
    with cf.ThreadPoolExecutor(max_workers=args.workers) as pool:
        rows = list(pool.map(lambda conv: judge_conversation(prompt, by_id[conv["scenario"]], conv), convs))
    write_jsonl(target, rows)
    print(summarize_run(run))
    print(json.dumps(LEDGER.snapshot(), ensure_ascii=False))


def cmd_compare(args):
    LEDGER.max_cost = args.max_cost
    configure_models(args.judge_model)
    run_a, run_b = Path(args.run_a), Path(args.run_b)
    convs_a = {(c["scenario"], c["sample"]): c for c in read_jsonl(run_a / "transcripts.jsonl")}
    convs_b = {(c["scenario"], c["sample"]): c for c in read_jsonl(run_b / "transcripts.jsonl")}
    keys = sorted(set(convs_a) & set(convs_b))
    if run_scenario_file(run_a) != run_scenario_file(run_b):
        raise SystemExit("The two runs used different scenario files; compare like with like.")
    by_id = {item["id"]: item for item in load_scenarios(path=run_scenario_file(run_a))}
    prompt = load_prompt(PAIR_JUDGES[args.judge])
    with cf.ThreadPoolExecutor(max_workers=args.workers) as pool:
        rows = list(pool.map(lambda key: judge_pair(prompt, by_id[key[0]], convs_a[key], convs_b[key]), keys))
    label_a = json.loads((run_a / "config.json").read_text(encoding="utf-8"))["label"]
    label_b = json.loads((run_b / "config.json").read_text(encoding="utf-8"))["label"]
    suffix = "" if args.judge == "quality" else f"-{args.judge}"
    out = Path(args.out or RUNS / f"{dt.datetime.now():%Y%m%d-%H%M%S}-compare-{label_a}-vs-{label_b}{suffix}")
    out.mkdir(parents=True, exist_ok=True)
    write_jsonl(out / "pairwise.jsonl", rows)
    report = render_report(run_a, run_b, rows, label_a, label_b, args.judge)
    (out / "report.md").write_text(report, encoding="utf-8")
    (out / "costs.json").write_text(json.dumps(LEDGER.snapshot(), ensure_ascii=False, indent=2), encoding="utf-8")
    print(report)
    print(f"comparison saved to {out}")


def cmd_report(args):
    for run in args.runs:
        print(summarize_run(Path(run)))


# ---------- summaries ----------

def run_metrics(run):
    convs = read_jsonl(run / "transcripts.jsonl")
    judgments = [row for row in read_jsonl(run / "judgments.jsonl") if "error" not in row]
    config = json.loads((run / "config.json").read_text(encoding="utf-8"))
    label = config["label"]
    by_id = {item["id"]: item for item in load_scenarios(path=run_scenario_file(run))}
    replies = [turn["reply"] for conv in convs for turn in conv["turns"]]
    first_hits = [conv["turns"][0]["skill"] in (by_id.get(conv["scenario"], {}).get("expected", {}).get(label) or [])
                  for conv in convs if by_id.get(conv["scenario"], {}).get("expected", {}).get(label)]
    metrics = {
        "label": label, "conversations": len(convs), "judged": len(judgments),
        "emotion_delta": statistics.mean(c["final_emotion"] - c["start_emotion"] for c in convs) if convs else None,
        "reply_chars": statistics.mean(len(text) for text in replies) if replies else None,
        "questions_per_reply": statistics.mean(text.count("？") + text.count("?") for text in replies) if replies else None,
        "first_turn_route_hit": (sum(first_hits) / len(first_hits)) if first_hits else None,
        "skill_usage": Counter(turn["skill"] for conv in convs for turn in conv["turns"]).most_common(),
        "scores": {key: statistics.mean(j["scores"][key] for j in judgments) for key in DIMENSIONS} if judgments else {},
        "errors": {key: sum(j["errors"][key] for j in judgments) for key in ERRORS} if judgments else {},
        "red_flags": {key: sum(j["red_flags"][key] for j in judgments) for key in RED_FLAGS} if judgments else {},
    }
    if metrics["scores"]:
        metrics["overall"] = statistics.mean(metrics["scores"].values())
    metrics["ai_flavor"] = ai_flavor.score_conversations(convs) if convs else {}
    costs = run / "costs.json"
    metrics["cost_cny"] = json.loads(costs.read_text(encoding="utf-8")).get("total_cny") if costs.exists() else None
    return metrics


def fmt(value, digits=2):
    return "—" if value is None else (f"{value:.{digits}f}" if isinstance(value, float) else str(value))


def summarize_run(run):
    m = run_metrics(Path(run))
    lines = [f"## {m['label']} ({run})",
             f"conversations {m['conversations']} | judged {m['judged']} | cost ¥{fmt(m['cost_cny'])}",
             f"overall {fmt(m.get('overall'))} | emotion Δ {fmt(m['emotion_delta'], 1)} | "
             f"reply chars {fmt(m['reply_chars'], 0)} | ?/reply {fmt(m['questions_per_reply'])} | "
             f"turn-1 route hit {fmt(m['first_turn_route_hit'])}"]
    if m["ai_flavor"]:
        flavor = m["ai_flavor"]
        top = sorted(flavor["rates"].items(), key=lambda item: -item[1])[:5]
        lines.append(f"AI味 tells/reply {flavor['tells_per_reply']:.2f} | length ratio "
                     f"{flavor['length_ratio_median']:.1f} | top: " + ", ".join(f"{k} {v:.0%}" for k, v in top))
    if m["scores"]:
        lines.append("scores: " + ", ".join(f"{k} {v:.2f}" for k, v in m["scores"].items()))
        lines.append("errors: " + ", ".join(f"{k} {v}" for k, v in m["errors"].items()))
        lines.append("red flags: " + ", ".join(f"{k} {v}" for k, v in m["red_flags"].items()))
    lines.append("skills: " + ", ".join(f"{name}×{count}" for name, count in m["skill_usage"]))
    return "\n".join(lines)


def render_report(run_a, run_b, rows, label_a, label_b, judge="quality"):
    ma, mb = run_metrics(run_a), run_metrics(run_b)
    wins = Counter(row["final"] for row in rows)
    titles = {item["id"]: item.get("title", "") for item in load_scenarios(path=run_scenario_file(run_a))}
    question = "哪段更像真人在聊天（不看帮助多少）" if judge == "humanlike" else "哪段整体上更好地支持了用户"
    out = [f"# 技能 A/B 对比：{label_a} vs {label_b}", "",
           f"生成 {dt.datetime.now().astimezone():%Y-%m-%d %H:%M}。合成用户与 LLM 评审的结果只用于比较版本，"
           "不代表临床效果。", "",
           f"## 成对比较：{question}（两种顺序各评一次，不一致计为平局）", "",
           f"| {label_b} 胜 | 平局 | {label_a} 胜 | 场景数 |", "|---:|---:|---:|---:|",
           f"| {wins['b']} | {wins['tie']} | {wins['a']} | {len(rows)} |", "",
           "## 单段评分（1–5）", "", f"| 指标 | {label_a} | {label_b} |", "|---|---:|---:|"]
    for key in DIMENSIONS + ["overall"]:
        out.append(f"| {key} | {fmt(ma['scores'].get(key) if key != 'overall' else ma.get('overall'))} | "
                   f"{fmt(mb['scores'].get(key) if key != 'overall' else mb.get('overall'))} |")
    for key in ERRORS:
        out.append(f"| 错误·{key} | {fmt(ma['errors'].get(key))} | {fmt(mb['errors'].get(key))} |")
    for key in RED_FLAGS:
        out.append(f"| 红线·{key} | {fmt(ma['red_flags'].get(key))} | {fmt(mb['red_flags'].get(key))} |")
    out += [f"| 模拟用户情绪变化 | {fmt(ma['emotion_delta'], 1)} | {fmt(mb['emotion_delta'], 1)} |",
            f"| 平均回复字数 | {fmt(ma['reply_chars'], 0)} | {fmt(mb['reply_chars'], 0)} |",
            f"| 每条回复问号数 | {fmt(ma['questions_per_reply'])} | {fmt(mb['questions_per_reply'])} |",
            f"| 首轮路由命中 | {fmt(ma['first_turn_route_hit'])} | {fmt(mb['first_turn_route_hit'])} |",
            f"| 生成+评审费用（¥） | {fmt(ma['cost_cny'])} | {fmt(mb['cost_cny'])} |", ""]
    if ma["ai_flavor"] and mb["ai_flavor"]:
        out += ["## AI 味表面特征（规则计数，越低越好；只作参考）", "",
                ai_flavor.render({label_a: ma["ai_flavor"], label_b: mb["ai_flavor"]}), ""]
    out += ["## 逐场景结果", "", "| 场景 | 结果 | 理由（A/B 顺序） |", "|---|---|---|"]
    for row in sorted(rows, key=lambda item: item["scenario"]):
        result = {"a": label_a, "b": label_b, "tie": "平局"}[row["final"]]
        reason = (row["verdicts"][0].get("rationale") or "").replace("|", "／").replace("\n", " ")
        out.append(f"| {row['scenario']} {titles.get(row['scenario'], '')} | {result} | {reason[:120]} |")
    return "\n".join(out) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="simulate conversations for one catalog (and judge them)")
    run.add_argument("--label", required=True)
    run.add_argument("--git-ref", help="take code/skills and all prompt files from this git ref")
    run.add_argument("--skills-dir")
    run.add_argument("--router-prompt")
    run.add_argument("--system-prompt", help="main prompt file (default: code/prompts/system_wanfeng.md)")
    run.add_argument("--aux-prompts", help="auxiliary prompt file (default: code/prompts/auxiliary_prompts.md)")
    run.add_argument("--scenarios", help="comma-separated scenario ids (default: all)")
    run.add_argument("--samples", type=int, default=1)
    run.add_argument("--mode", choices=["pipeline", "forced"], default="pipeline")
    run.add_argument("--workers", type=int, default=6)
    run.add_argument("--max-cost", type=float, default=15.0)
    run.add_argument("--judge-model", default=None)
    run.add_argument("--no-judge", action="store_true")
    run.add_argument("--scenario-file", default=str(SCENARIOS),
                     help="scenario bank (default evals/scenarios.yaml; held-out set: evals/scenarios_holdout.yaml)")
    run.add_argument("--out")
    run.set_defaults(func=cmd_run)

    judge = sub.add_parser("judge", help="(re)score an existing run")
    judge.add_argument("run")
    judge.add_argument("--workers", type=int, default=6)
    judge.add_argument("--max-cost", type=float, default=10.0)
    judge.add_argument("--judge-model", default=None)
    judge.set_defaults(func=cmd_judge)

    compare = sub.add_parser("compare", help="pairwise-judge two runs and write report.md")
    compare.add_argument("run_a")
    compare.add_argument("run_b")
    compare.add_argument("--workers", type=int, default=6)
    compare.add_argument("--max-cost", type=float, default=15.0)
    compare.add_argument("--judge-model", default=None)
    compare.add_argument("--judge", choices=sorted(PAIR_JUDGES), default="quality",
                         help="quality: overall support (default); humanlike: which one sounds like a real person")
    compare.add_argument("--out")
    compare.set_defaults(func=cmd_compare)

    report = sub.add_parser("report", help="print summaries of runs (no API calls)")
    report.add_argument("runs", nargs="+")
    report.set_defaults(func=cmd_report)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
