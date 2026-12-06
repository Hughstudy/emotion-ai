# Open WebUI 主入口

本入口把“晚风”作为 Open WebUI 中的一个模型配置：现成聊天界面管理会话，主提示词规定陪伴行为，Markdown skills 提供按需读取的方法，硅基流动负责模型推理。启动脚本只配置本机实例并导入资源，不转发每轮对话，也不调用原来的 LangGraph 引擎。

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

## 服务商与密钥

默认模型是 `deepseek-ai/DeepSeek-V4.1-Flash`，使用硅基流动的 OpenAI 兼容接口：`https://api.siliconflow.cn/v1`。

以下两种命名都支持：

| 推荐名称 | 兼容已有 shell 名称 |
|---|---|
| `SILICONFLOW_API_KEY` | `SILICON_FLOW_API_KEY` |
| `SILICONFLOW_BASE_URL` | `SILICON_FLOW_BASE_URL` |
| `SILICONFLOW_MODEL` | `SILICON_FLOW_MODEL` |

配置读取优先级是进程环境、仓库根目录 `.env`、旧 `code/config.json`；服务商密钥按服务区分，不会把 `OPENAI_API_KEY` 当成硅基流动密钥。

程序不会自动执行 `.zshrc`。已经在 `.zshrc` 中导出变量的用户，从加载过这些变量的终端启动即可。也可以将 `.env.example` 复制为 `.env`，填入本机配置。不要把真实密钥写进 `openwebui/generated/` 或提交到 Git。

Open WebUI 入口要求 `HEARTBOT_PROVIDER=siliconflow`。`SILICONFLOW_ROUTER_MODEL` 与 `HEARTBOT_MAX_RETRIES` 属于旧 Python 引擎设置，不控制这里的原生技能调用。生成的“晚风”模型配置使用：

- `temperature: 0.7`
- `max_tokens: 800`
- `function_calling: native`
- `custom_params.enable_thinking: false`

这些参数可在 Workspace 的模型编辑器中调整。`sync` 会将项目管理的参数恢复为仓库生成值。更换模型时，先修改 `SILICONFLOW_MODEL`，重启服务以刷新连接允许的模型 ID，再执行 `sync` 更新“晚风”的基础模型。其他模型是否支持 `enable_thinking`、原生工具调用等参数，需要单独核实。

## 首次导入与重复启动

每次 `start` 都会先从源文件重新生成导入资源，再启动专用的本机 Open WebUI。服务就绪后，脚本通过本机 API：

1. 创建缺失的 14 个技能。
2. 创建缺失的“晚风”模型配置，基础模型使用当前硅基流动配置。
3. 将这些技能绑定到“晚风”，启用原生技能读取能力。

普通启动**只补缺失资源**。如果同 ID 的模型或技能已经存在，启动时保留其内容，因此在界面上调过的提示词不会因为重启被覆盖。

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

`sync` 重新导出文件，并更新同 ID 的“晚风”模型配置及 14 个技能。它会覆盖项目管理的提示词、参数与技能正文；先将想保留的 UI 实验改动合入源 Markdown。无变化的资源保持原样，不重复创建版本；脚本不会清空聊天或删除其他 ID 的资源。模型图片、背景、语音头像及模型控制项未由导入文件指定时，会按 Open WebUI 更新接口的语义保留。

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
  cache/          运行缓存
  secret.key      本实例会话签名密钥
```

该目录与 `.venv-openwebui/`、`.env` 都被 Git 忽略。启动脚本创建专用数据目录，不读取或迁移 `code/heartbot.db`，也不将服务商密钥写入导出资源；密钥通过子进程环境提供。当前请求中的聊天上下文会发送给硅基流动，并不是完全离线推理。`OFFLINE_MODE=True` 用于禁止不需要的本地模型下载，不会阻止已经配置的云 API。

主入口目前没有迁移原 Python 引擎的三项能力：

- SQLite 用户档案、事件记忆及 `/bye` 巩固。
- 独立情绪分类器和固定技能路由。
- 代码层危机/伤人正则筛查及固定回复分支。

Open WebUI 的聊天历史是其自身的会话数据，不能等同于旧版长期档案。当前已关闭其自动记忆功能。用户在主入口输入旧 CLI 命令时，模型不应声称已查看、清空或巩固数据库；聊天管理使用界面，想盘点小事时直接用自然语言提出。

原引擎仍可单独运行：

```bash
uv run python code/heartbot.py
uv run python code/app.py
```

它保留自身 SQLite 和 LangGraph 流程，与主入口互不共享记忆。此前的 [模型测试记录](MODEL_TESTING.md) 对应这条实验路径，不是 Open WebUI 的验证结果。

## 常见问题

**找不到 `.venv-openwebui/bin/open-webui`**：先执行本页独立环境的安装命令。`uv sync` 只安装项目脚本依赖，不会安装 Open WebUI。

**提示缺少硅基流动密钥**：确认从已加载环境变量的终端启动，或填写根目录 `.env`。不要在聊天框粘贴密钥。

**改了源 Markdown，页面里还是旧内容**：普通 `start` 保留已有 UI 内容；在服务运行时执行 `sync`。

**更改连接参数后没有生效**：启动设置由进程环境提供，重启以应用连接变化；模型 ID 改动还需执行 `sync`。当前禁用了持久化连接配置，界面里的连接设置不作为重启后的配置来源。

**想保留 UI 中试出来的改动**：普通重启不会覆盖，但执行 `sync` 前应将相关内容合入源 Markdown。界面版本历史也可用于比较改动。

## 本机验证记录（2026-12-06）

使用 Open WebUI 0.13.5、硅基流动 `deepseek-ai/DeepSeek-V4.1-Flash`，在实际浏览器里完成以下三轮合成对话：

| 输入场景 | 观察结果 |
|---|---|
| 刷到前任动态，明确要求先听、不建议 | 简短承接，没有开始练习或读取技能 |
| 主动请求缓解发消息的冲动 | 原生 `read_skill` 成功读取 `urge-surf`，随后给出可选择的暂停建议 |
| 拒绝继续练习，转聊晚饭 | 停止练习并顺着日常话题回应，没有追加技能调用 |

三个回答均完成，返回的 `reasoning_tokens` 均为 0；技能轮的用量包含工具前后的模型往返。模型配置绑定了全部 14 个技能。连续执行两次 `sync`，第二次返回 `created=0, updated=0, kept=15`。这些是连通性和少量行为样本，不代表已验证长期陪伴效果或全部安全场景。

加入单批工具调用限制后已重启复测：原会话记录仍可打开，新会话完成技能读取和最终答复；首页显示晚风的陪伴场景提示。当前离线测试为 77 项通过。

## 参考

- [Open WebUI 快速开始](https://docs.openwebui.com/getting-started/quick-start/)
- [OpenAI 兼容连接](https://docs.openwebui.com/getting-started/quick-start/connect-a-provider/starting-with-openai-compatible/)
- [模型配置与 system prompt](https://docs.openwebui.com/features/workspace/models/)
- [Markdown skills 与按需加载](https://docs.openwebui.com/features/workspace/skills/)
