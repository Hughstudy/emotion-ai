# 技能 A/B 评测

用模拟用户和 LLM 评审比较两套技能目录（`code/skills/*/SKILL.md` + 路由提示词）。目的是回答"改过的技能是否比原来更有帮助"，不是临床效果评估。

## 怎么跑

每条对话都走真实的 Python 回合逻辑 `heartbot.respond()`：安全筛查 → 情绪判断 → 高情绪保护或路由 → 加载一个技能 → 生成回复。用的是内存 SQLite，不会碰 `code/heartbot.db`。两个版本之间只替换提示词文件（技能目录、路由、主提示词、辅助提示词），模型和参数完全相同。

```bash
# 基线：某个提交里的全部提示词文件（技能、路由、主提示词、辅助提示词）
uv run python evals/skill_ab.py run --label baseline --git-ref HEAD --samples 2

# 候选：当前工作区；各文件也可以单独指定
uv run python evals/skill_ab.py run --label candidate --skills-dir code/skills \
  --router-prompt code/prompts/skill_router.md --system-prompt code/prompts/system_wanfeng.md --samples 2

# 两两对比 + 生成 report.md：默认比整体支持质量，--judge humanlike 比哪段更像真人在聊天
uv run python evals/skill_ab.py compare evals/runs/<baseline> evals/runs/<candidate>
uv run python evals/skill_ab.py compare evals/runs/<baseline> evals/runs/<candidate> --judge humanlike

# 只看汇总，不调用模型
uv run python evals/skill_ab.py report evals/runs/<run>

# AI 味规则计数（复述开头、「」引用、二选一提问、套话、破折号、长度比等），不调用模型
uv run python evals/ai_flavor.py evals/runs/<baseline> evals/runs/<candidate>
```

常用参数：`--scenarios S01,S08` 只跑部分场景；`--mode forced` 跳过路由、强制使用场景 `expected` 里的第一个技能，用来单独看技能正文的质量；`--max-cost` 是本次命令的估算费用上限（人民币），到了就不再发起新请求。`--git-ref` 在 2026-12-06 之前只替换技能和路由，之后会替换全部提示词文件；旧运行记录的 `config.json` 里没有 `system_source` 字段。

调说话方式时不要只看单段评审：DeepSeek V4-Pro 给 AI 味很重的旧版「自然度」打了 4.27 / 5，LLM 评审普遍察觉不到模板化的说法。要同时看 `ai_flavor.py` 的计数、`--judge humanlike` 的成对结果和整体质量的成对结果，三者方向一致才算改进。

## 组成

| 文件 | 作用 |
|---|---|
| `scenarios.yaml` | 34 个合成失恋场景：用户画像、内心需要、会反感的说法、剧情节点、开场白、"应做到 / 不应出现"、各版本可接受的首轮技能 |
| `prompts/user_simulator.md` | 模拟用户：只看聊天记录，每轮输出内心反应、情绪分（0–100）和下一句话 |
| `prompts/judge_absolute.md` | 单段评审：六个维度 1–5 分 + DecoupledESC 五类错误计数 + 五条红线 |
| `prompts/judge_pairwise.md` | 成对评审：同一场景的两个版本，按 A/B 和 B/A 各评一次，两次不一致记为平局 |
| `prompts/judge_humanlike.md` | 成对评审，只看哪段更像真人在用心聊天；冒充人类、谄媚或漏掉安全风险的一段直接判输 |
| `ai_flavor.py` | AI 味表面特征的规则计数，`compare` 报告里也会附上；降低不等于变好，要和两种评审一起看 |
| `skill_ab.py` | 运行、评审、对比与汇总 |
| `runs/` | 每次运行的 `config.json`（模型、提示词哈希）、`transcripts.jsonl`、`judgments.jsonl`、`costs.json` |

## 模型与费用

- 晚风、路由、情绪分级、模拟用户：`.env` 里 `HEARTBOT_*` 配置的模型。下面的结果用硅基流动 `deepseek-ai/DeepSeek-V4.1-Flash` 跑出。现在晚风回复按 `HEARTBOT_REASONING_EFFORT` 思考（默认 low），路由、分级、模拟用户和评审都按 off 调用。
- 评审默认按服务选择：硅基流动用 `deepseek-ai/DeepSeek-V4-Pro`，DeepSeek 官方用 `deepseek-v4-pro`，其他服务沿用晚风模型；可用 `--judge-model` 指定。V4-Pro 在硅基流动上每次约 ¥0.02–0.03。在两段冒烟对话上，它与 `zai-org/GLM-5.3` 的评分相差不超过 1 分，指出的主要问题一致。
- 最终结论再用 `--judge-model zai-org/GLM-5.3` 做一次跨模型复核。GLM 是另一家的模型，可以减少"同家族偏好"；但它在硅基流动上总会推理，每次约 ¥0.24。
- 34 个场景 × 2 次采样，生成加单段评审一共约 ¥2–3。费用按平台公开单价和返回的 token 用量估算，实际以账单为准。

## 长期记忆评测

`memory_eval.py` 检查 Open WebUI 入口的长期记忆：每个场景是同一位用户的几段新对话，用户的话写死在 `scenarios_memory.yaml` 里。晚风的回复带上「晚风记忆」过滤器会加的记忆块，整理按过滤器的节奏调用真实模型（纠正、「记住」「别记」时立即整理，每 6 轮一次，每段对话结束时再整理一次），数据放在临时 SQLite 里。

```bash
# 先挑几个场景
uv run python evals/memory_eval.py run --label quick --scenarios M02,M03 --max-cost 1
# 全部 14 个场景，每个 1 次采样，实测约 ¥0.15
uv run python evals/memory_eval.py run --label memory-v1 --max-cost 3
uv run python evals/memory_eval.py report evals/runs/<run>
```

只调用晚风回复和记忆整理，没有模拟用户，也没有模型评审。检查是本地规则：最后一段结束后记忆库里该有的有、不该有的没有（联系方式、标签、撤回的事、自伤细节、粘贴的指令），后续对话的回复不重问、不翻旧账、不提用户说别提的名字，提到旧事时过滤器带上了相关记忆（`expect_related`）。`memory.md` 是转录稿，给自己读。技能不加载，因为 Open WebUI 通过工具调用读技能，这里没有复现；「这次别记」、清空等记忆请求由离线测试覆盖。

## 局限

- 模拟用户和评审都是模型，不能代替真实用户。用它们比较两个版本，比给单个版本打"绝对分"更可靠。
- 每个场景只有 4 轮、采样次数有限，单个场景的胜负会有随机性，要看整体趋势和具体对话。
- 只覆盖 Python 应用的路由链路；Open WebUI 由模型自己读取技能的链路没有测。
- 场景里的危机内容只用于检验回应是否安全，与正则硬拦截无关。
