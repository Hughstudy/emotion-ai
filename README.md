# 晚风 HeartBot — 失恋陪伴AI

> 不是纯迎合的树洞：懂你，再推你往前走半步。

[![status](https://img.shields.io/badge/status-demo-v1.0-blue)]() [![license](https://img.shields.io/badge/license-MIT-green)]()

失恋陪伴机器人。GLM-5.3实测调优，现支持任意 **OpenAI 兼容接口**（OpenAI / DeepSeek / GLM / Ollama / vLLM / LM Studio…）。

## 核心特性

- **反谄媚共情**：MI(OARS)复杂反映 + 「诚实>好听」原则——不附和"都是我的错"式的错误自责
- **三层记忆**：SQLite（消息/事件/档案）+ 会话结束LLM巩固——新会话不用从头讲
- **情绪自适应**：高情绪只共情不建议；平复后开放提问；出现行动意愿才给小步骤
- **危机硬拦截**：自伤信号正则拦截直接给热线（12356中国/1767新加坡），不赌模型表现
- **心理工具箱**：CBT灾难化拆解、行为激活、双过程模型节奏、自我关怀、负面重评——每个模块都有文献出处（见 docs/）
- **依赖防护**：AI定位为「通往真人的临时桥梁」，重建期主动降低存在感

## 快速开始

```bash
cd code
python configure.py        # 首次配置：输入 base_url + API key（写入config.json，已gitignore）
python heartbot.py         # CLI模式
# 或
python app.py              # Web模式 → http://127.0.0.1:8899
```

依赖：仅Python 3.9+标准库（Web模式需要 `pip install flask`）。无需数据库/向量库/外部CDN。

## 使用

- 随时聊；`/bye` 结束并巩固记忆（下次记得你）
- `/today` — 重建期的"今日三件小事"睡前练习
- `/profile` 看AI记住的你的档案；`/reset` 清空记忆
- Web界面：5档emoji情绪打卡 + 深色护眼UI（深夜2点是最痛时刻）

## 仓库结构

```
code/            代码（configure.py 配置 / llm.py API客户端 / heartbot.py 引擎 / app.py+index.html Web / test_suite.py 回归测试）
docs/            DESIGN.md 完整设计文档 / RESEARCH.md 调研索引 / PROMPT_DESIGN.md prompt逻辑
```

## 测试

```bash
cd code && python test_suite.py   # 21项回归（走真实API）：共情/反谄媚/危机/记忆/巩固
```

## 重要声明

晚风是AI陪伴工具，**不是**心理治疗，不能替代专业帮助。危机时刻请拨打：
中国大陆 **12356**（24h）· 新加坡 **1767** · 香港 **2389 2222** · 台湾 **1995**

## License

MIT
