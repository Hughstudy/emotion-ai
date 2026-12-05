# 调研索引（Research Index）

本项目的设计决策全部来自以下一手调研（2026-12-05，live 验证）。原始抓取物不在仓库（噪声），此处只保留结论+链接+对设计的直接影响。

## A. 临床证据（这类产品「能不能有效」）

| 来源 | 结论 | 对设计的影响 |
|---|---|---|
| [Therabot RCT, NEJM AI 2025](https://home.dartmouth.edu/news/2025/03/first-therapy-chatbot-trial-yields-mental-health-benefits) | 首个生成式AI治疗聊天机器人RCT（n=106）：抑郁症状平均降51%，焦虑降31%；用户信任度与真人治疗师相当 | 生成式AI情感支持有实证天花板，值得做 |
| [Emohaa, Frontiers 2023](https://www.frontiersin.org/journals/digital-health/articles/10.3389/fdgth.2023.1133987/full) | 中国场景CBT聊天机器人，降低抑郁/负性情绪/失眠 | 中文场景直接相关；模板对话生硬→坚持生成式为主 |
| [MI Chatbot, UofT 2023](https://www.eecg.utoronto.ca/~jayar/download/andrew_brown_masc.pdf) | 动机式访谈(OARS)聊天机器人可把用户向改变推进，CARE共情量表不输真人 | OARS四技能成为prompt核心；复杂反映的正反例直接写入 |

## B. 反面教训（为什么容易做坏）

| 来源 | 结论 | 对设计的影响 |
|---|---|---|
| [Sycophancy, Anthropic arXiv 2310.13548](https://arxiv.org/abs/2310.13548) | RLHF让模型偏好附和用户胜过说真话 | prompt显式「诚实>好听」+示例 |
| [ESConv策略偏差, arXiv 2402.13211](https://arxiv.org/html/2402.13211) (ACL 2024) | GPT-4做情感支持60%选「肯定安慰」，人类仅17.9%；ChatGPT 64% | 「策略平衡」规则：连续两轮安慰必须换策略 |
| [Replika事件 / AI依恋, arXiv 2602.07193](https://arxiv.org/html/2602.07193v2) | AI下架浪漫功能→数万用户真实哀伤；依恋是功能真实的 | 「桥梁角色」规则：AI是通往真人的临时桥；graduation设计 |
| 五阶段哀伤模型 (Kübler-Ross) | 实证不支持线性阶段 | 只用粗粒度三态(反刍/接受/重建)，允许反复 |

## C. 干预工具箱（prompt里的每个模块都有出处）

| 工具 | 出处 | 用法约束 |
|---|---|---|
| OARS + 复杂反映 | MI (Miller & Rollnick) | 全程；反映要加一层理解不是复读 |
| 双过程模型DPM | Stroebe & Schut 1999 | 聊回忆时陪在失去侧；聊生活时跟上；只在卡死一侧时提示 |
| 自我关怀三要素 | Neff (self-kindness/common humanity/mindfulness) | 自责型反刍时；"你舍得对朋友这么说吗" |
| 灾难化拆解 | CBT decatastrophizing | "这辈子完了"类想法；一次一问 |
| 负面重评 | Langeslag & Sanchez, PLoS ONE 2016 (LPP脑电) | 仅在用户已有放下意愿时；AI不编造对方缺点 |
| 行为激活BA | CBT (pleasure/mastery) | "没动力"时；10分钟小步骤 |
| 三件好事 | Emmons & Seligman变体 | 仅重建期；效应小不神化 |
| No-contact诚实框架 | 综述(overyou.app整理): 支持减少痛苦,不支持"TA会回来" | 复合动机时诚实告知；冲动给替代动作 |

## D. 记忆架构

| 来源 | 结论 | 落地 |
|---|---|---|
| CoALA taxonomy (Sumers et al. 2023) | 工作记忆/情景记忆/语义记忆三层分类 | SQLite三表: messages/episodes/profile |
| [LoCoMo, arXiv 2402.17753](https://arxiv.org/abs/2402.17753) (Snap, ACL 2024) | 单纯拉长上下文不如结构化记忆检索 | 会话结束LLM巩固蒸馏→事件+档案+阶段 |
| Persona drift, arXiv 2402.10962 | 8轮内指令显著漂移(attention衰减) | ≥8轮后在context尾部重申核心规则 |

## E. 界面与安全

| 来源 | 结论 | 落地 |
|---|---|---|
| 情绪监测 EMA, PMC8363129 | 显著降低即时负性情绪(p<0.001) | 5档emoji情绪打卡 |
| 危机分类模板 (inferensys等行业实践) | 分层severity+分类JSON | 正则硬拦截不走LLM+热线12356/1767(已live核实) |
| Baumel et al. 2019 (留存) | 心理健康App 30天留存低至3% | 失恋App时间窗天然短；"毕业"是成功指标，不做上瘾钩子 |
| 昼夜节律负性情绪 (Emens et al. 2020) | 负性情绪生理夜间达峰 | 晚间问候而非深夜推送 |

## F. 竞品扫描（2026-12-05 live）

- **breakupbuddy.app**: 75个CBT/ACT场景练习、No Contact Panic Button、AI记忆、匿名社区
- **findclosure.app**: 2分钟评估→个性化Blueprint、Move On/Reconnect双路径、依恋理论
- **breakup.one**: 语音+聊天+「停止思维反刍」提示
- **Emohaa**（学术）: CBT模板+开放域双平台
- 共同弱点：无中文深耕、prompt黑箱、不处理谄媚问题
