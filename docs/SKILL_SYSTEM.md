# Skill 系统设计（Skill System Architecture）

> 晚风的干预技能系统：**路由器按需选择 → SKILL.md渐进式加载 → 注入主对话prompt**。
> 每个设计决策都对应2026年核实的一手研究。

## 为什么从「大prompt」改成「skill系统」

之前所有干预规则都塞在一个3000字的system prompt里。三个研究结论说明这不对：

1. **策略-回应耦合是失败模式**（DecoupledESC, ACL 2026, arXiv 2505.16995）：把「选什么策略」和「怎么说」塞进同一个生成过程，是LLM心理错误的主要来源。解耦成两步（先规划策略、再生成回应）显著降低偏好偏差和心理错误。
2. **渐进式披露**（Agent Skills规范, agentskills.io/Anthropic）：全量规则常驻context浪费且稀释注意力。正确做法是metadata常驻（~100 token/技能）→ 激活时才加载全文（<5000 token）→ 参考资料按需。
3. **策略偏好偏差**（ESConv, ACL 2024）：LLM不选策略时会60%+集中于一两种（肯定/安慰）。显式的路由层+重复规则是对症解法。

## 架构

```
用户消息
  ↓
情绪分级 (mood_of: 关键词fast-path + LLM兜底, temp=0)
  ↓
危机拦截 (正则硬拦截 → 热线, 不进LLM)
  ↓
┌─────────────────────────────────────────────┐
│ 技能路由器 (prompts/skill_router.md)          │  ← 策略规划层
│ 输入: mood + stage + 近6轮已用技能 + skill清单  │     与回应生成解耦
│ 输出: {"skill": name, "reason": "..."}        │     temp=0, 失败回退hold-space
└─────────────────────────────────────────────┘
  ↓
激活技能 (skills/<name>/SKILL.md 全文加载)      ← Level-2 渐进式披露
  ↓
主system prompt = 基础人设 + 激活skill全文
  ↓
回应用户 (回应生成层 — 只管怎么说, 不管选什么)
```

## 路由器设计依据

| 设计 | 研究 |
|---|---|
| 独立于回应生成的规划调用 | DecoupledESC: 解耦优于耦合 |
| temp=0 + JSON输出 | 确定性路由, 降低偏好偏差 |
| 失败回退hold-space | 安全默认; "模板回应"是5类心理错误之一 |
| 近期已用技能作为输入+重复规则 | ESConv: LLM偏好偏差(GPT-4 60%选安慰 vs 人类18%) |
| high情绪强制hold-space | DecoupledESC: "过早情绪转移"错误; PAIR: intensity约束策略 |
| 不让路由器评估痛苦程度 | Lost in Delusion (2606.00975): 评估痛苦的prompt在妄想框架下backfire |
| lookahead原则(预想下一轮反应) | MultiESC (EMNLP 2022): 前瞻式策略规划 |
| 倾诉→共情缓冲 / 恢复期→重构 | Nilsën 2012: socio-affective=即时缓冲, cognitive=真正恢复 |

## 12个技能（每个有evidence frontmatter字段）

| 技能 | 触发 | 理论 |
|---|---|---|
| hold-space | 情绪风暴(high档) | Nilsën socio-affective缓冲; 反「过早情绪转移」 |
| reflect-feelings | 倾诉型消息(medium) | MI复杂反映(OARS) |
| self-compassion | 自责句式 | Neff三要素 + 反谄媚红线 |
| decatastrophize | 灾难句式 | CBT三问, 一次一问, 结论用户自己得出 |
| urge-surf | 联系/查看冲动(深夜) | 冲动冲浪(Marlatt); 替代动作=写给晚风 |
| behavioral-activation | 躺平/没动力 | BA: 先行动后动力, 快感/掌控型轮换 |
| reappraisal | 有放下意愿时 | Langeslag LPP证据; 绝不编造对方缺点 |
| small-step | 主动问"怎么办" | MI Action阶段; Nilsën: 未请求的建议无益 |
| bridge | 只跟AI说话/回避真人 | INTIMA边界维护; SDT relatedness |
| name-emotion | 说不清什么感觉 | Lieberman affect labeling fMRI |
| dpm-pace | 聊回忆/聊生活 | Stroebe & Schut双过程模型 |
| three-good-things | 重建期睡前 | TGT变体, 诚实标注效应小 |

## SKILL.md 格式（Agent Skills规范兼容）

```yaml
---
name: hold-space          # 必须匹配目录名, ≤64字符
description: ...          # ≤1024字符, 描述做什么+何时用
metadata:
  evidence: "..."         # 研究出处(本项目的扩展字段)
---
# 技能正文
## 何时使用 / 怎么做 / 禁止 / 示例
```

加载器 `skills.py` 解析frontmatter并校验规范（name匹配目录、description长度、evidence必填）。`python skills.py` 一键自检。

## 记忆联动（PAIR DG2）

每次技能使用写入 `episodes(kind='skill')`：
- 路由器读取近6轮已用技能 → 重复规则
- 会话巩固时可关联「技能→结果」，形成PAIR论文说的「先前调节策略结果」记忆
- skill episode不注入主LLM上下文（router内部数据），只喂路由器

## 实测结果

- 路由命中：10场景全对（第10个经规则0修正）
- 稳定性：6 case × 3次重复，5个3/3一致，全部≥2/3
- 回归：27项测试全过（含6项路由测试，走真实API）
- E2E：技能注入后回复风格可观测地跟随技能指令（hold-space短共情 vs self-compassion自责拆解）

## 已知局限（诚实清单）

1. 路由器每次对话多一次LLM调用（延迟+成本×2/轮）——PAIR用轻量模型做路由的思路可借鉴（未实现）
2. 路由依赖情绪档判断（情绪误判→技能错配，正是DecoupledESC五错误之一"Emotion Misread"的变体）
3. 12技能无重叠仲裁机制（如自责+灾难同时出现时选哪个靠路由器隐性判断）
4. 缺"技能结果反馈环"——PAIR记录用户对指导的接受度并影响下次选择，我们只记了使用没记效果
