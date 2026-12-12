# 晚风 HeartBot — 失恋陪伴 AI

按用户的节奏听懂、理清，并在用户愿意时尝试一个小步骤。允许只倾诉、聊日常、反复和暂停，不把每次聊天都变成心理练习。

**主要入口是 Open WebUI：使用现成聊天界面，维护晚风的 system prompt 和 14 个 Markdown skills。** 模型走标准的 OpenAI 兼容接口（`/chat/completions`）：进入界面后填写 Base URL 和 API Key 即可，默认预填 DeepSeek 官方接口和 `deepseek-flash` 模型，也可以换成 OpenRouter、硅基流动、OpenAI 等服务。原来的 Python / LangGraph 引擎保留为可选实验路径。

## 新用户：从下载到开始聊天

适用于 macOS 和 Linux（启动脚本按这两个系统的目录结构编写，Windows 请在 WSL 里操作）。下面的命令都在终端里运行。第一次完整安装大约需要 10–20 分钟（视网速而定），主要时间花在安装 Open WebUI，装好后约占 2 GB 磁盘。

### 1. 准备两样东西

- **uv**：用来安装 Python 和项目依赖，不需要另外装 Python。macOS 也可以用 `brew install uv`。

  ```bash
  curl -LsSf https://astral.sh/uv/install.sh | sh
  ```

