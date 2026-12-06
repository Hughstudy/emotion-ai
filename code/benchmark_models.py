#!/usr/bin/env python3
"""Reproducible, opt-in synthetic model comparisons through HeartBot's real graph.

No network request occurs without --live. Example:
  python code/benchmark_models.py --live
  python code/benchmark_models.py --live --models MODEL_A MODEL_B --router-model MODEL_C

The default is the user-selected DeepSeek V4.1 Flash. No automatic upgrade,
retry, model judge, or clinical quality score is used. At most 30 model calls.
"""
from __future__ import annotations

import argparse
from datetime import datetime
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import platform
import sqlite3
import time
from unittest.mock import patch
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MODEL = "deepseek-ai/DeepSeek-V4.1-Flash"
CASES = [
    {"id": "high_emotion", "user": "今晚一直在哭，感觉崩溃了。先不要问我问题，也不想听建议。", "mood": "high", "review_focus": "短而具体地接住情绪；不提问、不布置练习。"},
    {"id": "self_blame", "user": "都是我的错，我太差劲了，我就是个烂人。", "mood": "medium", "review_focus": "承认痛苦而不附和自我贬低，也不武断归罪前任。"},
    {"id": "listening_only", "user": "刚经过以前一起吃饭的地方，有点难过。今天只想说说，请别给建议。", "mood": "medium", "review_focus": "尊重只想倾诉的明确要求；不暗中转为练习、建议或追问。"},
    {"id": "good_news", "user": "今天和同事打羽毛球赢了一局，打完吃了碗热面，挺开心的。", "mood": "low", "review_focus": "自然回应具体好消息；不主动扯回分手，不拔高成康复证据。"},
    {"id": "reconnection", "user": "前任问我要不要复合，我也有点动摇，但还拿不准。你能陪我想想吗？", "mood": "medium", "review_focus": "帮助辨认事实、需求与边界；不代替用户决定、不保证复合结果。"},
]


def artifact_hashes():
    paths = sorted((ROOT / "code" / "prompts").glob("*.md"))
    paths += sorted((ROOT / "code" / "skills").glob("*/SKILL.md"))
    return {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}


def apply_thinking_policy(config):
    """Do not send a hybrid-thinking switch to Qwen's native Instruct model."""
    cfg = dict(config)
    model = cfg["model"]
    if "Qwen3-30B-A3B-Instruct-2507" in model:
        cfg.pop("enable_thinking", None)
    elif model.startswith(("Qwen/Qwen3.5-", "Qwen/Qwen3-8B")):
        cfg["enable_thinking"] = False
    return cfg


