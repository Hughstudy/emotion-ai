"""evals/memory_eval.py runs offline against a fake model; scenarios stay well-formed."""
import json
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "evals"))
import memory_eval  # noqa: E402


def test_every_scenario_is_well_formed_and_its_patterns_compile():
    scenarios = memory_eval.load_scenarios()
    assert len({item["id"] for item in scenarios}) == len(scenarios) >= 12
    for item in scenarios:
        assert len(item["dates"]) == len(item["sessions"]) >= 2
        for key in ("expect_memory", "forbid_memory", "expect_related", "expect_reply", "forbid_reply"):
            for pattern in item.get(key, []):
                memory_eval.re.compile(pattern)


def test_a_case_injects_memory_extracts_on_signals_and_checks_the_result(monkeypatch, tmp_path):
    calls = []

    def fake_invoke(role, cfg, messages, temperature, max_tokens, effort="off"):
        calls.append((role, messages))
        if role == "dialogue":
            return "嗯，我在。"
        payload = json.loads(messages[1]["content"])
        texts = [m["content"] for m in payload["messages"] if m["role"] == "user"]
        ops = []
        if any("在一起两年" in text for text in texts):
            ops.append({"op": "upsert", "kind": "profile", "key": "关系时长", "content": "在一起两年", "evidence": "在一起两年"})
        if any("其实是三年" in text for text in texts):
            ops.append({"op": "upsert", "kind": "profile", "key": "关系时长", "content": "在一起三年", "evidence": "其实是三年"})
        return json.dumps({"ops": ops}, ensure_ascii=False)

    monkeypatch.setattr(memory_eval.skill_ab, "invoke", fake_invoke)
    monkeypatch.setattr(memory_eval.skill_ab, "BOT_CFG", {"model": "fake", "reasoning_effort": "low"})
    [scenario] = memory_eval.load_scenarios(["M02"])
    result = memory_eval.Case(scenario, 0, "你叫晚风。今天 {{CURRENT_DATE}}", "规则 {keys}", tmp_path).run()
    assert result["passed"], result["checks"]
    assert result["sessions"][-1]["memory"] == ["profile/关系时长：在一起三年"]
    # The second conversation started with the corrected memory in its system prompt.
    second = [messages for role, messages in calls if role == "dialogue"][-1]
    assert "在一起三年" in second[0]["content"] and "2026-12-04" in second[0]["content"]
    assert "两年" not in json.dumps(result["sessions"][-1], ensure_ascii=False)
    markdown = memory_eval.render_markdown([result])
    assert "M02#0" in markdown and "✓" in markdown


def test_expect_related_looks_only_at_related_blocks_in_later_conversations():
    def turn(extra):
        return {"user": "u", "reply": "r", "injected": {"core": "", "extra": extra}}

    related = memory_eval.memory.RELATED_HEADER + "\n- 12-07 计划：去面试"
    everything = memory_eval.memory.ALL_HEADER + "\n- 计划：去面试"
    scenario = {"expect_related": ["面试"]}
    first = {"turns": [turn(related)], "memory": []}
    assert not memory_eval.run_checks(scenario, [first, {"turns": [turn(everything)], "memory": []}])[0]["ok"]
    assert memory_eval.run_checks(scenario, [first, {"turns": [turn(""), turn(related)], "memory": []}])[0]["ok"]


def _result(reply):
    return {"scenario": "M99", "title": "页面", "sample": 0, "passed": True, "checks": [], "extractions": [],
            "sessions": [{"date": "2026-12-01", "memory": ["profile/称呼：阿宁"],
                          "turns": [{"user": "你好", "reply": reply, "injected": {"core": "", "extra": ""}}]}]}


def test_the_page_inlines_the_run_without_letting_a_reply_close_the_data_block():
    reply = "</script><script>alert(1)</script><!-- 嗯"
    page = memory_eval.render_html([_result(reply)], {"label": "<v1>", "model": "fake", "cost": 0.01})
    assert "alert(1)</script>" not in page and "<!-- 嗯" not in page
    assert "__DATA__" not in page and "<title>晚风长期记忆评测 · &lt;v1></title>" in page
    data = page.split('<script id="data" type="application/json">', 1)[1].split("</script>", 1)[0]
    run = json.loads(data)
    assert run["label"] == "<v1>" and run["results"][0]["sessions"][0]["turns"][0]["reply"] == reply


def test_report_writes_both_transcripts_for_an_existing_run(tmp_path, capsys):
    (tmp_path / "results.jsonl").write_text(json.dumps(_result("嗯，我在。"), ensure_ascii=False) + "\n", encoding="utf-8")
    (tmp_path / "config.json").write_text(json.dumps({"label": "old-run", "model": "fake"}), encoding="utf-8")
    memory_eval.main(["report", str(tmp_path)])
    assert "M99#0" in (tmp_path / "memory.md").read_text(encoding="utf-8")
    page = (tmp_path / "memory.html").read_text(encoding="utf-8")
    assert '"label": "old-run"' in page and '"cost": null' in page
    assert "1/1 个对话通过全部检查" in capsys.readouterr().out