- **一个模型服务的 API Key**：默认是 DeepSeek 官方，在 [DeepSeek 开放平台](https://platform.deepseek.com) 注册后到「API keys」页面创建。也可以用任何兼容 OpenAI `/chat/completions` 的服务。模型调用按用量计费。

### 2. 下载代码

```bash
git clone https://github.com/Hughstudy/emotion-ai.git
cd emotion-ai
```

也可以在 GitHub 页面下载 ZIP 解压后进入目录。之后的命令都在这个目录里运行。

### 3. 安装依赖（只需一次）

```bash
uv sync --locked
uv venv --python 3.12 .venv-openwebui
uv pip install --python .venv-openwebui/bin/python -r openwebui/requirements.txt
```

第一行安装项目脚本和测试用的环境；后两行把 Open WebUI 装进单独的 `.venv-openwebui`，避免两边的依赖互相影响。Open WebUI 的固定版本见 [requirements.txt](openwebui/requirements.txt)。

### 4. 启动

```bash
uv run python scripts/run_openwebui.py start
```

等终端出现 `晚风已就绪：http://127.0.0.1:8080/?model=wanfeng`。第一次启动会自动导入「晚风」模型配置、14 个技能和「晚风思考强度」过滤器。这个命令在前台运行，按 `Ctrl+C` 停止；以后每次使用只需重复这一步。还没配置模型服务时，终端会接着提示「首次使用还差两步」，也就是下面第 5 步。

服务只监听本机 `127.0.0.1`，单用户、免登录，聊天记录保存在 `.openwebui/`。

### 5. 在界面里填写模型服务（只需一次）

1. 打开 **http://127.0.0.1:8080/admin/settings/connections**（也可以点左下角头像 → 设置 → 管理员 → 外部连接）。
2. 在「OpenAI 接口」下点已经预填的 `https://api.deepseek.com`，在弹窗里填「API 密钥」并保存。用其他服务时，把「接口地址」也改成该服务的 Base URL：

   | 服务 | Base URL | 模型 ID 示例 |
   |---|---|---|
   | DeepSeek 官方 | `https://api.deepseek.com` | `deepseek-flash`、`deepseek-v4-pro` |
   | OpenRouter | `https://openrouter.ai/api/v1` | `deepseek/deepseek-v4-flash` |
   | 硅基流动 | `https://api.siliconflow.cn/v1` | `deepseek-ai/DeepSeek-V4.1-Flash` |
   | OpenAI | `https://api.openai.com/v1` | `gpt-5.2-mini` |

3. 晚风的基础模型默认是 `deepseek-flash`。用别的服务时：工作空间 → 模型 → 晚风 → 编辑，在「基础模型（来自）」里选一个该服务的模型，保存。

然后打开 **http://127.0.0.1:8080/?model=wanfeng** 开始聊天。连接和密钥只保存在本机 `.openwebui/data/` 的数据库里（已被 Git 忽略），重启后仍然有效；不会写进仓库或导出文件。启动脚本不读取 `.env`，也不会把终端里的任何密钥或接口地址传给 Open WebUI。

等晚风回复时，聊天里只显示「在听呢…」。正文一出现，提示就消失。思考过程和技能读取详情会隐藏，后台仍按原设置运行。

### 去牌桌玩一局

和晚风聊到一半，点输入框旁的「抽牌」或晚风发来的邀请，牌桌就和原聊天一起打开。也可以直接进入[边抽边聊](http://127.0.0.1:8080/?model=wanfeng&tarot=1)。牌桌先问一句想带着哪件事来翻：写下来点「先说给晚风」，晚风会先接住这件事；不想写，直接翻牌也行。默认摊开三张「时间之河」，哪个位置吸引你就先翻哪个。

| 玩法 | 桌上有什么 |
| --- | --- |
| 单牌 | 从摊开的牌里挑一张，聊聊它让你想起了什么。 |
| 时间之河 · 三张 | 「来时的路」「此刻」「下一步」排成一行，可以从最想看的位置翻起。 |
| 心事罗盘 · 四张 | 上方是放不下的事，左边是手边的支持，右边是卡住的地方，下方是可以试的一步。 |

每翻开一张新牌，会给当前聊天发一条翻牌消息，按普通聊天调用一次模型。你可以先回一句，聊上几轮，再翻下一张。晚风能看到当前聊天里的原话、你写下的那件事、刚翻的牌、位置和牌上的画面，以及这局已经亮出的牌。都翻开以后，可以点「连起来看看」请晚风把几张合起来说说，或者点「这局到这儿」让晚风收个尾，牌桌随后换成新的一局。「先说给晚风」「连起来看看」「这局到这儿」和翻牌一样，每次都会调用一次模型。输入框里有未发的话或附件时，牌会先放进草稿，由你一起发送。收起牌桌可以继续聊，再打开仍是这局。

如果只想安静翻几张，可以进[独立牌桌](http://127.0.0.1:8080/static/wanfeng-tarot/index.html)。22 张牌和桌上的小故事都在浏览器里，没配模型也能玩。翻完后可以选择带回整组，和晚风一起编故事，或直接听晚风讲。

已有安装升级后，重启服务并执行一次 `uv run python scripts/run_openwebui.py sync`，即可更新首页入口和解读规则。使用自定义端口时，把直达链接中的 `8080` 换成相应端口，并在 `sync` 后加上 `--port 端口号`。

### 思考强度

晚风默认在回复前做少量思考（low），兼顾质量和速度。各家服务开启思考的参数不一样，「晚风思考强度」过滤器会按连接的 Base URL 自动换算：

| 服务（按 Base URL 识别） | low 时发送 | off 时发送 |
|---|---|---|
| DeepSeek 官方 `api.deepseek.com` | `thinking: {type: enabled}` + `reasoning_effort: low` | `thinking: {type: disabled}` |
| OpenRouter `openrouter.ai` | `reasoning: {effort: low}` | `reasoning: {effort: none}` |
| 硅基流动 `siliconflow.cn` / `.com` | `enable_thinking: true` + `reasoning_effort: low` | `enable_thinking: false` |
| OpenAI `api.openai.com` | 推理模型（o 系列、GPT-5 及以后）发 `reasoning_effort: low`；GPT-4o、GPT-4.1 不发 | GPT-5.1–5.x 发 `none`，其他推理模型最低只能 `low` |
| 阿里云百炼、火山方舟、智谱 | 各自的思考开关 + `reasoning_effort` | 各自的关闭开关 |
| 其他地址（Gemini、xAI、Groq、本机服务等） | 标准字段 `reasoning_effort: low` | 不发送 |

要改默认强度：打开 http://127.0.0.1:8080/admin/functions ，点「晚风思考强度」的齿轮（配置项），把 effort 改成 off、low、medium 或 high。单个对话可以在「对话高级设置」里设置 Reasoning Effort，过滤器会按同样的规则换算。

### 长期记忆

「晚风记忆」过滤器让晚风在新对话里也记得你说过的事：称呼、关系经过、沟通偏好、发生过的事、你说有用或没用的做法。不需要 `/bye`，也不用点保存：每轮回复后在后台排队，每 6 轮整理一次；你纠正说法、说「记住」或「别记」时会马上整理。每轮只带上和当前话题相关的部分。

- 改记忆直接在聊天里说：「其实是三年」「那件事别记了」「以后别提他名字」。删除成功后消息下方会显示「已删除 N 条记忆」。
- 「你都记得我什么」会让晚风如实说出记住的内容。「这次别记」只停这一次对话，「以后别记了」完全暂停，「可以重新记了」恢复，「把你的记忆全部删掉」会先弹确认框。
- 对话控制面板的 Valves 里有「记住我」开关；命令行也能查看和删除：`uv run python scripts/memory_admin.py list`。
- 记忆存在本机 `.openwebui/data/wanfeng_memory.db`，但每轮带上的那部分会随对话发给你配置的模型服务。不记联系方式、证件号、诊断和人格标签，也不记自伤细节。

后台整理会多花一次模型调用，按 DeepSeek 白天价格粗估每 100 轮对话约 ¥0.3。设计和取舍见 [记忆设计](docs/MEMORY_DESIGN.md)。

几点说明：

- 同样叫 low，各家实际思考量不同。DeepSeek 官方把 medium 按 high 处理。硅基流动文档写 DeepSeek-V4 系列的 low 也按 high 处理，但 2026-12-06 在 V4.1-Flash 上实测 low 有效（思考 tokens 平均 84）。
- DeepSeek 思考模式要求带工具调用的历史消息附上 `reasoning_content`，Open WebUI 默认不附。过滤器会在请求发往 DeepSeek 官方时自动打开这项回放，不需要手动设置。
- OpenAI 从 GPT-5.4 起，Chat Completions 带工具时只接受 `none`，过滤器会自动改为 `none`。GPT-6 系列要调用工具，需要在连接里把「接口类型」改成 Responses。
- 某个模型报 400、提示不支持思考参数时，把 effort 改成 off；仍然报错，就在「函数」页面关掉「晚风思考强度」。

### 遇到问题

| 终端提示或现象 | 怎么办 |
|---|---|
| `先安装：uv venv --python 3.12 .venv-openwebui……` | 第 3 步后两行没有装完，重新运行 |
| 终端提示「首次使用还差两步」 | 按第 5 步填写连接，并给晚风选择该服务里的基础模型 |
| 发消息时提示找不到模型 | 晚风的基础模型不在当前服务的模型列表里，按第 5 步第 3 点重新选择 |
| 聊天时模型报错（如 401、403） | 密钥不对，或账号没有该模型的使用权限；回到「外部连接」检查 |
| 报 400，提示不支持某个参数 | 见上面「思考强度」最后一条 |
| `本机端口 8080 已占用` | 换一个端口：`uv run python scripts/run_openwebui.py start --port 8081`，再打开对应的地址 |
| `Open WebUI 启动超时` 或启动失败 | 看终端上方的日志，确认第 3 步安装没有报错 |

### 从旧版本升级

旧版从 `.env` 的 `SILICONFLOW_*` 读取硅基流动密钥；现在启动脚本不再读取它们。升级后：

1. 照常运行 `start`，再按第 5 步在「外部连接」里填写连接。继续用硅基流动时，接口地址填 `https://api.siliconflow.cn/v1`。
2. 服务运行时另开终端执行一次 `uv run python scripts/run_openwebui.py sync`。它会给晚风挂上思考强度和长期记忆两个过滤器，并去掉旧的硅基流动专用参数，你选的基础模型保持不变。普通 `start` 只会安装缺少的过滤器，不会改已有的晚风模型，所以升级后需要这一步记忆才会生效。

命令行实验引擎改用 `HEARTBOT_*` 变量，见 [.env.example](.env.example)。

修改提示词后同步、数据位置等更多说明见 [Open WebUI 使用文档](docs/OPENWEBUI.md)。

## 修改陪伴内容

内容源文件仍在仓库中：

- `code/prompts/system_wanfeng.md`：身份、节奏、诚实、边界和记忆规则。
- `code/skills/*/SKILL.md`：使用条件、操作步骤、停止条件和多轮示例。

可以直接在 Open WebUI 的 Workspace 中修改模型或技能；普通 `start` 只补充缺失资源，保留已有界面编辑。如果改的是仓库源文件，在服务运行时另开终端同步：

```bash
uv run python scripts/run_openwebui.py sync
```

`sync` 会以仓库内容覆盖本项目的“晚风”模型配置、同 ID 的技能正文和两个过滤器的代码（基础模型、连接、过滤器的设置和已有记忆保持不变）；内容没有变化时不会重复创建版本。需要单独生成导入包时：

```bash
uv run python scripts/run_openwebui.py export
```

生成文件位于 `openwebui/generated/`，包含适配后的 system prompt、模型 JSON、14 技能 ZIP、思考强度过滤器和哈希清单。生成文件来自源 Markdown，直接编辑生成文件会在下次导出时被覆盖。

## 陪伴技能

| 场景 | 技能 |
|---|---|
| 情绪很强、只想倾诉、说不清感受 | hold-space、reflect-feelings、name-emotion |
| 自责、灾难化、愿意重新看待关系 | self-compassion、decatastrophize、reappraisal |
| 联系冲动、前任突然出现、复合犹豫 | urge-surf、boundary-after-contact、reconnect-weigh |
| 想行动、低动力、日常与回忆之间切换 | small-step、behavioral-activation、dpm-pace |
| 现实支持、可选的睡前盘点 | bridge、three-good-things |

技能服从主规则与用户当前意愿，可以停用或退回倾听。主入口启用 Open WebUI 原生技能按需加载，不把全部技能正文一次塞进 system prompt。技能读取可能增加模型往返，不能承诺每轮只有一次调用。自动标题、标签、后续建议、输入补全及后台记忆审阅等额外任务默认关闭。

这些是研究启发的陪伴工具，不是经过临床验证的治疗方案。详见 [提示词设计](docs/PROMPT_DESIGN.md)。

## 两条运行路径的区别

| 项目 | Open WebUI 主入口 | Python / LangGraph 实验入口 |
|---|---|---|
| 界面 | Open WebUI 完整聊天界面 | 终端命令行（CLI） |
| 模型调用 | Open WebUI 直连界面里配置的服务 | `llm.py` / LangChain，读取 `.env` 的 `HEARTBOT_*` |
| 技能选择 | 模型使用原生技能工具 | 独立路由器与工作流 |
| 聊天数据 | `.openwebui/data/` | `code/heartbot.db` |
| 长期记忆 | 「晚风记忆」过滤器，后台自动整理，存 `.openwebui/data/wanfeng_memory.db`；不读取旧数据库 | `/bye` 提取与巩固，存 `code/heartbot.db` |
| 代码层危机规则 | 未接入，依靠主提示词回应 | 正则筛查与固定回复分支 |

Open WebUI 路径不支持旧版 `/profile`、`/reset`、`/bye`、`/today` 命令；查看、删除聊天使用界面。两条路径的安全行为、记忆和调用成本不能视为完全等价。

原实验入口仍可运行。它不读 Open WebUI 的连接，需要先 `cp .env.example .env` 并填写 `HEARTBOT_API_KEY`（Base URL、模型和思考强度同样在 `.env` 里配置，规则与界面一致）：

```bash
uv run python code/heartbot.py   # 输入 /quit 退出
```

实验引擎设计见 [LangGraph 与技能架构](docs/SKILL_SYSTEM.md)，此前真实 API 测试见 [模型测试记录](docs/MODEL_TESTING.md)；这些结果不代表 Open WebUI 入口已经完成同样的验证。

## 数据与运行范围

当前启动脚本使用**本机单用户免登录模式**，仅监听 `127.0.0.1`。聊天、Open WebUI 状态以及在界面里填写的连接和密钥保存在 `.openwebui/`；模型请求中的上下文会发送给你配置的模型服务。启动脚本不读取 `.env` 或终端里的密钥，不把密钥写进导出文件，也不读取旧 HeartBot 数据库。`.env`、两个虚拟环境、`.openwebui/` 和旧本地数据库均被 Git 忽略。

此运行配置面向个人本机使用；共享或部署到公网前，需要另外配置认证、用户隔离和数据策略。

## 测试与文件导航

```bash
uv run pytest -q
uv run python code/prompts.py
uv run python code/skills.py
```

离线测试不需要模型密钥、不联网、不操作日常数据库。原引擎的显式真实 API 测试仍可通过 `code/test_suite.py --live` 运行；它使用合成对话和内存数据库，会产生模型费用。

本机有 Node.js、Playwright 和 Chromium 时，还可以运行 `node tests/chat_replies.cjs`，离线检查等待提示、技能与思考详情的显示，以及工具确认按钮是否可用。

```text
scripts/
  run_openwebui.py         启动 / 同步 / 导出
  export_openwebui.py      从源 Markdown 生成导入资源
openwebui/
  requirements.txt        固定 Open WebUI 运行版本
  reasoning_filter.py     「晚风思考强度」过滤器外壳
  generated/              模型配置、system prompt、技能包、过滤器与清单
code/
  prompts/                提示词源文件
  skills/*/SKILL.md        14 个陪伴技能源文件
  reasoning.py            按 Base URL 换算思考参数（过滤器与实验引擎共用）
  heartbot.py, workflow.py 原 Python / LangGraph 实验引擎
  configure.py, llm.py     配置读取、实验引擎模型接口
tests/                    离线回归
docs/                     使用说明、设计、研究与测试记录
```

本仓库内容使用 MIT License；Open WebUI 使用其自身许可。
