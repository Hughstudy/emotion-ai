# 调研索引（Research Index）

以下保留原作者 2026-12-05/06 的调研索引；原始抓取物和实验数据不在仓库。条目中的“live 核实”、效应数值、会议归属与产品推论不能作为本次独立复核的结果。新增技能会在 metadata.evidence 标明实际来源与适用边界；未核实的条目只作为后续研究线索。

本次审阅纠正：Langeslag 2016 的共同作者为 **van Strien**；短期实验的感情评分/脑电变化不等于长期失恋恢复。双过程模型来自丧亲研究，应用到关系结束属于类比。动作小、一次一问、阶段守卫是本项目设计选择，不应包装为临床处方。“连续两轮必须换策略”“正则可以保证危机安全”“提取schema验证即可证明记忆真实”都不成立。原表中的“对设计的影响”保留为历史记录；当前规则以 [PROMPT_DESIGN](PROMPT_DESIGN.md) 为准。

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
| 负面重评 | Langeslag & van Strien, PLoS ONE 2016 (LPP脑电) | 仅在用户已有放下意愿时；AI不编造对方缺点 |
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


## G. Skill系统专项调研（2026-12-06凌晨，一手核实）

| 来源 | 结论 | 对设计的影响 |
|---|---|---|
| [Agent Skills规范](https://agentskills.io/specification) / [anthropics/skills](https://github.com/anthropics/skills) | SKILL.md frontmatter(name/description≤1024)；渐进式披露：metadata常驻~100tok→激活加载body<5000tok→references按需；name须匹配目录名 | skill文件格式与加载器(skills.py)完全按规范实现+校验 |
| [DecoupledESC, ACL 2026](https://arxiv.org/abs/2505.16995) | 策略规划与回应生成解耦显著优于耦合；Gross情绪调节扩展过程模型(识别→选择→实施)；5类心理错误：策略错配/缺乏共情/过早情绪转移/模板回应/情绪误读；咨询三阶段Exploration→Comforting→Action(可调整) | 路由器独立于回应生成(temp=0)；high情绪锁死hold-space；无信号时hold-space而非模板回应 |
| [MultiESC, EMNLP 2022](https://arxiv.org/abs/2210.04242) | lookahead策略规划：预判用户反馈选长期最优策略；用户状态=细微情绪表达+情绪成因 | 路由器lookahead原则(这个技能此刻用会让下轮更开放还是更封闭) |
| [PAIR, arXiv 2609.16344](https://arxiv.org/abs/2609.16344) | 14天19人1093会话: appraisal路由→按intensity/controllability/timing从Gross四策略族选择→ECA序列交付；跨会话记忆=滚动结构块(反复担忧/用户纠正/策略结果)；"被遗忘的纠正"暴露个性化失败 | 技能使用写入episodes(kind=skill)；路由读取近6轮；情绪档+阶段+timing共同约束选择 |
| [Lost in Delusion, arXiv 2606.00975](https://arxiv.org/abs/2606.00975) | 认别-干预落差：识别痛苦率不随妄想框架降低，但干预骤降4.5×；"评估用户痛苦"的prompt在妄想框架下backfire；需delusion-aware显式响应指导 | 路由器只做策略选择，不做痛苦评估；危机仍走正则硬拦截不进LLM |
| [INTIMA, ICLR 2026](https://arxiv.org/abs/2508.09998) | 31行为taxonomy；全部模型companion-reinforcing>boundary-maintaining；边界维护四行为：redirect-to-human/professional-limitations/programmatic-limitations/personification-resistance | bridge技能显式实现这四类边界维护行为 |
| [LLM reappraisal SSI, arXiv 2601.00570](https://arxiv.org/abs/2601.00570) | GPT-4o单次结构化reappraisal干预(n=100)可行，pre-post显著 | reappraisal技能的提问式结构化设计 |
| Nilsën et al. 2012 (EJSP, 10.1002/ejsp.1880) | 倾听模式决定效果：socio-affective(共情)=即时缓冲；cognitive(重构)=真正恢复；未经请求的建议=无益甚至有害 | 倾诉期→hold-space/reflect；只有用户求建议才→small-step； sklill禁令"未倾诉直接给建议" |

（注：Nilsën为2012经典研究，非2026——因其是倾听模式分层的奠基证据而保留）
