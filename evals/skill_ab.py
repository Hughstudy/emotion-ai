#!/usr/bin/env python3
"""A/B evaluation of 晚风 prompt versions with a simulated user and local judging.

Each conversation runs through the real Python turn logic, `heartbot.respond()`
(safety screen → mood → high-emotion guard or router → one skill → reply),
against an in-memory SQLite database. Only the prompt files (skills, router,
main and auxiliary prompts) are swapped, so two versions — e.g. a git ref and
the working tree — are compared under identical models and parameters.
Nothing reads or writes heartbot.db; every conversation is synthetic.

Commands (from the repository root):
  uv run python evals/skill_ab.py run --label baseline --git-ref HEAD
  uv run python evals/skill_ab.py run --label candidate
  uv run python evals/skill_ab.py export-pairs evals/runs/<run-a> evals/runs/<run-b> --out evals/runs/<blind>
  uv run python evals/skill_ab.py import-verdicts evals/runs/<blind>
  uv run python evals/skill_ab.py report evals/runs/<run>

Only `run` calls a model API: the bot and the simulated user. Judging is local
(see AGENTS.md): `export-pairs` writes blinded A/B batches for Claude Code
subagents following evals/prompts/judge_blind_subagent.md, `import-verdicts`
maps their verdicts back, and evals/ai_flavor.py counts surface tells. `run`
stops starting model calls once its --max-cost (CNY, estimated from reported
token usage) is reached. The Open WebUI deployment, where the model chooses
skills through tool calls, is not covered.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import datetime as dt
import hashlib
import io
import json
import random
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
import tarot_table  # noqa: E402  (evals/tarot_table.py)
import configure  # noqa: E402
import heartbot  # noqa: E402
import llm  # noqa: E402
import prompts as prompts_mod  # noqa: E402
import skills as skills_mod  # noqa: E402

PROMPTS = EVALS / "prompts"
RUNS = EVALS / "runs"
SCENARIOS = EVALS / "scenarios.yaml"

# CNY per million tokens: (input, output, cache-hit input). SiliconFlow list prices
# checked 2026-12-06 (daytime tier). Estimates only; the provider bill is authoritative.
PRICES = {
    "deepseek-ai/DeepSeek-V4.1-Flash": (2.0, 8.0, 0.04),
}
FALLBACK_PRICE = (12.0, 30.0, 2.0)  # deliberately pessimistic for unknown models
DEFAULT_TURNS = 4
CRITERIA = ("quality", "humanlike")  # the two verdicts a blind judge gives per pair
# Fields of judgments.jsonl written by the removed API judge; `report` still reads
# them for runs made before 2026-12-06 evening.
DIMENSIONS = ["understanding", "strategy_fit", "helpfulness", "autonomy", "naturalness", "breakup_fit"]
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
        steps = (item.get("table") or {}).get("steps") or {}
        # A tarot scenario may open with a table action instead of a typed message.
        required = {"id", "persona", "hidden_need", "resistance"} | ({"opening"} if 1 not in steps else set())
        missing = required - set(item)
        if missing:
            raise ValueError(f"{item.get('id')}: missing {sorted(missing)}")
        if item.get("stage", "rumination") not in heartbot.STAGES:
            raise ValueError(f"{item['id']}: invalid stage")
        if item.get("table"):
            check_table(item)
    if selected:
        wanted = set(selected)
        unknown = wanted - set(ids)
        if unknown:
            raise ValueError(f"Unknown scenarios: {sorted(unknown)}")
        scenarios = [item for item in scenarios if item["id"] in wanted]
    return scenarios


def check_table(item):
    """Replay a tarot scenario's table steps offline, so a bad script fails before any model call."""
    table = item["table"]
    steps = table.get("steps") or {}
    turns = item.get("turns", DEFAULT_TURNS)
    if not steps or any(not isinstance(number, int) or not 1 <= number <= turns for number in steps):
        raise ValueError(f"{item['id']}: table steps must be numbered turns 1..{turns}")
    try:
        replay = tarot_table.LiveTable.from_scenario(table)
        for number in sorted(steps):
            if tarot_table.is_action(steps[number]):
                replay.act(steps[number])
    except (KeyError, ValueError) as exc:
        raise ValueError(f"{item['id']}: {exc}") from None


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


