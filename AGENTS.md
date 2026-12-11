# AGENTS.md

给在这个仓库里工作的编码代理（Claude Code 等）看的约定。项目介绍见 [README.md](README.md)。

## 评测一律用本地分析

判断回复好坏（评审、打分、版本对比）只用本地分析，不调用付费模型 API：

1. **规则计数**：`uv run python evals/ai_flavor.py evals/runs/<a> evals/runs/<b>`，统计复述开头、「」引用、二选一提问、套话、解释腔、破折号、长度比等，另列语气词、短回复这类口语感指标。免费，但降低不等于变好，口语感也不是越高越好。
2. **Claude Code 盲评子代理**：`evals/skill_ab.py export-pairs` 导出随机打乱 A/B 的批次，每个子代理按 `evals/prompts/judge_blind_subagent.md` 评一个 `batches/batch-NN.md`，写到 `verdicts/`，再用 `import-verdicts` 对回版本。子代理只拿到评审说明和自己的批次：不告诉它哪版是新版、改动想达到什么，不让它读 `key.json`。
3. **自己读转录稿**：看具体哪几轮好、哪几轮坏，比看平均分有用。

不要做的事：
- 不要加回调用 DeepSeek V4-Pro、GLM 等模型的评审，也不要让晚风用的模型给自己打分。2026-12-06 那轮评测里，V4-Pro 评审占了约 69% 的费用，已经删除。
- `code/test_suite.py --live` 的可选模型评审（`code/evaluator.py`）同样是 API 评审，默认关闭，评测时不要打开。

只有生成对话（晚风回复和模拟用户）需要调用模型 API，用 `evals/skill_ab.py run`：
- 跑之前先告诉用户场景数、采样数和预计费用（开发集 35 个场景 × 2 次采样约 ¥1.5），并用 `--max-cost` 设上限。
- 迭代时先挑一部分场景跑；完整的开发集加保留集只在最后确认时跑一次。
- 长期记忆评测 `evals/memory_eval.py run` 同样调用模型（晚风回复和记忆整理，14 个场景 × 1 次采样实测约 ¥0.15），规则相同：先报费用，设 `--max-cost`。
- 塔罗牌桌评测用 `skill_ab.py run --scenario-file evals/scenarios_tarot.yaml`（5 个场景 × 2 次采样预计约 ¥0.3），规则相同。
- 技能文件每轮都从磁盘重新读，评测进程运行期间不要改 `code/skills/`，否则结果会混进两个版本。

## 改提示词

- 源文件是 `code/prompts/*.md` 和 `code/skills/*/SKILL.md`。`openwebui/generated/` 由 `uv run python scripts/export_openwebui.py` 生成，不要手改；Open WebUI 已在运行时用 `uv run python scripts/run_openwebui.py sync` 同步。
- 说话方式的原则和研究依据见 [docs/PROMPT_DESIGN.md](docs/PROMPT_DESIGN.md) 和 [docs/research/reports/去AI味 研究.md](docs/research/reports/去AI味%20研究.md)。
- 技能示例只示范分寸，不要用评测场景（`evals/scenarios*.yaml`）里的情境，否则评测会虚高。
- 改完跑离线测试：`uv run pytest -q`（不联网、不花钱）。
