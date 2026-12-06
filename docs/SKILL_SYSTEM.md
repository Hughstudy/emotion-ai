# Skill 系统与 LangGraph 架构

2026-12-06 更新。当前有 14 个技能。旧版本“12 个技能”“27 项全部实测通过”等记录不代表当前版本的测试结果，当前验证见 [模型与测试说明](MODEL_TESTING.md)。

## 分工与约束

`workflow.py` 使用 LangGraph `StateGraph`。状态仅包含用户消息、情绪档、安全类别、技能、路由原因和回复；数据库与服务函数通过闭包传入，不写入图状态，也没有云端持久化。模型适配采用 LangChain `ChatOpenAI`。

执行顺序：安全筛查 → 情绪判断 → 路由 → 加载一个技能 → 生成。危机与伤人分支直接结束生成；标准打卡继承主提示词后生成短回复。CLI 和离线评测都调用 `respond()`，成功后以一个 SQLite 事务写入消息和技能事件。网络失败不产生半轮对话。

没有使用自由循环的工具 Agent：当前产品不需要让模型自行探索工具，明确的对话分支更便于审查和测试。框架扩展点仍保留在图节点与模型接口。

## 路由

路由器收到技能名称和描述、阶段标签、情绪档、最近 8 条消息、最近 6 次技能选择和最近 3 条显式反馈。历史文本放在数据消息中，不提升为系统指令。当前拒绝和纠正优先于旧偏好，阶段只是可纠正的工作标签。

高情绪由代码强制 `hold-space`，省掉一次路由调用。模型输出经 Pydantic 校验，必须属于技能白名单；网络失败、无效 JSON、未知技能均回退 `hold-space`。重建期练习另有阶段守卫。退回倾听不代表用户没有需要，也不授权生成模板式安慰。

普通情况下每轮只选择一个技能，但主模型仍需检查它是否适用。用户拒绝、现实限制不允许或安全风险出现时，应立即停止当前方法。不会因为连续两轮使用同一技能就机械切换。

## 技能文件

```yaml
---
name: hold-space
description: 使用条件与目的
metadata:
  evidence: 可核实的理论来源与适用边界
---
# 陪伴方法
```

加载器使用 `yaml.safe_load` 并验证：名称格式及目录匹配、描述和正文非空、metadata/evidence 类型、必需回退技能。错误会显示文件路径；不会执行 YAML 对象标签。技能不是下载后自动执行的 Python 插件，没有任意代码执行能力。

主提示词负责跨技能的安全、事实诚实、AI 身份、用户自主和隐私规则。技能负责具体触发、做法、退出与多轮示例。优先级始终是主规则高于技能；示例不是用户记忆。

| 技能 | 适用信号 | 关键退出条件 |
|---|---|---|
| hold-space | 情绪强、只想倾诉 | 用户明确需要答案/行动时跟随；安全优先 |
| reflect-feelings | 想把经历说清楚 | 用户纠正理解时收回假设 |
| name-emotion | 希望辨认混合感受 | 不想贴情绪词时停止 |
| self-compassion | 将行为错误等同整个人糟糕 | 不抹除实际责任，不强行正向自评 |
| decatastrophize | 把未知未来当作必然灾难 | 不辩论真实经济、住房等困难 |
| urge-surf | 想延缓联系/查看冲动 | 必要事务、现实风险不能只靠忍耐 |
| boundary-after-contact | 前任联系或共同事务 | 暴力/胁迫转安全支持 |
| reconnect-weigh | 用户主动权衡复合 | 不替决定，不假定不复合才是成功 |
| reappraisal | 愿意重新看待关系 | 变得更痛或反感时停止 |
| behavioral-activation | 想改善低动力生活 | 不可行则缩小/换做法/休息 |
| small-step | 明确请求具体帮助 | 无需反复征求许可，不给宏大计划 |
| dpm-pace | 日常、回忆与生活交替 | 不把好消息解释成必须康复 |
| bridge | 排他依赖、放弃现实支持 | 普通感谢不触发“依赖教育” |
| three-good-things | 重建时自愿盘点 | 不强迫凑满三件或感恩 |

## 记忆与反馈

技能使用写入 `episodes(kind='skill')`；历史兼容标签在内部保存，面向用户的回复、上下文和历史 API 会清除它。巩固输出由 Pydantic 校验后原子写入；仅正反馈也会保留。`sessions.summary` 记录已巩固消息 ID，重复 `/bye` 不再请求模型，长会话分批处理。

结构验证不能证明事实正确。提取提示词只允许用户明确给出的事实，禁止把 AI 建议当已完成事件；用户最新纠正应覆盖旧档案。对话产品仍需人工审核事实误记与策略错配案例。

## 成本与扩展

默认所有调用使用同一个模型（DeepSeek 官方 `deepseek-flash`，即 V4.1 Flash；可换成任何 OpenAI 兼容服务）；可用 `HEARTBOT_ROUTER_MODEL` 单独切换分类/路由模型。只有生成回复时思考（默认 low），思考字段由 `reasoning.py` 按 Base URL 换算。现在不自动升级模型，不调用评审器，不加载全量技能正文。主提示词固定规则置于前面，动态档案在后面，有利于服务商支持时复用共同前缀；实际缓存命中与计费以平台为准。

官方实现参考：[LangGraph Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api)、[LangChain ChatOpenAI](https://docs.langchain.com/oss/python/integrations/chat/openai)、[DeepSeek 思考模式](https://api-docs.deepseek.com/guides/thinking_mode)、[硅基流动 Chat Completions](https://docs.siliconflow.cn/docs/api/chat-completions-post)。