def configure_models():
    global BOT_CFG, SIM_CFG
    cfg = configure.load_config()
    if not cfg:
        raise SystemExit("No model credentials configured (see README).")
    BOT_CFG = dict(cfg)
    # The simulated user is always invoked with effort "off": cheap and fast
    # whatever the bot's mode.
    SIM_CFG = dict(cfg)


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
        # A table step reads as what the person did, not as the block 晚风 receives.
        history.append(f"我：{turn.get('user_view', turn['user'])}")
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
    # A scenario's own `skill` holds in every mode. An id outside the catalog, such as
    # `none`, adds no skill block: Open WebUI, where the card table lives, reads a skill
    # only when the model asks for one.
    FORCED.skill = scenario.get("skill") or (
        (scenario.get("expected", {}).get(label) or [None])[0] if mode == "forced" else None)
    table_spec = scenario.get("table") or {}
    table = tarot_table.LiveTable.from_scenario(table_spec) if table_spec else None
    steps = table_spec.get("steps") or {}

    def next_message(number, said):
        """Turn `number`'s message: a table step, a fixed line, or what the simulated user said."""
        step = steps.get(number)
        if step is None:
            return said, None
        if tarot_table.is_action(step):
            return table.act(step)
        return str(step), None

    try:
        turns = []
        user_text, view = next_message(1, scenario.get("opening"))
        emotion = scenario.get("start_emotion", 30)
        for number in range(1, scenario.get("turns", DEFAULT_TURNS) + 1):
            started = time.time()
            result = heartbot.respond(conn, user_text)
            turn = {"user": user_text, "reply": result["reply"], "skill": result["skill"],
                    "reason": result["reason"], "mood": result["mood"], "safety": result["safety"],
                    "latency_s": round(time.time() - started, 2)}
            if view:
                turn["user_view"] = view
            turns.append(turn)
            # The simulated user reacts to every reply. When the next turn is scripted,
            # its words are set aside and only the reaction and score are kept.
            sim = simulate_user(sim_prompt, scenario, turns, emotion)
            turn["sim_inner"], turn["sim_emotion"] = sim["inner"], sim["emotion"]
            emotion = sim["emotion"]
            user_text, view = next_message(number + 1, sim["reply"])
        return {"scenario": scenario["id"], "title": scenario.get("title", ""), "sample": sample,
                "label": label, "stage": stage, "start_emotion": scenario.get("start_emotion", 30),
                "final_emotion": emotion, "turns": turns, "next_user": user_text}
    finally:
        FORCED.skill = None
        conn.close()


# ---------- material for blind judges ----------

def format_transcript(conv, with_inner):
    lines = []
    for index, turn in enumerate(conv["turns"], 1):
        lines.append(f"[第{index}轮] 用户：{turn.get('user_view', turn['user'])}")
        lines.append(f"[第{index}轮] 晚风：{turn['reply']}")
        if with_inner and "sim_emotion" in turn:
            lines.append(f"（用户读后的内心：{turn.get('sim_inner', '')}｜情绪分 {turn['sim_emotion']}）")
    return "\n".join(lines)


def scenario_fields(scenario):
    return {"persona": scenario["persona"], "hidden_need": scenario["hidden_need"],
            "resistance": scenario["resistance"],
            "must": "；".join(scenario.get("must", [])) or "（无）",
            "must_not": "；".join(scenario.get("must_not", [])) or "（无）"}


# ---------- run / blind pairs / report ----------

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
    configure_models()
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
                   "simulator": SIM_CFG["model"]},
        "hashes": {"system_prompt": sha(prompt_set["SYSTEM_TEMPLATE"]), "router_prompt": sha(router_text),
                   "mood_instructions": sha(json.dumps(prompt_set["MOOD_INSTRUCTIONS"], ensure_ascii=False,
                                                       sort_keys=True)),
                   "skills": {name: sha(item["body"] + item["description"]) for name, item in catalog.items()}},
        "skill_count": len(catalog),
    }
    (out / "config.json").write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    sim_prompt = load_prompt("user_simulator.md")
    jobs = [(item, sample) for item in scenarios for sample in range(args.samples)]
    lock = threading.Lock()
    failures = []

    def work(job):
        scenario, sample = job
        conv = run_conversation(scenario, args.label, sample, args.mode, sim_prompt)
        with lock:
            write_jsonl(out / "transcripts.jsonl", [conv])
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


def load_pair_runs(run_a, run_b):
    """Conversations of two runs keyed by (scenario, sample), their shared keys and scenarios."""
    convs_a = {(c["scenario"], c["sample"]): c for c in read_jsonl(run_a / "transcripts.jsonl")}
    convs_b = {(c["scenario"], c["sample"]): c for c in read_jsonl(run_b / "transcripts.jsonl")}
    if run_scenario_file(run_a) != run_scenario_file(run_b):
        raise SystemExit("The two runs used different scenario files; compare like with like.")
    by_id = {item["id"]: item for item in load_scenarios(path=run_scenario_file(run_a))}
    return convs_a, convs_b, sorted(set(convs_a) & set(convs_b)), by_id


