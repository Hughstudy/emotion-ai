# Open WebUI 主入口

本入口把“晚风”作为 Open WebUI 中的一个模型配置：现成聊天界面管理会话，主提示词规定陪伴行为，Markdown skills 提供按需读取的方法，模型推理交给你在界面里配置的 OpenAI 兼容服务。启动脚本只配置本机实例并导入资源，不转发每轮对话，也不调用原来的 LangGraph 引擎。

## 安装与启动

在仓库根目录运行：

```bash
uv sync --locked
uv venv --python 3.12 .venv-openwebui
uv pip install --python .venv-openwebui/bin/python -r openwebui/requirements.txt
uv run python scripts/run_openwebui.py start
```

`openwebui/requirements.txt` 固定 `open-webui==0.13.5`。Open WebUI 安装在 `.venv-openwebui/`，项目启动脚本和离线测试使用 `.venv/`；不要将两者安装到同一个环境。首次安装需要下载依赖。

启动完成后，终端会显示：

```text
晚风已就绪：http://127.0.0.1:8080/?model=wanfeng
```

打开该地址，选择“晚风”开始聊天。启动命令在前台运行；按 `Ctrl+C` 停止。默认端口被占用时可以换一个端口：

```bash
uv run python scripts/run_openwebui.py start --port 8081
```

其他命令操作同一个实例时，需要使用相同的 `--port`。脚本不会接管其他已经占用该端口的服务。

## 回复前的提示

晚风回复前只显示「在听呢…」，三个点轻轻明暗交替。正文开始、停止生成或出错时，提示会消失。开启系统的「减少动态效果」后，三个点会静止显示。

新消息和历史消息都按每条回复的模型来判断。晚风的思考过程、耗时和技能读取详情在聊天里隐藏，记忆操作结果、错误提示和需要确认的操作仍会显示。其他模型沿用 Open WebUI 的显示方式。

[`chat-replies.js`](../openwebui/tarot/chat-replies.js) 由本项目的启动脚本加载，只改变聊天页的显示。等待提示不会写进消息。原始记录仍供模型回放使用，编辑消息或导出数据时仍可能看到内部详情。升级后重新运行 `start` 并刷新聊天页即可生效。

## 晚风牌桌

