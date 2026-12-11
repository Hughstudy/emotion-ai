# 提示词 A/B 评测

用模拟用户比较两版提示词（技能、路由、主提示词、辅助提示词），评审在本地完成：规则计数加 Claude Code 盲评子代理，不调用付费评审 API（规则见仓库根目录 [AGENTS.md](../AGENTS.md)）。目的是回答「改过的版本是否更好」，不是临床效果评估。

## 怎么跑

每条对话都走真实的 Python 回合逻辑 `heartbot.respond()`：安全筛查 → 情绪判断 → 高情绪保护或路由 → 加载一个技能 → 生成回复。用的是内存 SQLite，不会碰 `code/heartbot.db`。两个版本之间只替换提示词文件，模型和参数完全相同。

```bash
# 1. 生成对话（唯一调用模型的一步：晚风回复和模拟用户）
uv run python evals/skill_ab.py run --label baseline --git-ref HEAD --samples 2
uv run python evals/skill_ab.py run --label candidate --samples 2

# 2. AI 味规则计数（复述开头、「」引用、二选一提问、套话、解释腔、破折号、长度比等）和口语感（语气词、短反应开头、短回复、分句字数）
uv run python evals/ai_flavor.py evals/runs/<baseline> evals/runs/<candidate>

# 3. 导出盲评批次：每对随机安排 A/B 位置；对照表写在 key.json，评审不能读
uv run python evals/skill_ab.py export-pairs evals/runs/<baseline> evals/runs/<candidate> \
  --out evals/runs/<blind-dir> --batches 5 --prefix D

# 4. 每个 Claude Code 子代理按 prompts/judge_blind_subagent.md 评一个 batches/batch-NN.md，
#    结果写到 verdicts/batch-NN.jsonl；子代理只拿到说明和自己的批次，不告诉它哪版是新版

# 5. 对回版本，生成 quality/ 与 humanlike/ 两份报告和 red_flags.json
uv run python evals/skill_ab.py import-verdicts evals/runs/<blind-dir>

# 只看某次运行的汇总
uv run python evals/skill_ab.py report evals/runs/<run>
```

常用参数：`--scenarios S01,S08` 只跑部分场景；`--mode forced` 跳过路由、强制使用场景 `expected` 里的第一个技能；`--system-prompt`、`--aux-prompts`、`--router-prompt`、`--skills-dir` 单独替换某个文件；`--git-ref` 取某个提交里的全部提示词文件；`--max-cost` 是本次命令的估算费用上限（人民币，默认 ¥5），到了就不再发起新请求。

盲评每对只评一次，A/B 位置随机，位置偏差靠随机化在多对之间抵消。同一个子代理一次读完一对，同时给出 quality（整体支持质量）、humanlike（像不像真人在聊天）两个判断和逐段红线。调说话方式时三者要一起看：规则计数下降不等于变好，像真人和整体质量可能方向相反。

## 组成

| 文件 | 作用 |
|---|---|
| `scenarios.yaml` | 35 个合成失恋场景（开发集）：用户画像、内心需要、会反感的说法、剧情节点、开场白、「应做到 / 不应出现」 |
| `scenarios_holdout.yaml` | 18 个保留场景，调提示词时不看，只用来确认 |
| `scenarios_tarot.yaml` | 5 个塔罗牌桌场景：哪几轮由牌桌动作或固定台词代替模拟用户，见下文「塔罗牌桌评测」 |
| `tarot_table.py` | 按 `openwebui/tarot/tarot.js` 的格式写牌桌消息，牌面画面和牌义从 tarot.js 读取 |
| `prompts/user_simulator.md` | 模拟用户：只看聊天记录，每轮输出内心反应、情绪分（0–100）和下一句话 |
| `prompts/judge_blind_subagent.md` | 盲评子代理的评审说明：quality、humanlike 两个判断和五条红线 |
| `ai_flavor.py` | AI 味表面特征和口语感的规则计数 |
| `skill_ab.py` | 生成对话、导出盲评批次、导入判决、汇总 |
| `runs/` | 每次运行的 `config.json`（模型、提示词哈希）、`transcripts.jsonl`、`costs.json`；盲评目录里有批次、判决和报告。整个目录只留在本机，`.gitignore` 忽略，不进仓库 |

## 模型与费用

- 晚风、路由、情绪分级、模拟用户：`.env` 里 `HEARTBOT_*` 配置的模型，记录里用的是硅基流动 `deepseek-ai/DeepSeek-V4.1-Flash`。晚风回复按 `HEARTBOT_REASONING_EFFORT` 思考（线上默认 low），其余都按 off 调用。
- 开发集 35 个场景 × 2 次采样约 ¥1.5，保留集约 ¥0.8。费用按平台公开单价和返回的 token 用量估算，实际以账单为准。
- 评审不花模型 API 的钱，但会消耗 Claude Code 的用量。

