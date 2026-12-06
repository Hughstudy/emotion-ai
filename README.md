# 晚风 HeartBot — 失恋陪伴 AI

按用户的节奏听懂、理清，并在用户愿意时尝试一个小步骤。允许只倾诉、聊日常、反复和暂停，不把每次聊天都变成心理练习。

**主要入口是 Open WebUI：使用现成聊天界面，维护晚风的 system prompt 和 14 个 Markdown skills。** 默认通过硅基流动调用 `deepseek-ai/DeepSeek-V4.1-Flash`。原来的 Python / LangGraph 引擎保留为可选实验路径。

## 快速开始：Open WebUI

需要 [uv](https://docs.astral.sh/uv/)，在仓库根目录运行：

```bash
# 项目脚本与测试环境
uv sync --locked
# Open WebUI 使用独立环境，避免与实验引擎依赖相互影响
uv venv --python 3.12 .venv-openwebui
uv pip install --python .venv-openwebui/bin/python -r openwebui/requirements.txt

# 从已加载硅基流动环境变量的终端启动
uv run python scripts/run_openwebui.py start
```

打开 **http://127.0.0.1:8080/?model=wanfeng**。首次启动会生成并导入“晚风”模型配置和 14 个技能；终端显示就绪后即可聊天。按 `Ctrl+C` 停止。

支持现有 `SILICON_FLOW_API_KEY` / `SILICON_FLOW_BASE_URL`，也支持 `SILICONFLOW_API_KEY` / `SILICONFLOW_BASE_URL`。没有 shell 配置时，可将 `.env.example` 复制为 `.env` 后填入密钥。程序不会自行执行 `.zshrc`。默认配置：

```dotenv
HEARTBOT_PROVIDER=siliconflow
SILICONFLOW_MODEL=deepseek-ai/DeepSeek-V4.1-Flash
```

Open WebUI 固定版本见 [requirements.txt](openwebui/requirements.txt)。启动、修改提示词、同步与数据位置的完整说明见 [Open WebUI 使用文档](docs/OPENWEBUI.md)。

## 修改陪伴内容

内容源文件仍在仓库中：

- `code/prompts/system_wanfeng.md`：身份、节奏、诚实、边界和记忆规则。
- `code/skills/*/SKILL.md`：使用条件、操作步骤、停止条件和多轮示例。

可以直接在 Open WebUI 的 Workspace 中修改模型或技能；普通 `start` 只补充缺失资源，保留已有界面编辑。如果改的是仓库源文件，在服务运行时另开终端同步：

```bash
uv run python scripts/run_openwebui.py sync
```

`sync` 会以仓库内容覆盖本项目的“晚风”模型配置和同 ID 的技能正文；内容没有变化时不会重复创建版本。需要单独生成导入包时：

```bash
uv run python scripts/run_openwebui.py export
```

生成文件位于 `openwebui/generated/`，包含适配后的 system prompt、模型 JSON、14 技能 ZIP 和哈希清单。生成文件来自源 Markdown，直接编辑生成文件会在下次导出时被覆盖。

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
| 界面 | Open WebUI 完整聊天界面 | CLI 或原 Flask 页面 |
| 模型调用 | Open WebUI 直连硅基流动 | `llm.py` / LangChain |
| 技能选择 | 模型使用原生技能工具 | 独立路由器与工作流 |
| 聊天数据 | `.openwebui/data/` | `code/heartbot.db` |
| 旧档案与记忆巩固 | 未迁移，不读取旧数据库 | `/bye` 提取与巩固 |
| 代码层危机规则 | 未接入，依靠主提示词回应 | 正则筛查与固定回复分支 |

Open WebUI 路径不支持旧版 `/profile`、`/reset`、`/bye`、`/today` 命令；查看、删除聊天使用界面。两条路径的安全行为、记忆和调用成本不能视为完全等价。

原实验入口仍可运行：

```bash
uv run python code/heartbot.py
# 原 Web 页面：http://127.0.0.1:8899
uv run python code/app.py
```

实验引擎设计见 [LangGraph 与技能架构](docs/SKILL_SYSTEM.md)，此前真实 API 测试见 [模型测试记录](docs/MODEL_TESTING.md)；这些结果不代表 Open WebUI 入口已经完成同样的验证。

## 数据与运行范围

当前启动脚本使用**本机单用户免登录模式**，仅监听 `127.0.0.1`。聊天和 Open WebUI 状态保存在 `.openwebui/`；模型请求中的上下文会发送给硅基流动。脚本不把服务商密钥写进导出文件，也不读取旧 HeartBot 数据库。`.env`、两个虚拟环境、`.openwebui/` 和旧本地数据库均被 Git 忽略。

此运行配置面向个人本机使用；共享或部署到公网前，需要另外配置认证、用户隔离和数据策略。

## 测试与文件导航

```bash
uv run pytest -q
uv run python code/prompts.py
uv run python code/skills.py
```

离线测试不需要模型密钥、不联网、不操作日常数据库。原引擎的显式真实 API 测试仍可通过 `code/test_suite.py --live` 运行；它使用合成对话和内存数据库，会产生模型费用。

```text
scripts/
  run_openwebui.py         启动 / 同步 / 导出
  export_openwebui.py      从源 Markdown 生成导入资源
openwebui/
  requirements.txt        固定 Open WebUI 运行版本
  generated/              模型配置、system prompt、技能包与清单
code/
  prompts/                提示词源文件
  skills/*/SKILL.md        14 个陪伴技能源文件
  heartbot.py, workflow.py 原 Python / LangGraph 实验引擎
  app.py, index.html       原 Flask 页面
  configure.py, llm.py     配置读取、实验引擎模型接口
tests/                    离线回归
docs/                     使用说明、设计、研究与测试记录
```

本仓库内容使用 MIT License；Open WebUI 使用其自身许可。