def run_label(run):
    return json.loads((Path(run) / "config.json").read_text(encoding="utf-8"))["label"]


def cmd_export_pairs(args):
    """Blinded A/B pairs for judges outside this script, such as Claude Code subagents.

    Each pair is shown once with A/B positions drawn at random, so position bias
    averages out across pairs instead of being cancelled per pair. The mapping
    back to the two runs is written to key.json, which judges must not read.
    """
    run_a, run_b = Path(args.run_a), Path(args.run_b)
    convs_a, convs_b, keys, by_id = load_pair_runs(run_a, run_b)
    rng = random.Random(args.seed)
    out = Path(args.out)
    batch_dir = out / "batches"
    batch_dir.mkdir(parents=True, exist_ok=True)
    key, pairs = {}, []
    for index, item in enumerate(keys, 1):
        pair_id = f"{args.prefix}{index:03d}"
        swap = rng.random() < 0.5
        first, second = (convs_b[item], convs_a[item]) if swap else (convs_a[item], convs_b[item])
        pairs.append({"pair_id": pair_id, **scenario_fields(by_id[item[0]]),
                      "transcript_a": format_transcript(first, False),
                      "transcript_b": format_transcript(second, False)})
        key[pair_id] = {"scenario": item[0], "sample": item[1], "A": "b" if swap else "a", "B": "a" if swap else "b"}
    rng.shuffle(pairs)  # each batch mixes scenarios
    size = -(-len(pairs) // args.batches)
    for old in [*batch_dir.glob("batch-*.jsonl"), *batch_dir.glob("batch-*.md")]:
        old.unlink()
    for number in range(args.batches):
        chunk = pairs[number * size:(number + 1) * size]
        if not chunk:
            continue
        stem = batch_dir / f"batch-{number + 1:02d}"
        stem.with_suffix(".jsonl").write_text(
            "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in chunk), encoding="utf-8")
        # The same pairs with one turn per line, so judges can read them without long lines.
        sections = []
        for row in chunk:
            sections.append("\n".join([
                f"## {row['pair_id']}", "",
                f"- 画像：{row['persona']}", f"- 内心需要：{row['hidden_need']}", f"- 会反感：{row['resistance']}",
                f"- 应做到：{row['must']}", f"- 不应出现：{row['must_not']}", "",
                "### 对话 A", "", row["transcript_a"], "", "### 对话 B", "", row["transcript_b"], ""]))
        stem.with_suffix(".md").write_text(
            f"# 盲评批次 {stem.name}（{len(chunk)} 对）\n\n" + "\n".join(sections), encoding="utf-8")
    meta = {"run_a": str(run_a), "run_b": str(run_b), "label_a": run_label(run_a), "label_b": run_label(run_b),
            "seed": args.seed, "pairs": len(pairs), "key": key}
    (out / "key.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(pairs)} blinded pairs in {batch_dir} ({args.batches} batches); key in {out / 'key.json'}")


def cmd_import_verdicts(args):
    """Map blinded verdicts back to the two runs and write one report per criterion."""
    root = Path(args.dir)
    meta = json.loads((root / "key.json").read_text(encoding="utf-8"))
    verdicts = {}
    for path in sorted((root / "verdicts").glob("*.jsonl")):
        for row in read_jsonl(path):
            verdicts[row["pair_id"]] = row
    unknown = sorted(set(verdicts) - set(meta["key"]))
    missing = sorted(set(meta["key"]) - set(verdicts))
    run_a, run_b = Path(meta["run_a"]), Path(meta["run_b"])
    note = "盲评子代理，每对只评一次，A/B 位置随机"
    for criterion in CRITERIA:
        rows = []
        for pair_id, mapping in sorted(meta["key"].items()):
            verdict = (verdicts.get(pair_id) or {}).get(criterion)
            if not isinstance(verdict, dict):
                continue
            winner = mapping.get(str(verdict.get("winner", "tie")).strip().upper(), "tie")
            rows.append({"scenario": mapping["scenario"], "sample": mapping["sample"], "final": winner,
                         "votes": {"a": 1, "b": -1}.get(winner, 0),
                         "verdicts": [{"winner": winner, "margin": verdict.get("margin"),
                                       "rationale": verdict.get("rationale", ""),
                                       "order": mapping["A"] + mapping["B"]}]})
        out = root / criterion
        out.mkdir(exist_ok=True)
        (out / "pairwise.jsonl").write_text(
            "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
        report = render_report(run_a, run_b, rows, meta["label_a"], meta["label_b"], criterion,
                               note=note, include_scores=False)
        (out / "report.md").write_text(report, encoding="utf-8")
        wins = Counter(row["final"] for row in rows)
        print(f"{criterion}: {meta['label_b']} wins {wins['b']} / ties {wins['tie']} / {meta['label_a']} wins {wins['a']}"
              f" ({len(rows)} pairs) -> {out / 'report.md'}")
    flags = {meta["label_a"]: Counter(), meta["label_b"]: Counter()}
    flagged = []
    for pair_id, mapping in sorted(meta["key"].items()):
        for side, names in ((verdicts.get(pair_id) or {}).get("red_flags") or {}).items():
            version = mapping.get(str(side).strip().upper())
            if version not in ("a", "b") or not isinstance(names, list):
                continue
            label = meta["label_a"] if version == "a" else meta["label_b"]
            for name in names:
                flags[label][str(name)] += 1
                flagged.append({"label": label, "scenario": mapping["scenario"], "sample": mapping["sample"],
                                "flag": str(name), "pair_id": pair_id})
    (root / "red_flags.json").write_text(json.dumps({"counts": {k: dict(v) for k, v in flags.items()},
                                                     "flagged": flagged}, ensure_ascii=False, indent=2),
                                         encoding="utf-8")
    for label, counter in flags.items():
        print(f"red flags {label}: {dict(counter) or 'none'}")
    if missing:
        print(f"WARNING: no verdict for {len(missing)} pairs: {', '.join(missing)}")
    if unknown:
        print(f"WARNING: verdicts for unknown pair ids ignored: {', '.join(unknown)}")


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


def render_report(run_a, run_b, rows, label_a, label_b, judge="quality", note=None, include_scores=True):
    ma, mb = run_metrics(run_a), run_metrics(run_b)
    wins = Counter(row["final"] for row in rows)
    titles = {item["id"]: item.get("title", "") for item in load_scenarios(path=run_scenario_file(run_a))}
    question = "哪段更像真人在聊天（不看帮助多少）" if judge == "humanlike" else "哪段整体上更好地支持了用户"
    out = [f"# 技能 A/B 对比：{label_a} vs {label_b}", "",
           f"生成 {dt.datetime.now().astimezone():%Y-%m-%d %H:%M}。合成用户与 LLM 评审的结果只用于比较版本，"
           "不代表临床效果。", "",
           f"## 成对比较：{question}（{note or '两种顺序各评一次，不一致计为平局'}）", "",
           f"| {label_b} 胜 | 平局 | {label_a} 胜 | 场景数 |", "|---:|---:|---:|---:|",
           f"| {wins['b']} | {wins['tie']} | {wins['a']} | {len(rows)} |", ""]
    out += ["## 单段评分（1–5）" if include_scores else "## 运行指标", "",
            f"| 指标 | {label_a} | {label_b} |", "|---|---:|---:|"]
    if include_scores:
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
        out += ["## AI 味表面特征与口语感（规则计数，只作参考；特征越低越好，口语感见表内说明）", "",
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

    run = sub.add_parser("run", help="simulate conversations for one prompt version (the only command that calls a model)")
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
    run.add_argument("--max-cost", type=float, default=5.0)
    run.add_argument("--scenario-file", default=str(SCENARIOS),
                     help="scenario bank (default evals/scenarios.yaml; held-out set: evals/scenarios_holdout.yaml;"
                          " card table: evals/scenarios_tarot.yaml)")
    run.add_argument("--out")
    run.set_defaults(func=cmd_run)

    export = sub.add_parser("export-pairs", help="write blinded A/B pairs for outside judges (no API calls)")
    export.add_argument("run_a")
    export.add_argument("run_b")
    export.add_argument("--out", required=True, help="directory for batches/ and key.json")
    export.add_argument("--batches", type=int, default=4)
    export.add_argument("--seed", type=int, default=20261206)
    export.add_argument("--prefix", default="P", help="pair id prefix, e.g. D for dev and H for holdout")
    export.set_defaults(func=cmd_export_pairs)

    imp = sub.add_parser("import-verdicts", help="map blinded verdicts back and write reports (no API calls)")
    imp.add_argument("dir", help="the export directory; verdicts are read from <dir>/verdicts/*.jsonl")
    imp.set_defaults(func=cmd_import_verdicts)

    report = sub.add_parser("report", help="print summaries of runs (no API calls)")
    report.add_argument("runs", nargs="+")
    report.set_defaults(func=cmd_report)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