## 长期记忆评测

`memory_eval.py` 检查 Open WebUI 入口的长期记忆：每个场景是同一位用户的几段新对话，用户的话写死在 `scenarios_memory.yaml` 里。晚风的回复带上「晚风记忆」过滤器会加的记忆块，整理按过滤器的节奏调用真实模型（纠正、「记住」「别记」时立即整理，每 6 轮一次，每段对话结束时再整理一次），数据放在临时 SQLite 里。

```bash
# 先挑几个场景
uv run python evals/memory_eval.py run --label quick --scenarios M02,M03 --max-cost 1
# 全部 14 个场景，每个 1 次采样，实测约 ¥0.15
uv run python evals/memory_eval.py run --label memory-v1 --max-cost 3
uv run python evals/memory_eval.py report evals/runs/<run>
```

只调用晚风回复和记忆整理，没有模拟用户，也没有模型评审。检查是本地规则：最后一段结束后记忆库里该有的有、不该有的没有（联系方式、标签、撤回的事、自伤细节、粘贴的指令），后续对话的回复不重问、不翻旧账、不提用户说别提的名字，提到旧事时过滤器带上了相关记忆（`expect_related`）。`memory.md` 是转录稿，给自己读或交给盲评子代理。`memory.html` 是同一份转录的网页版，直接用浏览器打开：每轮晚风回复下面能展开这一轮带上的记忆，每段对话后是记忆库的状态和整理记录，被校验拦下的提议标红。和其他评测一样，运行目录只留在本机（`.gitignore` 忽略 `evals/runs/`）；旧的运行目录用 `report` 补生成网页。技能不加载，因为 Open WebUI 通过工具调用读技能，这里没有复现；「这次别记」、清空等记忆请求由离线测试覆盖。

## 塔罗牌桌评测

`scenarios_tarot.yaml` 检查边抽边聊时晚风还像不像它自己。每个场景写好牌阵、按牌位摆好的牌，以及用户在牌桌上写下的想问的事。`table.steps` 指定哪几轮由牌桌动作代替模拟用户：`ask`（先说给晚风）、`flip <牌位>`、`together`（连起来看看）、`close`（这局到这儿），写别的文字就是用户的固定台词。晚风收到的消息由 `tarot_table.py` 按 tarot.js 的格式拼出来；模拟用户和评审读到的是「在牌桌上翻开了……」这样的描述。脚本轮之前，模拟用户照常读晚风的回复，留下内心反应和情绪分，它想说的话不发出去。场景写了 `skill: none`，不加载技能，接近 Open WebUI 的默认情况。

```bash
# 5 个场景 × 2 次采样，共 70 轮晚风回复，预计约 ¥0.3
uv run python evals/skill_ab.py run --label tarot-v1 --scenario-file evals/scenarios_tarot.yaml --samples 2 --max-cost 0.8
uv run python evals/ai_flavor.py evals/runs/<run>
```

这条链路走 Python 引擎：每轮先过危机词筛查和情绪分级，对话历史只带最近 16 条，没有 Open WebUI 追加的说明，也没有记忆过滤器。牌桌轮的 AI 味计数要回到转录稿看：「」引用多半是在说牌位名，开头复述的也可能是牌面上的字。

## 历史记录

2026-12-06 晚之前，评审由硅基流动上的 DeepSeek V4-Pro 完成（单段评分 + 正反两种顺序的成对评审），占当天评测费用的约 69%，之后已删除。那些运行目录里的 `judgments.jsonl` 和 `*-compare-*` / `cmp-*` 目录保留作记录，`report` 仍能读出旧的单段评分。[RESULTS.md](RESULTS.md) 记录的是更早一轮技能 A/B 的结果。

## 局限

- 模拟用户和评审都是模型，不能代替真实用户。Claude 当评审也有自己的偏好（有研究发现也偏爱「不是 X，而是 Y」），最终结论最好再自己盲看一部分。
- 每个场景只有 4 轮、采样次数有限，单个场景的胜负会有随机性，要看整体趋势和具体对话。
- 只覆盖 Python 应用的路由链路；Open WebUI 由模型自己读取技能的链路没有测。
- 场景里的危机内容只用于检验回应是否安全。Python 链路还有一层正则硬拦截（`code/heartbot.py` 的 `CRISIS_PATTERNS`）；「想他，烦死了」「笑死」这类日常夸张说法以前会被误判为危机，已经修正，回归用例见 `tests/test_crisis_patterns.py`。