点晚风输入框旁的「抽牌」、回复里的「去牌桌玩一局」，或打开[边抽边聊](http://127.0.0.1:8080/?model=wanfeng&tarot=1)，可以同时看到牌桌、聊天记录和输入框。桌面上牌桌在侧边，窄屏放在聊天上方。打开、收起或查看已经翻开的牌都可以继续用同一个聊天输入框。

实时牌桌上的每个动作都对应原生聊天中的一个用户回合：开局写下想问的事并点「先说给晚风」（可以跳过）、每次新翻牌、整组翻开后点「连起来看看」或「这局到这儿」。写下的那件事会跟着这局的每条消息一起发送，翻牌消息另外包含刚翻的牌位、牌上的画面和牌义、本局进度以及已公开的牌位。「这局到这儿」发出后，牌桌回到开局，可以换一件事再翻。聊天里这些消息折叠成一行标签，点开能看到完整内容。晚风按当前分支正常收取对话，包括中途的回复、用户的纠正和打开记忆后可用的相关往事。查看同一张牌不会再次请求模型。已有草稿或附件时，牌会先追加到原输入框；上一轮正在回复时，桌上给出重试入口。每次实际发送按当前模型的普通对话计费。单牌、三张「时间之河」和四张「心事罗盘」共用 22 张大阿卡纳，每组内各张牌互异。刷新页面或换到另一段对话会开新局。

[独立牌桌](http://127.0.0.1:8080/static/wanfeng-tarot/index.html)继续提供本地翻牌和整组故事。用浏览器另开标签时，独立牌桌会根据同源的已保存对话地址显示「带回这段聊天」；从书签、首页或没有来源地址的标签打开，则显示「带进晚风聊天」。

带回整组时，草稿包括牌阵、按位置排列的牌和它们的画面、牌义、桌上的故事、可选的关注牌位，以及「一起读成故事」或「直接听故事」。发送后，由这段聊天当前用的模型接着读。共读可以接一句、改个细节，也可以说「跳过」。开启记忆时，沟通偏好可以影响回应方式。实时牌桌上写下的想问的事，以及草稿前后自己补写的话，可以用来查找相关往事；牌上的画面、牌义、牌位和桌上的故事不参与往事检索。Open WebUI 照常保存聊天，记忆整理会跳过所有带牌桌标记的消息，其中的想问的事也不写进记忆，后续真实自述按原设置处理。

牌桌源文件在 `openwebui/tarot/`。启动器从 `.openwebui/static/` 提供静态资源，借 Open WebUI 自带的 `loader.js` 加载聊天内的抽牌按钮。使用该静态目录的实例执行 `sync` 后，刷新聊天页即可看到更新。从尚未使用该目录的旧版本升级时，先重启服务，再执行 `sync` 更新原有晚风配置。

<details>
<summary>牌背插画的生成记录</summary>

[牌背](../openwebui/tarot/card-back.webp)使用内置 imagegen 生成，随页面以 WebP 格式提供。提示词如下。

> An original illustrated tarot card back for 晚风, portrait 2:3 artwork, edge to edge dark indigo ink. Moonlit wind over water, a pale crescent moon above a small, distant horizon, rippling lines mirrored around a compass star, fine pale gold and ivory woodcut linework, a restrained ornamental frame inset on all sides, warm handprinted paper grain. Spacious, quiet, inviting, legible at playing-card size. Flat print artwork only, no lettering, numbers, or mockup.

</details>

## 模型服务与密钥

连接在 Open WebUI 自己的管理界面里填写：**设置 → 管理员 → 外部连接**（`/admin/settings/connections`）。首次启动时预填一条没有密钥的 `https://api.deepseek.com`，点开后填「API 密钥」即可；用其他服务时把「接口地址」改成它的 Base URL，或另外添加一条连接。

- 启动脚本设置 `ENABLE_PERSISTENT_CONFIG=True`：界面里保存的连接、密钥和其他管理设置写入 `.openwebui/data/` 的数据库，重启后以数据库为准。脚本里的环境变量只在第一次启动时作为默认值。
- 脚本从子进程环境里去掉所有名字以 `KEY`、`TOKEN`、`SECRET`、`PASSWORD`、`BASE_URL` 结尾的变量，以及 `OPENAI_*`、`SILICONFLOW_*`、`HEARTBOT_*` 等前缀的变量。`.zshrc` 里导出的密钥不会被 Open WebUI 当成连接，也不会因此被发送给任何服务。脚本不读取 `.env`。
- 晚风的基础模型默认是 DeepSeek 官方的 `deepseek-flash`（DeepSeek-V4.1-Flash）。换服务后，到 工作空间 → 模型 → 晚风 → 编辑，在「基础模型（来自）」里选择；`start` 和 `sync` 都会保留这个选择。
- 终端里的「首次使用还差两步」提示表示：现有连接里还没有晚风当前的基础模型。

生成的“晚风”模型配置使用：

- `max_tokens: 2048`：推理模型的隐藏思考也计入这个上限，给 low 档留出余量。
- `function_calling: native`
- 不设置 `temperature`：思考模式会忽略它，OpenAI 推理模型会拒绝它。需要时可在模型的「高级参数」里自行添加。
- `filterIds: ["wanfeng_reasoning"]`：挂上下面的思考强度过滤器。

## 思考强度过滤器

各家服务开启思考的字段不同，同一个字段发错地方还可能报 400。仓库生成一个 Open WebUI 过滤器函数 `wanfeng_reasoning`（界面名「晚风思考强度」），按请求实际使用的连接 Base URL 换算参数。映射规则在 [`code/reasoning.py`](../code/reasoning.py)，命令行引擎也用同一份；导出时与 [`openwebui/reasoning_filter.py`](../openwebui/reasoning_filter.py) 合并成单文件 `openwebui/generated/wanfeng_reasoning.py`。

| 服务（按 Base URL 主机识别） | low / medium / high | off |
|---|---|---|
| `api.openai.com` | 推理模型（o 系列、GPT-5 及以后）：`reasoning_effort`；连接为 Responses 接口时用 `reasoning.effort`；GPT-4o、GPT-4.1 和 chat 别名不发 | GPT-5.1–5.x 发 `none`，其他推理模型发最低的 `low` |
| `openrouter.ai` | `reasoning: {effort}` | `reasoning: {effort: "none"}` |
| `api.siliconflow.cn` / `.com` | `enable_thinking: true` + `reasoning_effort`；Instruct 模型不发 | `enable_thinking: false` |
| `api.deepseek.com` | `thinking: {type: "enabled"}` + `reasoning_effort` | `thinking: {type: "disabled"}` |
| 阿里云百炼（`dashscope*.aliyuncs.com`、`*.maas.aliyuncs.com`） | `enable_thinking: true` + `reasoning_effort`；Instruct 模型不发 | `enable_thinking: false` |
| 火山方舟（`*.volces.com`） | `thinking: {type: "enabled"}` + `reasoning_effort` | `thinking: {type: "disabled"}` |
| 智谱（`open.bigmodel.cn`、`api.z.ai`） | 同上；medium 改为 high（GLM-5.3/5.4 只接受 low、high、max） | `thinking: {type: "disabled"}` |
| 其他主机 | 标准字段 `reasoning_effort` | 不发送（没有通用的关闭方式） |

规则依据各家 2026-12-06 的官方文档。每次请求，过滤器先删掉请求里所有与思考有关的字段（`reasoning_effort`、`reasoning`、`enable_thinking`、`thinking`、`thinking_budget`），再写入上表的字段。OpenAI 推理模型在开启思考时不接受 `temperature`、`top_p`，过滤器会一并去掉。

- **默认强度**：`/admin/functions` → 「晚风思考强度」→ 齿轮（配置项）→ `effort`，默认 `low`。`sync` 更新过滤器代码，不改这个设置。
- **单个对话**：在「对话高级设置」里设置 Reasoning Effort，过滤器把 off/low/medium/high（以及 none）按上表换算。其他值（如 `xhigh`）原样发送，留给支持它的服务。
- **DeepSeek 工具调用**：DeepSeek 思考模式要求带工具调用的 assistant 消息附 `reasoning_content`。Open WebUI 0.13.5 只对 Provider 为 llama.cpp 的连接附这个字段，而且技能清单是在所有过滤器钩子之后才以工具调用的形式插入首个请求的。因此请求发往 DeepSeek 官方且开启思考时，过滤器会把本次请求的模型标为 llama.cpp 回放格式，不需要手动改连接的 Provider；它的 `request` 钩子还会给后续工具轮补上空的 `reasoning_content`。
- **OpenAI 带工具**：GPT-5.4 起，Chat Completions 带工具时只接受 `none`，`request` 钩子会自动改为 `none`。GPT-6 系列的工具调用需要 Responses 接口，可在连接的「接口类型」里切换。
- 某个模型报 400、提示不支持思考参数时，先把 `effort` 改成 off；仍然报错，就在「函数」页面关掉过滤器。

## 首次导入与重复启动

每次 `start` 都会先从源文件重新生成导入资源，再启动专用的本机 Open WebUI。服务就绪后，脚本通过本机 API：

1. 创建缺失的 14 个技能。
2. 创建并启用缺失的「晚风思考强度」过滤器。
3. 创建缺失的“晚风”模型配置（默认基础模型 `deepseek-flash`），绑定这些技能和过滤器，启用原生技能读取能力。
4. 如果现有连接里还没有晚风的基础模型，打印首次使用提示。

普通启动**只补缺失资源**。如果同 ID 的模型、技能或过滤器已经存在，启动时保留其内容（包括在界面里关掉的过滤器），因此在界面上调过的提示词不会因为重启被覆盖。

本机实例默认免登录，脚本只会初始化认证关闭的专用实例；它不会登录另一个需要认证的已有 Open WebUI。此模式用于个人本机开发，不是多人部署配置。

## 修改提示词与技能

有两种编辑方式，按需要选择。

**在界面中试改**：进入 Workspace → Models 编辑“晚风”的 system prompt 或参数；进入 Workspace → Skills 编辑技能。普通重启会保留这些修改。界面修改不会自动回写到 Git 仓库。

**以仓库文件为准**：编辑 `code/prompts/system_wanfeng.md` 或 `code/skills/*/SKILL.md`。在服务运行时另开终端执行：

```bash
uv run python scripts/run_openwebui.py sync
# 自定义端口时：
uv run python scripts/run_openwebui.py sync --port 8081
```

`sync` 重新导出文件，并更新同 ID 的“晚风”模型配置、14 个技能和思考强度过滤器（过滤器会重新启用）。它会覆盖项目管理的提示词、参数、技能正文与过滤器代码，但保留晚风的基础模型和过滤器的强度设置；先将想保留的 UI 实验改动合入源 Markdown。无变化的资源保持原样，不重复创建版本；脚本不会清空聊天或删除其他 ID 的资源。模型图片、背景、语音头像及模型控制项未由导入文件指定时，会按 Open WebUI 更新接口的语义保留。

导出生成的 system prompt 会移除旧版 `{profile}`、`{stage}`、`{mood_level}`、`{mood_instruction}` 占位，并将日期转为 Open WebUI 支持的 `{{CURRENT_DATE}}`。导出内容不假定已有旧档案、情绪分类结果或长期记忆。`three-good-things` 的旧 `/today` 触发词改为自然语言请求；源技能文件不因此改变。

## 只生成资源，不启动服务

```bash
uv run python scripts/run_openwebui.py export
# 也可直接调用导出器，指定目标目录：
uv run python scripts/export_openwebui.py --output /tmp/wanfeng-imports
```

生成内容：

| 文件 | 用途 |
|---|---|
| `wanfeng-system.md` | 可粘贴到模型 system prompt 的适配版本 |
| `wanfeng-model.json` | 单个 Open WebUI `ModelForm` 对象，由启动脚本调用 API 导入 |
| `skills.zip` | 14 个 `<skill-id>/SKILL.md` 目录，可在 Workspace → Skills 导入 |
| `wanfeng-tarot.zip` | 聊天页的回复提示、抽牌入口和牌桌资源。启动脚本会安装在专用静态目录，由同一个 Open WebUI 实例提供 |
| `wanfeng_reasoning.py` | 「晚风思考强度」过滤器，单文件，可在「函数」页面导入 |
| `manifest.json` | 来源文件、技能 ID、能力边界、生成文件哈希 |

`wanfeng-model.json` 是单个模型 API 对象，不假定所有版本的界面“导入模型”按钮都接受相同格式。自行配置现有实例时，可复制 `wanfeng-system.md` 到模型编辑器，并通过 Skills 的 ZIP 导入入口导入技能。

生成文件不含模型密钥、用户聊天或数据库内容。相同源文件会生成相同字节，包括 ZIP 内的固定时间戳，便于比较和复现。`skills.zip` 被 Git 忽略，运行 `export` 可重建。

## 原生技能与成本

“晚风”模型开启原生 function calling 和 Builtin Tools 的 skills 类别，启动脚本设置 `ENABLE_SKILL_LAZY_LOADING=True`。因此技能名称和描述可以供模型选择，正文在需要时读取，而不是每次把 14 个完整技能全部加入 system prompt。

原生技能选择与旧 LangGraph 路由器不是同一个机制。模型可能先调用技能工具、再生成回答，或需要进一步读取内容，**不能保证每条用户消息只产生一次模型请求**。主提示词要求每轮至多采用一个适合的技能，已有上下文可复用时不要重复读取；高情绪、结束对话和普通日常不应为了用技能而额外调用。

启动配置设置 `CHAT_RESPONSE_MAX_TOOL_CALL_ITERATIONS=1`：每轮最多执行一批工具调用，随后以 `tool_choice=none` 请求最终答复。正常读取一次技能再回答通常需要两次模型请求。这个限制控制工具循环次数，同批仍可能有多个工具；“至多采用一个技能”另外由主提示词约束。

当前 Open WebUI 的 skills 工具类别同时包含读取与部分创建、修改工具。提示词明确要求陪伴过程中只读技能，不创建或修改；这是模型行为约束，并非权限层的只读隔离。没有把终端或通用代码执行能力加入陪伴流程。

为减少额外请求，启动脚本关闭了自动标题、自动标签、后续问题建议、输入补全、搜索/检索查询生成、后台记忆审阅等任务；还关闭了联网搜索、图像生成、自动化等本项目不使用的功能。服务商按实际输入、输出、缓存及工具往返计费，不能沿用旧引擎的采样结果作为本入口的费用保证。

## 本机数据与旧引擎的边界

`.openwebui/` 保存本入口的本机状态：

```text
.openwebui/
  data/           Open WebUI 数据库、聊天与上传等状态
    wanfeng_memory.db   晚风记忆过滤器的长期记忆（见 MEMORY_DESIGN.md）
  cache/          运行缓存
  secret.key      本实例会话签名密钥
```

该目录与 `.venv-openwebui/`、`.env` 都被 Git 忽略。启动脚本创建专用数据目录，不读取或迁移 `code/heartbot.db`，也不将服务商密钥写入导出资源。连接和密钥只保存在 `data/` 的数据库里。当前请求中的聊天上下文会发送给你配置的模型服务，并不是完全离线推理。`OFFLINE_MODE=True` 用于禁止不需要的本地模型下载，不会阻止已经配置的云 API。

长期记忆由「晚风记忆」过滤器提供，是为这个入口重新实现的，不读取也不迁移 `code/heartbot.db`：inlet 在发给模型前带上核心记忆和与当前消息相关的记忆（只在这次请求里，Open WebUI 存下的仍是用户原话），outlet 在回复后把这一轮排队，每 6 轮或遇到纠正、「记住」「别记」时在后台用晚风的基础模型整理一次，写进 `data/wanfeng_memory.db`。Open WebUI 自带的记忆功能（后台审阅、记忆工具、向量召回）仍然关闭。用户在聊天里纠正、删除、暂停、清空记忆，或者在对话控制面板的 Valves 里关掉「记住我」；命令行管理用 `scripts/memory_admin.py`。设计、校验规则和取舍见 [MEMORY_DESIGN.md](MEMORY_DESIGN.md)。

主入口目前仍没有迁移原 Python 引擎的两项能力：

- 独立情绪分类器和固定技能路由。
- 代码层危机/伤人正则筛查及固定回复分支。

用户在主入口输入旧 CLI 命令时，模型不应声称已查看、清空或巩固数据库；聊天管理使用界面，想盘点小事时直接用自然语言提出。

原引擎仍可在命令行单独运行（自带的轻量网页已移除）：

```bash
uv run python code/heartbot.py
```

它保留自身 SQLite 和 LangGraph 流程，与主入口互不共享记忆。此前的 [模型测试记录](MODEL_TESTING.md) 对应这条实验路径，不是 Open WebUI 的验证结果。

## 常见问题

**找不到 `.venv-openwebui/bin/open-webui`**：先执行本页独立环境的安装命令。`uv sync` 只安装项目脚本依赖，不会安装 Open WebUI。

**终端提示「首次使用还差两步」**：到「外部连接」填写 Base URL 和 API 密钥，再给晚风选一个该服务里的基础模型。密钥填在连接设置里，不要粘贴到聊天框。

**改了源 Markdown，页面里还是旧内容**：普通 `start` 保留已有 UI 内容；在服务运行时执行 `sync`。

**换了服务后晚风报找不到模型**：连接改了，晚风的基础模型还是旧服务的 ID。工作空间 → 模型 → 晚风 → 编辑，重新选择基础模型。连接设置保存后立即生效，重启后仍以数据库里的为准。

**想保留 UI 中试出来的改动**：普通重启不会覆盖，但执行 `sync` 前应将相关内容合入源 Markdown。界面版本历史也可用于比较改动。

## 本机验证记录（2026-12-06，界面连接与思考过滤器）

在独立的临时数据目录里启动 Open WebUI 0.13.5，用一个本机的 OpenAI 兼容模拟服务记录收到的请求（没有调用真实服务商，也没有使用真实密钥）：

- 首次启动创建 14 个技能、过滤器和晚风模型，并打印首次使用提示；在「外部连接」里改接口地址、填测试密钥并保存后，提示消失。
- 重启后连接仍在，资源全部保留（`created=0, updated=0, kept=16`）。
- 发给晚风的请求体为 `model: deepseek-flash`、`max_tokens: 2048`、`reasoning_effort: low`，没有 `temperature`（模拟服务属于「其他主机」）。
- 首个请求本来就带一轮技能清单的工具调用（`list_available_skills`）。临时把过滤器里的 `127.0.0.1` 当作 DeepSeek 后，请求变为 `thinking: {type: enabled}` + `reasoning_effort: low`，且这轮工具调用带上了 `reasoning_content: ""`。修复前同一测试里没有这个字段，按 Open WebUI 更新日志，DeepSeek 会因此报错。

各服务商对真实参数的反应没有逐家实测，依据是官方文档；首次使用某家服务时，留意第一条回复是否报错。当前离线测试 143 项通过。

## 本机验证记录（2026-12-06，旧版：硅基流动环境变量连接）

使用 Open WebUI 0.13.5、硅基流动 `deepseek-ai/DeepSeek-V4.1-Flash`，在实际浏览器里完成以下三轮合成对话：

| 输入场景 | 观察结果 |
|---|---|
| 刷到前任动态，明确要求先听、不建议 | 简短承接，没有开始练习或读取技能 |
| 主动请求缓解发消息的冲动 | 原生 `read_skill` 成功读取 `urge-surf`，随后给出可选择的暂停建议 |
| 拒绝继续练习，转聊晚饭 | 停止练习并顺着日常话题回应，没有追加技能调用 |

三个回答均完成，返回的 `reasoning_tokens` 均为 0；技能轮的用量包含工具前后的模型往返。模型配置绑定了全部 14 个技能。连续执行两次 `sync`，第二次返回 `created=0, updated=0, kept=15`。这些是连通性和少量行为样本，不代表已验证长期陪伴效果或全部安全场景。

加入单批工具调用限制后已重启复测：原会话记录仍可打开，新会话完成技能读取和最终答复；首页显示晚风的陪伴场景提示。当时离线测试为 77 项通过。

## 参考

- [Open WebUI 快速开始](https://docs.openwebui.com/getting-started/quick-start/)
- [OpenAI 兼容连接](https://docs.openwebui.com/getting-started/quick-start/connect-a-provider/starting-with-openai-compatible/)
- [模型配置与 system prompt](https://docs.openwebui.com/features/workspace/models/)
- [Markdown skills 与按需加载](https://docs.openwebui.com/features/workspace/skills/)