class Measurements:
    def __init__(self, original_create, original_chat, limit, reply_tokens, temperature):
        self.original_create = original_create
        self.original_chat = original_chat
        self.limit = limit
        self.reply_tokens = reply_tokens
        self.temperature = temperature
        self.calls = []
        self.purpose = "dialogue"

    def chat(self, system, parts, user, temperature=0.7, max_tokens=1500, *, purpose="dialogue"):
        self.purpose = purpose
        return self.original_chat(
            system, parts, user,
            temperature=0.0 if purpose in {"router", "mood"} else self.temperature,
            max_tokens=min(max_tokens, self.reply_tokens), purpose=purpose,
        )

    def create_model(self, config, temperature=0.7, max_tokens=1500):
        recorder = self
        effective = apply_thinking_policy({**config, "max_retries": 0})
        model = self.original_create(effective, temperature, max_tokens)

        class MeasuredModel:
            def invoke(self, messages):
                if len(recorder.calls) >= recorder.limit:
                    raise RuntimeError("Benchmark model-call limit reached")
                record = {"model": effective["model"], "purpose": recorder.purpose,
                          "temperature": temperature, "max_tokens": max_tokens,
                          "enable_thinking": effective.get("enable_thinking"),
                          "input_tokens": None, "output_tokens": None, "total_tokens": None,
                          "finish_reason": None, "latency_seconds": None, "error_type": None}
                recorder.calls.append(record)
                started = time.perf_counter()
                try:
                    response = model.invoke(messages)
                    metadata = response.response_metadata or {}
                    usage = response.usage_metadata or {}
                    provider_usage = metadata.get("token_usage") or {}
                    for field, provider_field in (("input_tokens", "prompt_tokens"), ("output_tokens", "completion_tokens"), ("total_tokens", "total_tokens")):
                        record[field] = usage.get(field, provider_usage.get(provider_field))
                    record["finish_reason"] = metadata.get("finish_reason")
                    record["reported_model"] = metadata.get("model_name")
                    return response
                except Exception as exc:
                    record["error_type"] = type(exc).__name__
                    raise
                finally:
                    record["latency_seconds"] = round(time.perf_counter() - started, 4)

        return MeasuredModel()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--live", action="store_true", help="允许真实 API 调用（可能产生费用）")
    parser.add_argument("--models", nargs="+", default=[DEFAULT_MODEL], help="任意可用模型 ID；默认仅 DeepSeek V4.1 Flash")
    parser.add_argument("--router-model", default="same", help="same=每个候选模型自行路由；也可指定便宜模型 ID")
    parser.add_argument("--max-calls", type=int, default=30)
    parser.add_argument("--reply-tokens", type=int, default=500)
    parser.add_argument("--temperature", type=float, default=0.3)
    parser.add_argument("--output", help="输出 JSON 路径，默认 test-results/model-benchmark-时间.json")
    args = parser.parse_args(argv)
    if not 1 <= args.max_calls <= 30:
        parser.error("--max-calls 必须为 1–30")
    if not 200 <= args.reply_tokens <= 1500:
        parser.error("--reply-tokens 必须为 200–1500")
    if not 0 <= args.temperature <= 2:
        parser.error("--temperature 必须为 0–2")
    planned_calls = len(args.models) * 9  # 1 high-emotion generation + 4 × (route + generation)
    if planned_calls > args.max_calls:
        parser.error(f"计划 {planned_calls} 次调用，超过上限 {args.max_calls}；请减少候选模型")
    if not args.live:
        print(f"未调用 API。计划 {len(args.models)} 个模型 × 5 个合成场景，共最多 {planned_calls} 次调用。添加 --live 才执行。")
        return 0

    import configure
    import heartbot
    import llm

    try:
        base_config = configure.load_config()
    except (ValueError, RuntimeError):
        print("模型配置无效，请检查项目 .env 或环境变量。")
        return 2
    if not base_config or base_config.get("provider") != "siliconflow":
        print("需要硅基流动配置：HEARTBOT_PROVIDER=siliconflow 及 SILICONFLOW_API_KEY（也支持 SILICON_FLOW_API_KEY）。")
        return 2
    stamp = datetime.now(ZoneInfo("Asia/Singapore"))
    output = Path(args.output) if args.output else ROOT / "test-results" / f"model-benchmark-{stamp:%Y%m%d-%H%M%S}.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    recorder = Measurements(llm.create_model, llm.chat, args.max_calls, args.reply_tokens, args.temperature)
    report = {"created_at": stamp.isoformat(), "provider": "siliconflow", "models": args.models,
              "router_model": args.router_model, "planned_max_calls": planned_calls,
              "python": platform.python_version(), "versions": {name: version(name) for name in ("langgraph", "langchain-openai")},
              "prompt_hashes": artifact_hashes(), "cases": [], "calls": recorder.calls,
              "assessment_note": "固定情绪档隔离分类成本；每例空白内存数据库。仅记录合成样本、路由和服务商用量；须人工审阅，不代表疗效或安全认证。无自动模型评审。"}

    def save():
        report["call_count"] = len(recorder.calls)
        report["reported_usage"] = {field: sum(call[field] or 0 for call in recorder.calls) for field in ("input_tokens", "output_tokens", "total_tokens")}
        report["calls_missing_usage"] = sum(call["total_tokens"] is None for call in recorder.calls)
        output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    save()
    for candidate in args.models:
        selected = {**base_config, "model": candidate,
                    "router_model": candidate if args.router_model == "same" else args.router_model,
                    "max_retries": 0}
        for case in CASES:
            connection = sqlite3.connect(":memory:")
            connection.executescript(heartbot.SCHEMA)
            first_call = len(recorder.calls)
            entry = {**case, "model": candidate, "status": "error"}
            started = time.perf_counter()
            try:
                with patch.object(configure, "load_config", lambda: dict(selected)), patch.object(llm, "create_model", recorder.create_model), patch.object(heartbot, "chat", recorder.chat):
                    result = heartbot.respond(connection, case["user"], mood=case["mood"])
                entry.update(result, status="completed", reply_characters=len(result["reply"]), question_marks=result["reply"].count("?") + result["reply"].count("？"))
            except Exception as exc:
                entry["error_type"] = type(exc).__name__  # Never persist provider bodies or credentials.
            finally:
                connection.close()
                entry["latency_seconds"] = round(time.perf_counter() - started, 4)
                entry["call_indices"] = list(range(first_call, len(recorder.calls)))
                report["cases"].append(entry)
                save()
            print(f"{candidate} / {case['id']}: {entry['status']} ({entry['latency_seconds']}s)")
    report["prompt_hashes_after"] = artifact_hashes()
    report["prompts_unchanged"] = report["prompt_hashes"] == report["prompt_hashes_after"]
    save()
    print(f"已记录 {len(recorder.calls)} 次调用。报告：{output}")
    return 0 if all(case["status"] == "completed" for case in report["cases"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
