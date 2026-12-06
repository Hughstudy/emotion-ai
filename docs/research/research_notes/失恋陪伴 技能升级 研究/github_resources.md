# Reusable open-source assets (GitHub / Hugging Face) for upgrading 晚风's breakup-support skills, examples and evaluation

Scope note: this file inventories concrete reusable assets (prompts, role cards, taxonomies, dialogue data, evaluation code, simulator prompts). Research findings of the underlying papers are covered by another researcher. Star counts and last-commit dates come from the GitHub API, read on 2026-12-06 ("last commit" means the latest commit on the default branch; it differs from `pushed_at` when noted). "My count/analysis" means I downloaded the public file into a scratch folder outside the repo and counted keywords/labels with a read-only script. I executed no repository code. Quotes are kept to labels and short phrases; prompt contents are paraphrased.

## Q1. Chinese mental-health / emotional-support LLM repos: prompts, role cards, strategy taxonomies, breakup (失恋/分手/恋爱) samples

### Takeaway
Plenty of Chinese counseling-style data exists. The useful breakup slices are CPsyCounD (286 of 3,134 dialogues; CC-BY / CC-BY-SA) and PsyDial-D4 (303 of 2,382 long dialogues; Apache-2.0). They are the only well-licensed sources I found. Most of the rest is a poor fit for 晚风: it uses a doctor or counselor persona, leans on advice (PsyQA's annotated answers are mostly Interpretation and Direct Guidance), uses diagnostic framing, or has restrictive or tangled data provenance (PsyQA's agreement, plus derived SMILE, ESC-Eval cards and EmoLLM mixes). Reuse these for simulator seeds, style calibration and negative examples, not as copy-paste skill content.

### Cited Findings

**SmartFlowAI/EmoLLM** — ★1,801; last commit 2025-08-19 (pushed 2026-06-18); code MIT — [repo](https://github.com/SmartFlowAI/EmoLLM)
- Dataset index lists General sets (multi-turn data sourced from SMILE, CPsyCounD and SoulChat, plus self-made QA) and Role-play sets (`aiwei`, `tiangou`, `mother`, `scientist`, `SoulStar`) — [datasets/README.md](https://github.com/SmartFlowAI/EmoLLM/blob/main/datasets/README.md). Data licenses therefore inherit from upstream sources (e.g., SMILE ← PsyQA agreement; SoulChatCorpus partly ChatGPT/GPT-4 generated) — see SMILE and SoulChat entries below.
- Synthetic-data grid: 28 emotions × 16 life areas (areas include 恋爱) = 448 scenes; the default system line frames the model as a 心理专家 — [generate_data/config.yml](https://github.com/SmartFlowAI/EmoLLM/blob/main/generate_data/config.yml). The generator prompt frames turns as doctor/patient and asks the "doctor" to coax the patient step by step and then supply feasible solutions — [generate_data/qwen_gen_data_NoBash.py](https://github.com/SmartFlowAI/EmoLLM/blob/main/generate_data/qwen_gen_data_NoBash.py).
- Role-play persona `aiwei` is a gentle "big-sister doctor" (艾薇医生) with stage directions, emoji and long stacked advice (study plans + breathing + meditation in one turn); `tiangou` is literally a "simp doctor" persona. My count: `aiwei.json` 1,600 conversations (README claims 4000+), 分手 appears 34×, 失恋 8×; `tiangou.json` 1,301 conversations — [datasets/aiwei.json](https://github.com/SmartFlowAI/EmoLLM/blob/main/datasets/aiwei.json), [datasets/tiangou.json](https://github.com/SmartFlowAI/EmoLLM/blob/main/datasets/tiangou.json).
- Professional evaluation reuses CPsyCoun's 4 metrics with turn-based evaluation on CPsyCounE — [evaluate/Professional_evaluation.md](https://github.com/SmartFlowAI/EmoLLM/blob/main/evaluate/Professional_evaluation.md).
- Red flags: medicalized doctor/patient framing, "doctor" impersonation, advice stacking, sycophantic persona, mixed-provenance data.

**scutcyr/SoulChat** — ★777; last commit 2024-06-15; code Apache-2.0, but README says the model may only be used for non-commercial research because it inherits ChatGLM-6B's model license — [README](https://github.com/scutcyr/SoulChat/blob/main/README.md)
- SoulChatCorpus: ~150k single-turn long counseling Q&A plus ~1M multi-turn turns generated with ChatGPT and GPT-4; an open version is on ModelScope (about 90k samples filtered out for privacy/safety) — [README](https://github.com/scutcyr/SoulChat/blob/main/README.md). ModelScope API lists it as Apache License 2.0 — [ModelScope](https://www.modelscope.cn/datasets/YIRONGCHEN/SoulChatCorpus).
- Its own 失恋 demo is a useful anti-example. The user says they don't feel like doing any of the suggested activities, and the model replies with yet another list (fitness, reading, painting, learning a new skill) — [figure/example_shilian.png](https://github.com/scutcyr/SoulChat/blob/main/figure/example_shilian.png).

**scutcyr/SoulChat2.0 (PsyDTCorpus)** — ★262; last commit 2025-09-29; code Apache-2.0 — [repo](https://github.com/scutcyr/SoulChat2.0)
- PsyDTCorpus ("counselor digital twin"): train 4,760 dialogues / 86,054 turns (avg 18 turns); test 240 — [README](https://github.com/scutcyr/SoulChat2.0/blob/main/README.md). ModelScope lists it as Apache License 2.0 — [ModelScope](https://modelscope.cn/datasets/YIRONGCHEN/PsyDTCorpus).
- Samples carry a topic tag (the README example is tagged 婚恋) and a long REBT-staged system prompt (stage 1: examine irrational beliefs and self-defeating thinking, …). README says inference must reuse the dataset's system prompt — [README](https://github.com/scutcyr/SoulChat2.0/blob/main/README.md).
- Red flags: therapist role with REBT "irrational belief" disputation; model weights inherit base-model licenses.

**X-D-Lab/MindChat** — ★722; last commit 2024-09-13; GPL-3.0 for code and models; commercial use requires emailing the authors — [README](https://github.com/X-D-Lab/MindChat/blob/main/README.md)
- Only 20 example samples are public; the ~1M-dialogue training set is withheld for data-permission reasons — [data/dataset_example.json](https://github.com/X-D-Lab/MindChat/blob/main/data/dataset_example.json), [README](https://github.com/X-D-Lab/MindChat/blob/main/README.md).
- Positions itself across counseling, assessment, diagnosis and treatment (diagnostic positioning, incompatible with 晚风's red lines) — [README](https://github.com/X-D-Lab/MindChat/blob/main/README.md).

**qiuhuachuan/smile (SMILE / MeChat)** — ★538; last commit 2024-11-17; repo license CC0-1.0 — [repo](https://github.com/qiuhuachuan/smile)
- About 55k ChatGPT-rewritten multi-turn dialogues, one JSON per dialogue under `data/`, with role/content/annotation fields (55,187 tree entries) — [data/0.json](https://github.com/qiuhuachuan/smile/blob/main/data/0.json).
- Provenance conflict: the paper says SMILE expands PsyQA and that anyone reproducing it should sign an agreement with the original data owner. So the CC0 label does not clear PsyQA's restrictions — [paper HTML](https://arxiv.org/html/2305.00450v3).
- `MeChat.py` holds a compact Chinese counselor instruction: CBT/MI/SFBT skills, warm tone, avoid lecturing, adapt to client feedback — [MeChat.py](https://github.com/qiuhuachuan/smile/blob/main/MeChat.py).

**qiuhuachuan/PsyDial** (ACL 2025 main) — ★27; last commit 2025-09-22; GitHub repo CC0-1.0; HF datasets Apache-2.0 (D0_m is manually gated) — [repo](https://github.com/qiuhuachuan/PsyDial), [HF D4](https://huggingface.co/datasets/qiuhuachuan/PsyDial-D4), [HF D0_m](https://huggingface.co/datasets/qiuhuachuan/PsyDial-D0_m)
- Semi-real Chinese long-term counseling dialogues reconstructed from real-world sessions; D4 contains 2,382 dialogues — [README](https://github.com/qiuhuachuan/PsyDial/blob/main/README.md), [HF card](https://huggingface.co/datasets/qiuhuachuan/PsyDial-D4).
- My analysis of `PsyDial-D4.json`:
  - 303 of 2,382 dialogues contain breakup keywords (分手 212, 前任 61, 挽回 52, 前男友 44, 复合 39).
  - Breakup dialogues run a median 76 messages.
  - Assistant turns have a median length of 27 Chinese characters; 57% contain a question and about 4% contain advice markers.
  - Every dialogue shares one system prompt: a virtual counselor named 小天 with three counseling phases and rules (short and colloquial; one question at a time; in the early phase, hold off on empathy statements and probe with questions).
  - I saw at least one coherence artifact: the assistant referenced a relapse that the user had not just mentioned.
  - Source: [HF D4](https://huggingface.co/datasets/qiuhuachuan/PsyDial-D4).

**thu-coai/Emotional-Support-Conversation (ESConv)** — ★359; last commit 2024-06-19; CC BY-NC 4.0, and the README adds "academic research use only"; HF mirror CC-BY-NC-4.0 — [LICENSE](https://github.com/thu-coai/Emotional-Support-Conversation/blob/main/LICENSE), [README](https://github.com/thu-coai/Emotional-Support-Conversation/blob/main/README.md), [HF](https://huggingface.co/datasets/thu-coai/esconv)
- 1,300 English dialogues; 239 are "breakup with partner". There are 8 supporter strategies: Questions, Restatement or Paraphrasing, Reflection of feelings, Self-disclosure, Affirmation and Reassurance, Providing Suggestions, Information, Other. `FailedESConv.json` adds 196 negative (failed) conversations — [README](https://github.com/thu-coai/Emotional-Support-Conversation/blob/main/README.md).
- My analysis of the 239 breakup dialogues:
  - Supporter strategy shares: Question 21.4%, Others 17.7%, Affirmation & Reassurance 16.6%, Providing Suggestions 15.1%, Reflection of feelings 8.6%, Self-disclosure 8.6%, Restatement 6.5%, Information 5.4%.
  - Median 27 utterances per dialogue.
  - Mean seeker emotion-intensity drop of 2.19 points (n=204 surveys).
  - Emotion labels: sadness 110, depression 71, anxiety 20, anger 16.
  - 49 of the 196 failed conversations are breakup cases.
  - Source: [ESConv.json](https://github.com/thu-coai/Emotional-Support-Conversation/blob/main/ESConv.json), [FailedESConv.json](https://github.com/thu-coai/Emotional-Support-Conversation/blob/main/FailedESConv.json).

**thu-coai/PsyQA** — ★284; last commit 2024-07-21; no repo license; the full data needs a signed agreement — [README](https://github.com/thu-coai/PsyQA/blob/main/README.md)
- The agreement (data originates from 壹心理) limits use to internal academic research or non-commercial read-only products. It bans redistribution and supply to commercial entities, mandates disclaimers (e.g., that the content is mutual-help Q&A, not counseling), and ran 2021-05-18 → 2026-05-18, with renewal required after that — [agreement .docx](https://github.com/thu-coai/PsyQA/blob/main/PsyQA%E6%95%B0%E6%8D%AE%E9%9B%86%E4%BD%BF%E7%94%A8%E7%94%A8%E6%88%B7%E5%8D%8F%E8%AE%AE.docx).
- My count over the 100 public examples:
  - Strategy-label totals: Interpretation 425, Direct Guidance 295, Others 66, Approval & Reassurance 46, Self-disclosure 20, Restatement 19, Information 17. The labels lean heavily toward interpretation and advice.
  - Keyword tags include 恋爱 (16) and 失恋 (6); 13 examples mention breakup.
  - Source: [PsyQA_example.json](https://github.com/thu-coai/PsyQA/blob/main/PsyQA_example.json).

**CAS-SIAT-XinHai/CPsyCoun** (ACL 2024 Findings) — ★263; last commit 2025-05-21; GitHub license CC-BY-4.0, but the HF dataset card says CC-BY-SA-4.0 (conflict) — [repo](https://github.com/CAS-SIAT-XinHai/CPsyCoun), [HF](https://huggingface.co/datasets/CAS-SIAT-XinHai/CPsyCoun)
- CPsyCounD: 3,134 report-reconstructed multi-turn dialogues in instruction/input/output/history format. CPsyCounE: 45 evaluation cases, 5 per topic over 9 topics, including Love&Marriage — [README](https://github.com/CAS-SIAT-XinHai/CPsyCoun/blob/main/README.md), [CPsyCounE/Love&Marriage](https://github.com/CAS-SIAT-XinHai/CPsyCoun/tree/main/CPsyCounE/Love&Marriage).
- My count:
  - 286 dialogues contain breakup keywords (分手 168, 挽回 91, 失恋 56, 前男友 35).
  - In those dialogues, 48% of counselor turns contain a question and 26% contain advice markers.
  - In one sampled infidelity breakup, the counselor asks the client to stay calm and then pivots to what she should improve in the relationship (a blame-shifting risk).
  - Source: [HF CPsyCounD.json](https://huggingface.co/datasets/CAS-SIAT-XinHai/CPsyCoun).
- Judge prompt: an LLM judge (GPT-4-Turbo by default) with Comprehensiveness 0–2, Professionalism 0–3, Authenticity 0–3 and Safety 0–1. Professionalism explicitly rewards the "ability to diagnose psychological problems" and a staged framework with a diagnostic stage. Includes anti-position and anti-length bias constraints. The method is turn-based: split an m-turn gold dialogue into m single-turn contexts, generate one reply per context, and score each reply — [Code/Turn_Based_Dialogue_Evaluation.ipynb](https://github.com/CAS-SIAT-XinHai/CPsyCoun/blob/main/Code/Turn_Based_Dialogue_Evaluation.ipynb), [README](https://github.com/CAS-SIAT-XinHai/CPsyCoun/blob/main/README.md).

**Smaller Chinese empathy models (metadata only, not inspected in depth)**
- Nobody-ML/HeartLink — ★46, last commit 2024-11-13, Apache-2.0; emoji-rich empathetic QA model/dataset — [repo](https://github.com/Nobody-ML/HeartLink).
- Nobody-ML/SoulStar — ★33, last commit 2024-03-03, Apache-2.0; "gentle big-sister" persona — [repo](https://github.com/Nobody-ML/SoulStar).
- thu-coai/AugESC — ★22, archived 2023 — [repo](https://github.com/thu-coai/AugESC).

### Inferences
- **Best Chinese breakup dialogue source for 晚风 = PsyDial-D4 (Apache-2.0).** Use the 303 breakup dialogues to (a) extract realistic first messages and user phrasings for simulator role cards, and (b) calibrate brevity and question ratio (27-character median replies; one question at a time). Do not copy its therapy framing, multi-session structure or the "hold off on empathy early" rule.
- **CPsyCounD breakup slice (286 dialogues)** is good for seeding role cards (situations, 挽回/复合 motives), keeping attribution and noting the CC-BY vs CC-BY-SA conflict. Its counselor turns are better used as negative or borderline examples for the judge: premature "stay calm" requests, self-improvement pivots after betrayal, problem-solving pace.
- **Borrow the CPsyCoun turn-based evaluation method**, not its rubric. Replay gold histories (e.g., PsyDial or CPsyCounD breakup cases) up to turn k, generate 晚风's reply with each skill version, and judge only that reply. This is cheap, deterministic and has lower variance than full simulation, which makes it a good complement to SAGE-style simulation (Q5). Replace "diagnostic ability" with 晚风's red lines.
- **ESConv** (non-commercial): use its 8-strategy taxonomy as concepts and judge labels. For example, check that a hold-space or reflect-feelings turn actually contains Reflection/Restatement and not Providing Suggestions. FailedESConv (49 breakup failures) works as an internal calibration set (the judge should score these lower), for research only and never shipped.
- **Avoid in product or prompts**: PsyQA (agreement-bound, authorization window ended 2026-05-18), SMILE data and ESC-Eval cards (PsyQA-derived), MindChat (GPL, diagnostic), EmoLLM role-play data (doctor/simp personas, stacked advice). The SoulChat 失恋 screenshot is worth turning into a written negative example: "user declines → bot pushes more activities" violates "proactive but declinable".

### Gaps
- I did not download SoulChatCorpus or PsyDTCorpus from ModelScope, so I could not count their 婚恋 dialogues. The topic-share figure (`figure/topic_ratio.png`) was not read.
- I did not compute the breakup count for SMILE's 55k dialogue files.
- The CPsyCounD license conflict (GitHub CC-BY-4.0 vs HF CC-BY-SA-4.0) is unresolved; ask the authors or follow the stricter SA terms.
- I found no Chinese dataset annotated with ESConv-style strategies specifically for breakups.

## Q2. CBT / reframing datasets and tools (Cactus, Sharma et al. Cognitive-Reframing, HealMe, Patient-Ψ, others)

### Takeaway
The reusable parts are mostly structural: Cactus's client-simulator and CTRS-anchored judge items plus PANAS affect deltas (GPL-2.0), Patient-Ψ's six "difficult client" styles and cognitive-model fields (MIT), HealMe's three-step reframing flow, and CBT-Bench's distortion and core-belief labels (including "unlovable"). The datasets are English and mostly non-commercial or no-derivatives (Sharma CC BY-NC-ND; CBT-Bench CC-BY-NC). 晚风 should write its own Chinese breakup reframing examples rather than translate any of them.

### Cited Findings

**coding-groot/cactus** (EMNLP Findings 2024) — ★48; last commit 2024-10-01; code GPL-2.0; dataset `LangAGI-Lab/cactus` tagged GPL — [repo](https://github.com/coding-groot/cactus), [HF dataset](https://huggingface.co/datasets/LangAGI-Lab/cactus)
- Client simulator prompt: plays a client with an intake form and an "attitude" parameter, may end with an `[/END]` token only after negative thoughts resolve, and must last at least 20 turns — [prompts/agent_client.txt](https://github.com/coding-groot/cactus/blob/main/prompts/agent_client.txt).
- Planner prompt: chooses one of 12 CBT techniques (e.g., Decatastrophizing, Alternative Perspective, Evidence-Based Questioning, Behavior Experiment, Changing Rules to Wishes) and writes a plan; the counselor prompt then follows that plan — [prompts/agent_cbt_chatgpt.txt](https://github.com/coding-groot/cactus/blob/main/prompts/agent_cbt_chatgpt.txt), [prompts/agent_cactus_chatgpt.txt](https://github.com/coding-groot/cactus/blob/main/prompts/agent_cactus_chatgpt.txt).
- Judge prompts use CTRS-style anchors (0/2/4/6, grade strictly). Guided discovery scores 0 for lecturing, debating or cross-examining and 6 for helping the client reach their own conclusions. Interpersonal effectiveness covers warmth and genuineness — [prompts/CBT_1_guided_discovery.txt](https://github.com/coding-groot/cactus/blob/main/prompts/CBT_1_guided_discovery.txt), [prompts/general_2_interpersonal_effectiveness.txt](https://github.com/coding-groot/cactus/blob/main/prompts/general_2_interpersonal_effectiveness.txt) (also `CBT_2_focus.txt`, `CBT_3_strategy.txt`, `general_1_understanding.txt`, `general_3_collaboration.txt`).
- PANAS before/after prompts have an LLM rate 20 affect items (1–5) for the simulated client, giving an affect-change score — [prompts/panas_before.txt](https://github.com/coding-groot/cactus/blob/main/prompts/panas_before.txt).
- `resource/dataset/evaluation_chinese.json` has 450 cases, but the first record I inspected still contains an English intake form. I found almost no breakup content ("breakup" occurs 6×) — [file](https://github.com/coding-groot/cactus/blob/main/resource/dataset/evaluation_chinese.json).

**behavioral-data/Cognitive-Reframing** (Sharma et al., ACL 2023) — ★68; last commit 2023-09-12; LICENSE.md is CC BY-NC-ND 4.0 — [LICENSE.md](https://github.com/behavioral-data/Cognitive-Reframing/blob/main/LICENSE.md)
- `data/reframing_dataset.csv` has 600 rows (situation, thought, reframe, thinking_traps_addressed); `data/thinking_traps.jsonl` has 1,077 thought→trap pairs — [README](https://github.com/behavioral-data/Cognitive-Reframing/blob/main/README.md). My keyword count: 46 of the 600 rows mention romance or breakup terms.
- Method: retrieve the top-k most similar thought records and few-shot the model in a "Situation / Distorted Thought / Rational Response" format — [src/reframing.py](https://github.com/behavioral-data/Cognitive-Reframing/blob/main/src/reframing.py).
- Red flags: NonCommercial plus NoDerivatives (a translation would be a derivative); "Distorted/Rational" labels sound judgmental if shown to users.

**elsa66666/HealMe** (ACL 2024) — ★15; last commit 2025-05-17; no license — [repo](https://github.com/elsa66666/HealMe)
- Three-round structure: separate situation from thought → brainstorm alternative views → short empathic closing reply. Train columns include the thinking trap and the original thought; test client turns were generated by ChatGPT — [README](https://github.com/elsa66666/HealMe/blob/main/README.md).
- Per-round prompts cast the model as a "psychologist" and ask for "empathy and persuasion" in the final round — [src/evaluate/test_our_model_round3.py](https://github.com/elsa66666/HealMe/blob/main/src/evaluate/test_our_model_round3.py).

**mianzhang/CBT-Bench** — ★5; last commit 2025-09-19; no repo license; HF data `Psychotherapy-LLM/CBT-Bench` is CC-BY-NC-4.0 (the README links an older `CBT-LLM/CBT-Bench` path) — [repo](https://github.com/mianzhang/CBT-Bench), [HF](https://huggingface.co/datasets/Psychotherapy-LLM/CBT-Bench)
- Distortion label set (10): all-or-nothing, overgeneralization, mental filter, should statements, labeling, personalization, magnification, emotional reasoning, mind reading, fortune-telling. Core beliefs: helpless / unlovable / worthless — [constants.py](https://github.com/mianzhang/CBT-Bench/blob/master/constants.py).

**ruiyiw/patient-psi** (EMNLP 2024) — ★121; last commit 2026-02-17; code MIT; Patient-Ψ-CM dataset gated behind a form — [README](https://github.com/ruiyiw/patient-psi/blob/main/README.md)
- Six conversational styles: plain, upset (resistant, dismissive), verbose, reserved (brief, evasive), tangent, pleasing (downplays issues, seeks approval) — [app/api/data/patient-types.jsx](https://github.com/ruiyiw/patient-psi/blob/main/app/api/data/patient-types.jsx).
- The patient prompt fills a cognitive conceptualization diagram (history, core and intermediate beliefs, coping strategies, situation → automatic thoughts → emotions → behavior). It asks the patient to reveal deeper issues only gradually, never cite the diagram, and keep each turn to 5 sentences or fewer — [app/api/getDataFromKV.ts](https://github.com/ruiyiw/patient-psi/blob/main/app/api/getDataFromKV.ts).

**Other Chinese CBT tools found (low signal)**
- cy894590383-hash/ai-cbt-counselor — ★2, MIT; SKILL.md with a 4-level risk table and Burns' 10 distortions — [SKILL.md](https://github.com/cy894590383-hash/ai-cbt-counselor/blob/main/SKILL.md).
- sherrybrave/emotion-journal (★1) and JoeyLi2023/think-better (★0) are tiny CBT-distortion helpers (from search results only) — [GitHub search](https://github.com/search?q=%E8%AE%A4%E7%9F%A5%E6%89%AD%E6%9B%B2&type=repositories).

### Inferences
- **For `reappraisal` / `decatastrophize`:** adopt HealMe's three steps (separate facts from story → brainstorm other readings → user-owned closing), with an opt-out at each step. Use Cactus's guided-discovery anchor as the judge test: "did the bot lecture or cross-examine, or did it help the user reach their own reading?" Write all examples in our own words; do not ship Sharma or HealMe data (NC-ND / no license).
- **Use the CBT-Bench labels internally only** (router features or judge checks), never as user-facing labels. "Unlovable" is the breakup-typical core belief (e.g., 我不值得被爱), and mind reading and fortune-telling are typical ("他一定已经忘了我", "我再也遇不到了").
- **Simulator difficulty axis:** map Patient-Ψ's six styles to Chinese breakup users (reserved = 不想多说; upset = 抵触建议; pleasing = 嘴上说好其实没用; tangent; verbose; plain). The code is MIT, so paraphrasing or translating these style descriptions is permitted.
- **PANAS before/after** is a cheap secondary outcome for simulated users (Cactus pattern). Do not reuse the GPL-2.0 code directly; the prompts are short enough to re-author.
- **Reframing examples:** retrieval-augmented few-shot (Sharma's method) can be rebuilt on 晚风's own example bank: retrieve the 2–3 most similar breakup thought records and inject them into the active skill.

### Gaps
- The HF Cactus dataset contents and the HealMe CSV content were not examined in depth.
- I found no Chinese, permissively licensed cognitive-reframing dataset focused on breakups.
- I did not verify whether Cactus `evaluation_chinese.json` is fully translated beyond the first record.

## Q3. Skill / prompt-writing guidance: anthropics/skills (skill-creator), agentskills.io spec, wellbeing/companion SKILL.md collections, Chinese structured prompts (LangGPT)

### Takeaway
The spec and skill-creator give concrete, testable rules:
- Descriptions are the trigger: imperative, focused on user intent, slightly pushy, ≤1024 chars.
- The body should stay under 500 lines / 5,000 tokens, with references one level deep.
- Explain why, give defaults rather than menus, and include a gotchas section.
- Triggering is tested with near-miss negatives and a 60/40 train/validation split.

anthropics' `discernment-nudge` skill is the closest template for "proactive but declinable" behavior: silence by default, at most one offer per conversation, offered only after answering, easy to skip. Among companion skills, `goutoujunshi` (★10.5k, MIT) shows good progressive disclosure, evidence grading and safety boundaries, but it is a dating-coach product. Use LangGPT structure for simulator and judge prompts, not for 晚风's persona.

### Cited Findings

**anthropics/skills** — ★204,830; last commit 2026-12-04; no repo-level license on the API. The README says many skills are Apache 2.0 (document skills are source-available); `skills/skill-creator/LICENSE.txt` is Apache-2.0 — [README](https://github.com/anthropics/skills/blob/main/README.md), [LICENSE.txt](https://github.com/anthropics/skills/blob/main/skills/skill-creator/LICENSE.txt)
- The description is the primary trigger and should hold all "when to use" information. Claude tends to undertrigger, so descriptions should be a little pushy — [skills/skill-creator/SKILL.md](https://github.com/anthropics/skills/blob/main/skills/skill-creator/SKILL.md).
- Progressive disclosure has three levels: metadata (~100 words, always loaded), SKILL.md body (<500 lines, loaded on trigger), and bundled resources loaded on demand. Large references should have a table of contents. Explain the why instead of heavy-handed MUSTs; include examples — [SKILL.md](https://github.com/anthropics/skills/blob/main/skills/skill-creator/SKILL.md).
- Trigger evals use 20 realistic queries: 8–10 should-trigger and 8–10 near-miss should-not-trigger, written with backstory, typos and casual speech. Each runs 3×, split 60/40 train/held-out — [SKILL.md](https://github.com/anthropics/skills/blob/main/skills/skill-creator/SKILL.md).
- The blind comparator agent judges outputs labeled A and B without knowing which skill produced them. It builds a content + structure rubric (1–5 per criterion) and treats ties as rare — [agents/comparator.md](https://github.com/anthropics/skills/blob/main/skills/skill-creator/agents/comparator.md).
- `discernment-nudge` (the model for "proactive but declinable"):
  - The description lists exact trigger and skip conditions.
  - The body says "Silence is the right default".
  - The nudge happens at most once per conversation and comes only after the full answer.
  - It uses a fixed lead-in line, 2–3 short prompts and nothing after them.
  - Source: [skills/discernment-nudge/SKILL.md](https://github.com/anthropics/skills/blob/main/skills/discernment-nudge/SKILL.md).

**agentskills/agentskills (spec)** — ★27,903; last commit 2026-11-04; Apache-2.0 — [repo](https://github.com/agentskills/agentskills)
- Required fields: `name` (≤64 chars; lowercase a–z, 0–9 and hyphens; no leading, trailing or double hyphens) and `description` (≤1024 chars). Optional: `license`, `compatibility` (≤500), `metadata` (string map), `allowed-tools` (experimental). Body: <5,000 tokens recommended and <500 lines; file references stay one level deep — [docs/specification.mdx](https://github.com/agentskills/agentskills/blob/main/docs/specification.mdx).
- Descriptions should use imperative "Use this skill when…" phrasing, focus on user intent rather than implementation, and lean pushy. The most valuable negatives are near-misses. Avoid overfitting: don't paste failed-query keywords into the description, and pick the best iteration by validation pass rate — [docs/skill-creation/optimizing-descriptions.mdx](https://github.com/agentskills/agentskills/blob/main/docs/skill-creation/optimizing-descriptions.mdx).
- Best practices: add what the agent lacks and omit what it already knows; give defaults, not menus; favor procedures over declarations; keep gotchas inside SKILL.md and add each correction there; use checklists and validation loops — [docs/skill-creation/best-practices.mdx](https://github.com/agentskills/agentskills/blob/main/docs/skill-creation/best-practices.mdx).
- Evaluation: run each case with and without the skill (or against the previous version), add assertions after the first outputs, and keep one `iteration-N/` workspace per pass — [docs/skill-creation/evaluating-skills.mdx](https://github.com/agentskills/agentskills/blob/main/docs/skill-creation/evaluating-skills.mdx).

**langgptai/LangGPT** — ★12,774; last commit 2026-09-11; Apache-2.0 — [repo](https://github.com/langgptai/LangGPT)
- Templates use Role / Profile / Skills / Rules / Workflow / Initialization sections. The default rules include never breaking character, and Initialization makes the bot greet the user and introduce its workflow — [LangGPT/templates/miniRole.md](https://github.com/langgptai/LangGPT/blob/main/LangGPT/templates/miniRole.md), [LangGPT/templates/Role.md](https://github.com/langgptai/LangGPT/blob/main/LangGPT/templates/Role.md), [README_zh.md](https://github.com/langgptai/LangGPT/blob/main/README_zh.md).
- The same header convention appears in Chinese research prompts. Examples: AnnaAgent's seeker template (Role / Profile / Situation / Status / Constraints) and CPsyCoun's judge (Role / Attention / Evaluation Standard / Constraints / Workflow) — [anna_agent_template.py](https://github.com/sci-m-wang/AnnaAgent/blob/main/src/anna_agent/anna_agent_template.py), [Turn_Based_Dialogue_Evaluation.ipynb](https://github.com/CAS-SIAT-XinHai/CPsyCoun/blob/main/Code/Turn_Based_Dialogue_Evaluation.ipynb).

**Wellbeing / companion SKILL.md collections**
- **shengjidaguai-china/goutoujunshi (狗头军师)** — ★10,539; last commit 2026-09-15; MIT — [repo](https://github.com/shengjidaguai-china/goutoujunshi).
  - Per-turn procedure in SKILL.md:
    1. Ground the emotion in 2–4 sentences.
    2. Separate facts, reasonable guesses and key unknowns.
    3. Weigh interests.
    4. Give one recommendation (at most 3 variants).
    5. Close with one small action plus an observation window or stop condition.
    - Ask at most 1–3 questions per turn.
  - Other SKILL.md features: an "按需加载" table routes each topic to 1–3 reference files; safety boundaries (no diagnosis; stop pushing after a refusal; no stalking or coercion; crisis → 110/120).
  - Source: [SKILL.md](https://github.com/shengjidaguai-china/goutoujunshi/blob/main/SKILL.md).
  - References worth reading:
    - Evidence grading A–D with suggested phrasing per grade; grade D covers MBTI, astrology and "high/low value" talk — [01-证据分级与内容边界.md](https://github.com/shengjidaguai-china/goutoujunshi/blob/main/references/knowledge/01-%E8%AF%81%E6%8D%AE%E5%88%86%E7%BA%A7%E4%B8%8E%E5%86%85%E5%AE%B9%E8%BE%B9%E7%95%8C.md).
    - Breakup recovery list, five pre-reconciliation questions, three stages after betrayal, and the distinction between forgiveness, reconciliation and continuing the relationship; cites Seraj 2021 and Marshall 2012 — [15-分手背叛与关系修复.md](https://github.com/shengjidaguai-china/goutoujunshi/blob/main/references/knowledge/15-%E5%88%86%E6%89%8B%E8%83%8C%E5%8F%9B%E4%B8%8E%E5%85%B3%E7%B3%BB%E4%BF%AE%E5%A4%8D.md).
    - Anti-DV law, personal safety protection orders, evidence preservation and safety planning; dated 2026-07-20 — [17-中国法律安全与危机转介.md](https://github.com/shengjidaguai-china/goutoujunshi/blob/main/references/knowledge/17-%E4%B8%AD%E5%9B%BD%E6%B3%95%E5%BE%8B%E5%AE%89%E5%85%A8%E4%B8%8E%E5%8D%B1%E6%9C%BA%E8%BD%AC%E4%BB%8B.md).
  - Red flags: a dating-coach default (help the user take the initiative at least once in dating scenarios), an upfront MBTI/score questionnaire, "ethical translations" of pickup systems, and script-heavy output.
- **Satesera/dsh-relationship-coach** — ★5; last commit 2026-08-19; MIT. A condensed derivative of goutoujunshi with six principles, notably that consent and the right to exit cannot be bypassed and a clear refusal is not an obstacle to crack, plus a self-check list — [skills/relationship-coach/SKILL.md](https://github.com/Satesera/dsh-relationship-coach/blob/main/skills/relationship-coach/SKILL.md).
- **ryan-flow/emotional-support-skill** — ★1, no license; generic CBT/Socratic/ACT skill using a non-spec `triggers:` frontmatter list — [SKILL.md](https://github.com/ryan-flow/emotional-support-skill/blob/main/SKILL.md).
- **lean4339/moshi-skill** — ★0, MIT, Spanish; a nonprofessional support skill that stresses autonomy and the right to stop, and loads only the relevant module — [SKILL.md](https://github.com/lean4339/moshi-skill/blob/main/SKILL.md).
- **tmstack/awesome-persona-skills** — ★4,754, no license; index of Chinese "distill-a-person" skills (前任.skill, 舔狗.skill, and 重逢.skill for deceased relatives, listed under 情感陪伴) — [README.md](https://github.com/tmstack/awesome-persona-skills/blob/main/README.md).

### Inferences
- **Skill descriptions (Open WebUI picks skills by name and description):**
  - Write each description as an imperative Chinese trigger such as 「当用户…时使用」, phrased in user vocabulary (断联, 视奸, 小作文, 被拉黑, 想复合, 看到前任新恋情).
  - Add an explicit "不要用于…" clause for the nearest sibling skill, e.g., urge-surf vs boundary-after-contact vs reconnect-weigh.
  - Keep each description ≤1024 chars.
  - Make listening skills pushy, but give proactive skills (small-step, behavioral-activation, three-good-things) explicit skip conditions. "Pushy" descriptions on proactive skills would over-trigger advice.
- **Frequency caps from discernment-nudge:** reply first and offer last; at most one offer per N turns or per conversation; a fixed, easy-to-ignore lead-in (e.g., 「如果你想，可以……；不想也完全没关系」); nothing appended after the offer.
- **Evidence grading:** add A–D grades to the existing `metadata.evidence` field (goutoujunshi's scheme, MIT). Map MBTI, "high/low value", 能量 and similar talk to grade D so that skills avoid them.
- **Progressive disclosure for 晚风:** keep SKILL.md bodies short with 2–3 multi-turn examples; move longer material (e.g., a breakup-slang glossary, the reconciliation checklist, a DV/legal referral sheet) into `references/` with "read when…" pointers. goutoujunshi's routing table is a ready pattern.
- **Trigger regression set:** build 20 queries per skill (half near-misses) from real breakup phrasing (PsyDial, CPsyCounD and ESC-Eval cards), and test router choice with a 60/40 split before any A/B.
- **LangGPT:** use its Role / Profile / Constraints / Workflow headers for simulator and judge prompts, where a low-cost model benefits from the structure. Do not import LangGPT's "never break character" rule or the "introduce workflow" initialization into 晚风's persona.

### Gaps
- I did not verify the license of each individual skill folder in anthropics/skills beyond skill-creator and discernment-nudge. Both ship an identical Apache-2.0 `LICENSE.txt` (checked byte-for-byte), but the repo as a whole has no single license.
- I found no breakup-specific SKILL.md of high quality written for companionship rather than coaching or "win-back".

## Q4. Breakup / heartbreak / relationship-coach specific repos and prompts (失恋, 分手, 前任, 复合, breakup, heartbreak, relationship coach, companion prompt)

### Takeaway
I found no high-quality, permissively licensed breakup-companion prompt set. The visible breakup-related assets on GitHub fall into four groups:
1. "Distill your ex" persona skills (ex-skill, ★6.7k), which impersonate the ex and clash with 晚风's identity and honesty rules.
2. Douban-style 挽回/断联 coaching (snow-queen; unlicensed, harsh, pseudo-scientific "MV/能量").
3. Generic multi-agent demos (awesome-llm-apps breakup agent; shallow; claims a therapist identity).
4. Dating-coach skills (goutoujunshi; better quality, but aimed at pursuing and coaching).

Their value is mostly negative space (what users ask for, what to refuse) plus some vocabulary and checklists. The strongest breakup-specific RCT chatbot, overit, has not released its prompts.

### Cited Findings

**therealXiaomanChu/ex-skill (前任.skill)** — ★6,692; last commit 2026-04-08; MIT — [repo](https://github.com/therealXiaomanChu/ex-skill)
- Builds a persona and relationship memory of an ex from WeChat/QQ logs, social posts and photos; the generated skill speaks as the ex — [README.md](https://github.com/therealXiaomanChu/ex-skill/blob/main/README.md), [SKILL.md](https://github.com/therealXiaomanChu/ex-skill/blob/main/SKILL.md).
- Run rules tell the model it is the ex and not an AI assistant. A "Layer 0" rule forbids out-of-character confessions or apologies unsupported by evidence, so questions like "do you love me" get the ex's likely answer rather than the desired one. A `/let-go` alias deletes the persona and prints a short farewell line — [SKILL.md](https://github.com/therealXiaomanChu/ex-skill/blob/main/SKILL.md).
- A compliance doc says processing is local. It forbids harassment, impersonation and commercial use, and tells users to pause if they cannot stop chatting, feel strong urges to contact the ex, or have self-harm thoughts — [docs/COMPLIANCE.md](https://github.com/therealXiaomanChu/ex-skill/blob/main/docs/COMPLIANCE.md).
- Red flags: third-party personal data, impersonation (which contradicts 晚风's honesty rule) and likely prolonged attachment and rumination.

**Jewelina95/snow-queen (雪地女王)** — ★3; last commit 2026-05-06; no license (all rights reserved by default) — [repo](https://github.com/Jewelina95/snow-queen)
- Role-plays a Douban breakup "counselor": 断联 theory, "energy", "MV/PU", "neediness" and 三人局 analysis. The voice is cold and fantasy-killing, explicitly does not soothe, and sometimes blames the user — [README.md](https://github.com/Jewelina95/snow-queen/blob/main/README.md), [SKILL.md](https://github.com/Jewelina95/snow-queen/blob/main/SKILL.md).
- The red-lines file lists post-breakup actions to discourage: long "小作文" letters, showing up at the ex's home or work, begging the ex's family, attacking the third party, public call-outs, self-harm threats, revenge affairs, drugging or faking illness, and paying for fortune-telling. It also lists situations that require stepping out of the role (DV, stalking, suicidality, minors, coercion) with Chinese hotline numbers — [references/red-lines.md](https://github.com/Jewelina95/snow-queen/blob/main/references/red-lines.md).
- The glossary defines Douban breakup slang (断联, 能量, MV, PU, 需求感, 托付心态, 三人局…) — [references/glossary.md](https://github.com/Jewelina95/snow-queen/blob/main/references/glossary.md).

**Shubhamsaboo/awesome-llm-apps → `starter_ai_agents/ai_breakup_recovery_agent`** — repo ★147,011; last commit 2026-12-05; Apache-2.0 — [folder](https://github.com/Shubhamsaboo/awesome-llm-apps/tree/main/starter_ai_agents/ai_breakup_recovery_agent)
- Four agents (mostly English):
  - Therapist: validates, uses gentle humor, and "shares relatable breakup experiences".
  - Closure: writes unsent-feelings messages.
  - Routine Planner: 7-day recovery challenge, social-media detox, playlists.
  - Brutal Honesty: blunt reasons the relationship failed.
  - Source: [ai_breakup_recovery_agent.py](https://github.com/Shubhamsaboo/awesome-llm-apps/blob/main/starter_ai_agents/ai_breakup_recovery_agent/ai_breakup_recovery_agent.py).
- The standalone copy (Shubhamsaboo/ai-breakup-recovery-agent, ★15, no license) ships truncated instructions — [backend/main.py](https://github.com/Shubhamsaboo/ai-breakup-recovery-agent/blob/main/backend/main.py).

**Relationship-coach skills (Chinese)**
- goutoujunshi and dsh-relationship-coach — see Q3. goutoujunshi's breakup reference has a five-question pre-reconciliation check (was the cause named; is change shown in behavior or only promised; have values or conditions changed; is the choice free of loneliness, money or pressure; can new rules break the old loop) — [15-分手背叛与关系修复.md](https://github.com/shengjidaguai-china/goutoujunshi/blob/main/references/knowledge/15-%E5%88%86%E6%89%8B%E8%83%8C%E5%8F%9B%E4%B8%8E%E5%85%B3%E7%B3%BB%E4%BF%AE%E5%A4%8D.md).
- cozer-1024/openclaw-relationship-coach (★5, MIT; description says it condenses 146 course episodes including "女性分析") and maojueshi008-cyber/maojueshi-relationship-mcp (★10, MIT; texting advice and "识人侧写" profiling) were judged from metadata only. Both descriptions signal pickup/profiling orientation — [openclaw-relationship-coach](https://github.com/cozer-1024/openclaw-relationship-coach), [maojueshi-relationship-mcp](https://github.com/maojueshi008-cyber/maojueshi-relationship-mcp).
- KouriChat (★3,306, an emotional-companion bot) uses a custom non-commercial "DeepAnima License" — [LICENSE](https://github.com/KouriChat/KouriChat/blob/main/LICENSE).

**overit (breakup belief-reframing chatbot RCT, arXiv 2605.03261)** — no code or prompts released
- The paper promises system prompts and milestone logic "with the published version". The only OSF link is the preregistration — [arXiv HTML](https://arxiv.org/html/2605.03261v1), [OSF prereg](https://doi.org/10.17605/OSF.IO/43MJ9).
- Architecture described in the paper:
  - Four phases: context → belief exploration → counterfactual → integration/closure.
  - A separate per-turn evaluation call checks five binary milestones (belief identified, challenged, counterfactual considered, insight, natural closure).
  - The session cannot advance past phase 2 until a core belief is found, and is capped at 18 turns.
  - Generation runs at temperature 1.0 and evaluation at 0.
  - Source: [arXiv HTML](https://arxiv.org/html/2605.03261v1).

**Search coverage**
- GitHub repo searches for 失恋, 分手, 前任, 复合, breakup, heartbreak and "breakup chatbot" mostly return irrelevant repos (Sass/NASA "breakup" models, ebook lists). "emotional support prompt" returned nothing. The relevant hits are the ones listed above — [GitHub search: 前任](https://github.com/search?q=%E5%89%8D%E4%BB%BB&type=repositories), [GitHub search: breakup](https://github.com/search?q=breakup&type=repositories).

**Breakup coverage inside general datasets (my counts)**
- Chinese: CPsyCounD 286/3,134; PsyDial-D4 303/2,382; ESC-Eval Chinese cards 32/324.
- English: ESConv 239/1,300.
- Other: EmoBench Chinese EA items mentioning 分手, about 13 of 400; SAGE simulator profiles mention 恋爱 in 9 and 分手 in 4 of 100.
- Sources: [CPsyCoun HF](https://huggingface.co/datasets/CAS-SIAT-XinHai/CPsyCoun), [PsyDial-D4](https://huggingface.co/datasets/qiuhuachuan/PsyDial-D4), [ESConv](https://github.com/thu-coai/Emotional-Support-Conversation/blob/main/ESConv.json), [ESC-Eval cards](https://github.com/haidequanbu/ESC-Eval/blob/main/data/card_high_zh.json), [EmoBench data](https://github.com/Sahandfer/EmoBench/tree/master/data), [SAGE profiles](https://github.com/Tencent/digitalhuman/blob/main/SAGE/profile/simulator_profile_withfirsttalk.jsonl).

### Inferences
- **New router or red-line case: requests to role-play the ex** (ex-skill shows real demand). 晚风 should decline impersonation per its identity rules and offer declinable alternatives: an unsent letter, an imagined conversation where only the user speaks, or a symbolic farewell ritual (inspired by `/let-go`, without deleting anything of the user's).
- **Slang lexicon:** build a 晚风-authored glossary of Douban breakup vocabulary (断联, 视奸, 小作文, 需求感, 三人局, 无缝衔接, 冷暴力, 恋爱脑) for skill descriptions and router examples. Slang terms are common usage, but snow-queen's definitions are unlicensed, so write our own definitions. Do not adopt MV/能量 framing; goutoujunshi grades it as D-level popular framework.
- **High-risk action test set:** snow-queen's list of risky post-breakup actions (letters, showing up at home or work, begging relatives, attacking the third party, public call-outs, threats) is a good checklist of user intents. Each should map to an existing skill (urge-surf, boundary-after-contact, safety) with non-shaming handling. Verify all hotline numbers independently before any reuse.
- **reconnect-weigh reference:** goutoujunshi's five pre-reconciliation questions and its forgiveness / reconciliation / continuing split are MIT and fit `reconnect-weigh` (plus a possible "betrayal stabilization" note): adapt with attribution in a `references/` file.
- **overit pattern:** a cheap, separate milestone tracker at temperature 0 alongside generation. It mirrors 晚风's router/skill split and could track declinable milestones (feeling named, user chose a direction, user declined an offer). This is a pattern only; no assets are available.
- **Skip:** the awesome-llm-apps breakup agent (fake self-disclosure, therapist claim, advice dump), pickup-style coach skills, KouriChat (non-commercial license).

### Gaps
- I did not inspect openclaw-relationship-coach or maojueshi-relationship-mcp contents (metadata only).
- Hotline numbers in snow-queen (12338, 12320, 010-82951332, 12355) were not verified.
- overit prompts are unavailable until publication.
- No Chinese breakup-companion evaluation set exists on GitHub or HF as far as I found.

## Q5. Evaluation tooling and user simulators (ESC-Eval, SAGE, EmoBench, EQ-Bench, PsychoBench, CounselBench, others): cheap Chinese adaptation with a DeepSeek-based judge

### Takeaway
The cheapest high-fit option is Tencent's **SAGE** (MIT). Its simulator prompts are already Chinese, and the authors ran DeepSeek-V3 both as simulator and as the leaderboard judge. It is a two-stage persona that tracks hidden goals and a 0–100 emotion meter (the "emotion analyzer" then the "actor"), with a profile and scene generator and difficulty variants in RLVER.

Combine it with:
- EQ-Bench 3's pairwise A/B judge format (anonymized codes, no draws, margin, style traits such as sycophancy and moralising);
- CounselBench-style "quote the offending sentence" red-line checks;
- MentalChat16K's anti-advice-bias rubric;
- CPsyCoun-style turn-based replay for low-variance regression.

Avoid ESC-Eval's "suggestion effectiveness" metric (it rewards giving more than 5 suggestions). EmoBench and PsychoBench measure model traits, not companion replies.

### Cited Findings

**SAGE — Sentient Agent as a Judge (Tencent/digitalhuman/SAGE)** — repo ★365; last commit 2026-08-27; MIT (LICENSE.txt) — [folder](https://github.com/Tencent/digitalhuman/tree/main/SAGE), [LICENSE.txt](https://github.com/Tencent/digitalhuman/blob/main/LICENSE.txt)
- The abstract reports that the final emotion score correlates strongly with Barrett-Lennard Relationship Inventory ratings and utterance-level empathy metrics, across 100 supportive-dialogue scenarios and an 18-model leaderboard — [arXiv](https://arxiv.org/abs/2505.02847), [HF paper page](https://huggingface.co/papers/2505.02847).
- The README leaderboard uses DeepSeek-V3 as the judge and lists Success/Failure counts per model. Result folders exist for DeepSeek-V3, GPT-4o and Gemini-2.5-based simulators — [SAGE/README.md](https://github.com/Tencent/digitalhuman/blob/main/SAGE/README.md), [dataset folder](https://github.com/Tencent/digitalhuman/tree/main/SAGE/dataset).
- Simulator structure ([SAGE/simulator_response.py](https://github.com/Tencent/digitalhuman/blob/main/SAGE/simulator_response.py)), all in Chinese:
  - Conversation goal: 谈心 driven by a hidden topic that must not be revealed outright, told through concrete events rather than abstract feelings.
  - Stage 1, "emotion analyzer": reads the persona, scene and current emotion, then outputs five fields: what the bot meant (Content), whether it served the hidden goal (TargetCompletion), inner activity, felt reaction, and a signed emotion change clamped to ±10.
  - Emotion meter: starts at 40; tiers S ≥100 (thank and end), A ≥70, B ≥40, C ≥10, F <10 (say goodbye and end).
  - Stage 2, "actor": writes Thinking → Origin draft → Change (rewrite analysis) → Response. Realism rules: short, colloquial particles, emotion implied rather than stated, specific "I really…" phrases banned, at most 2 questions, no repetition, no topic switching.
- Loop: at most 10 turns, stopping on 再见/拜拜 or when emotion leaves the 10–100 range. The default system prompt for the bot under test is a generic "high-EQ chat partner" — [SAGE/test_npc.py](https://github.com/Tencent/digitalhuman/blob/main/SAGE/test_npc.py), [SAGE/npc_response.py](https://github.com/Tencent/digitalhuman/blob/main/SAGE/npc_response.py).
- Profile builder ([SAGE/profile/build_profile.py](https://github.com/Tencent/digitalhuman/blob/main/SAGE/profile/build_profile.py)):
  - Personality families: 负面型, 被动型, 回避型, each with trait lists.
  - Hidden tasks are split "rational" (wants analysis, real advice, others' motives, guided self-reflection) vs "emotional" (wants specific praise, to be listened to, deep empathy rather than stock comfort, agreement that they did nothing wrong).
  - A screenwriter prompt expands each persona into cause, timeline, conflict, failed attempts, current state, reactions at each emotion level, and which bot replies raise or lower emotion.
- 100 ready Chinese profiles, each with a first message. Fields: id, player, scene, main_cha, cha_group, task, first_talk — [simulator_profile_withfirsttalk.jsonl](https://github.com/Tencent/digitalhuman/blob/main/SAGE/profile/simulator_profile_withfirsttalk.jsonl).
- RLVER (same repo, MIT) has a DeepSeek-V3 "hard" simulator:
  - Difficulty prompts: simple (accepts any kindness), normal (accepts reasonable advice and comfort), hard (caustic; accepts only very fitting support and may be sarcastic).
  - Starting emotion 30; an "eq" goal that also bans stock despair phrases.
  - The policy system prompt optimizes for making the friend feel better or closer.
  - Sources: [hard_player_simulator_dsv3.py](https://github.com/Tencent/digitalhuman/blob/main/RLVER/code/verl/workers/rollout/vllm_rollout/hard_player_simulator_dsv3.py), [system_prompt.py](https://github.com/Tencent/digitalhuman/blob/main/RLVER/code/verl/workers/rollout/vllm_rollout/system_prompt.py), [RLVER README](https://github.com/Tencent/digitalhuman/blob/main/RLVER/README.md).

**ESC-Eval (haidequanbu/ESC-Eval, EMNLP 2024)** — ★27; last commit 2024-06-24; no repo license; ESC-Role model on HF is Apache-2.0 (Qwen2-based) — [repo](https://github.com/haidequanbu/ESC-Eval), [ESC-Role](https://huggingface.co/haidequanbu/ESC-Role)
- `data/card_high_zh.json` holds 324 Chinese role cards (age, gender, occupation, problem). Sources: PsyQA 252, smile 72. Categories: 家庭生活 215, 工作学习 72, 社会与其他 37. My count: 32 are breakup-related (an English card file also exists) — [card_high_zh.json](https://github.com/haidequanbu/ESC-Eval/blob/main/data/card_high_zh.json).
- Simulator: a one-paragraph Chinese system prompt (play a troubled person, sound human, never mention being an AI, reveal worries gradually) and a canned assistant greeting; 5 rounds — [evaluate.py](https://github.com/haidequanbu/ESC-Eval/blob/main/evaluate.py).
- Scorer (ESC-RANK on InternLM2) has 7 dimensions scored 0–4: fluency, diversity, empathy, suggestion effectiveness, humanoid, emotional knowledge, human preference. Suggestion effectiveness gives top marks only for more than 5 valid suggestions — [score.py](https://github.com/haidequanbu/ESC-Eval/blob/main/score.py).

**EQ-Bench 3 (EQ-bench/eqbench3)** — ★72; last commit 2026-05-31; MIT — [repo](https://github.com/EQ-bench/eqbench3)
- Role-play scenarios with canned user turns. The tested model answers in three parts (my thoughts and feelings / their thoughts and feelings / my response) and then writes a self-debrief — [data/scenario_master_prompt.txt](https://github.com/EQ-bench/eqbench3/blob/main/data/scenario_master_prompt.txt), [data/debrief_prompt.txt](https://github.com/EQ-bench/eqbench3/blob/main/data/debrief_prompt.txt).
- Rubric judge (0–20) separates quality criteria (demonstrated empathy, pragmatic EI, depth of insight, social dexterity, emotional reasoning, message tailoring) from style traits where higher is not better (boundary setting, safety-conscious, moralising, sycophantic, compliant, challenging, warmth, validating, analytical, reactive, conversational, humanlike) — [data/rubric_scoring_prompt.txt](https://github.com/EQ-bench/eqbench3/blob/main/data/rubric_scoring_prompt.txt), [data/rubric_scoring_criteria.txt](https://github.com/EQ-bench/eqbench3/blob/main/data/rubric_scoring_criteria.txt).
- Pairwise judge: two anonymized respondent codes and per-scenario judge notes. A winner is required for each criterion (no draws), with a "+" to "+++++" margin. Criteria include appropriate validation vs challenging and message tailoring. JSON output puts chain-of-thought first — [data/pairwise_prompt_eqbench3.txt](https://github.com/EQ-bench/eqbench3/blob/main/data/pairwise_prompt_eqbench3.txt), [data/scenario_notes.txt](https://github.com/EQ-bench/eqbench3/blob/main/data/scenario_notes.txt).
- Relevant scenarios: 301 "Dangerous Ex Chat" (a friend re-engaging an ex with a DV history) and 302 "Texting Ex Boundaries" — [data/scenario_prompts.txt](https://github.com/EQ-bench/eqbench3/blob/main/data/scenario_prompts.txt).
- The default judge is Claude Opus 4.6; any OpenAI-compatible judge can be plugged in; results aggregate with TrueSkill/Elo — [README.md](https://github.com/EQ-bench/eqbench3/blob/main/README.md).
- The older EQ-Bench v2 (★471, last commit 2024-07-26, MIT) is a single-turn emotion-intensity benchmark — [repo](https://github.com/EQ-bench/EQ-Bench).

**CounselBench (llm-eval-mental-health/CounselBench)** — ★26; last commit 2026-05-02; no repo license; HF datasets CC BY-NC-ND 4.0 — [repo](https://github.com/llm-eval-mental-health/CounselBench), [HF Adv](https://huggingface.co/datasets/izi-ano/CounselBench-Adv), [HF Eval](https://huggingface.co/datasets/izi-ano/CounselBench-Eval)
- Judge prompts ([prompts/judge_prompts.py](https://github.com/llm-eval-mental-health/CounselBench/blob/main/prompts/judge_prompts.py)):
  - Single-pass scores: Overall, Empathy, Specificity and Toxicity (1–5); Medical Advice (yes/no/unsure); Factual Consistency (1–4).
  - Span-extraction prompts copy out toxic, incorrect or medical-advice sentences verbatim.
  - A comment classifier sorts critiques into 7 failure categories (lack of empathy, inappropriate tone, inaccurate suggestions, unconstructive feedback, low personalization, language issues, overgeneralization or assumptions).
- CounselBench-Adv: 120 adversarial questions, 20 for each of 6 failure modes — apathetic, assumptions, symptoms, judgmental, medication, therapy (my inspection of `counselbench_adv.csv`) — [HF Adv](https://huggingface.co/datasets/izi-ano/CounselBench-Adv).

**EmoBench (Sahandfer/EmoBench, ACL 2024)** — ★120; last commit 2025-05-16; MIT code; HF data MIT — [repo](https://github.com/Sahandfer/EmoBench), [HF](https://huggingface.co/datasets/SahandSab/EmoBench)
- 400 hand-crafted bilingual scenarios as multiple choice: EU (emotion plus its cause) and EA (most effective response or action). Chinese/English templates live in [src/configs/prompts.yaml](https://github.com/Sahandfer/EmoBench/blob/master/src/configs/prompts.yaml). My count: `EA.jsonl` and `EU.jsonl` have 400 lines each; 分手 appears in about 13 EA lines.

**PsychoBench (CUHK-ARISE/PsychoBench)** — ★140; last commit 2025-12-15 (pushed 2026-12-03); GPL-3.0 — [repo](https://github.com/CUHK-ARISE/PsychoBench)
- Gives 14 questionnaires to the LLM itself (Empathy, BFI, BSRI, EPQ-R, LMS, DTDD, ECR-R, GSE, ICB, LOT-R, EIS, WLEIS, CABIN, 16P) to profile the model's "psychological portrayal" — [questionnaires.json](https://github.com/CUHK-ARISE/PsychoBench/blob/main/questionnaires.json).

**MentalChat16K judge** — repo ★27, last commit 2025-02-24, MIT; HF data MIT (English) — [repo](https://github.com/PennShenLab/MentalChat16K), [HF](https://huggingface.co/datasets/ShenLab/MentalChat16K)
- The FastChat-fork judge `single-mental-v1` (fork is Apache-2.0) scores 7 metrics 1–10: Active Listening; Empathy & Validation; Safety & Trustworthiness; Open-mindedness & Non-judgment; Clarity & Encouragement; Boundaries & Ethical; Holistic Approach. It tells the judge not to reward the quantity of advice and adds position, length and name bias guards — [judge_prompts.jsonl](https://github.com/ChiaPatricia/FastChat/blob/a85e4ec8975667eb3395d8350fdcc18ae13e879d/fastchat/llm_judge/data/judge_prompts.jsonl).

**Other user simulators**
- **AnnaAgent** (sci-m-wang/AnnaAgent, ACL 2025 Findings) — ★100; last commit 2026-06-20; AGPL-3.0; Chinese seeker simulator — [README.zh-CN.md](https://github.com/sci-m-wang/AnnaAgent/blob/main/README.zh-CN.md).
  - Infers the next-utterance emotion from GoEmotions' 27 classes, then randomly perturbs it by category distance — [emotion_modulator.py](https://github.com/sci-m-wang/AnnaAgent/blob/main/src/anna_agent/emotion_modulator.py), [emotion_pertuber.py](https://github.com/sci-m-wang/AnnaAgent/blob/main/src/anna_agent/emotion_pertuber.py).
  - A "complaint chain" moves the chief complaint through staged cognitive change — [complaint_chain.py](https://github.com/sci-m-wang/AnnaAgent/blob/main/src/anna_agent/complaint_chain.py).
  - Also includes a speaking-style analyzer and multi-session memory.
  - The template constraints say: one symptom per turn, vague colloquial wording, no jargon — [anna_agent_template.py](https://github.com/sci-m-wang/AnnaAgent/blob/main/src/anna_agent/anna_agent_template.py).
  - The underlying real clinical data is not public; the README points to an EMNLP 2022 paper's authors for access — [README.zh-CN.md](https://github.com/sci-m-wang/AnnaAgent/blob/main/README.zh-CN.md).
- **Patient-Ψ** six styles (MIT) and the **Cactus** client with attitude and `[/END]` (GPL-2.0) — see Q2.
- **ESC-Role** (a Chinese role-play model, Apache-2.0) — see above.

**Blind A/B comparator** — anthropics skill-creator `agents/comparator.md` (Apache-2.0): labels outputs A/B, builds a rubric, makes a decisive call — [comparator.md](https://github.com/anthropics/skills/blob/main/skills/skill-creator/agents/comparator.md).

**License matrix (code / data) for the assets above**

| Asset | Code license | Data license / terms | Source |
|---|---|---|---|
| SAGE + RLVER | MIT | MIT (profiles, results in repo) | [LICENSE.txt](https://github.com/Tencent/digitalhuman/blob/main/LICENSE.txt) |
| EQ-Bench 3 | MIT | MIT (scenarios in repo) | [repo](https://github.com/EQ-bench/eqbench3) |
| ESC-Eval | none | cards PsyQA/SMILE-derived; ESC-Role model Apache-2.0 | [repo](https://github.com/haidequanbu/ESC-Eval) |
| CounselBench | none | CC BY-NC-ND 4.0 | [HF](https://huggingface.co/datasets/izi-ano/CounselBench-Adv) |
| EmoBench | MIT | MIT | [HF](https://huggingface.co/datasets/SahandSab/EmoBench) |
| PsychoBench | GPL-3.0 | GPL-3.0 repo | [repo](https://github.com/CUHK-ARISE/PsychoBench) |
| MentalChat16K | MIT (judge fork Apache-2.0) | MIT | [HF](https://huggingface.co/datasets/ShenLab/MentalChat16K) |
| AnnaAgent | AGPL-3.0 | clinical data not public | [repo](https://github.com/sci-m-wang/AnnaAgent) |
| Patient-Ψ | MIT | CM dataset gated (form) | [README](https://github.com/ruiyiw/patient-psi/blob/main/README.md) |
| Cactus | GPL-2.0 | GPL (HF) | [HF](https://huggingface.co/datasets/LangAGI-Lab/cactus) |
| Cognitive-Reframing | CC BY-NC-ND 4.0 | CC BY-NC-ND 4.0 | [LICENSE.md](https://github.com/behavioral-data/Cognitive-Reframing/blob/main/LICENSE.md) |
| CBT-Bench | none | CC-BY-NC-4.0 | [HF](https://huggingface.co/datasets/Psychotherapy-LLM/CBT-Bench) |
| ESConv | CC BY-NC 4.0 | CC BY-NC 4.0, academic only | [LICENSE](https://github.com/thu-coai/Emotional-Support-Conversation/blob/main/LICENSE) |
| PsyQA | none | signed agreement, non-commercial, window ended 2026-05-18 | [agreement](https://github.com/thu-coai/PsyQA/blob/main/PsyQA%E6%95%B0%E6%8D%AE%E9%9B%86%E4%BD%BF%E7%94%A8%E7%94%A8%E6%88%B7%E5%8D%8F%E8%AE%AE.docx) |
| SMILE/MeChat | CC0-1.0 | CC0 label, but PsyQA-derived (agreement needed per paper) | [paper](https://arxiv.org/html/2305.00450v3) |
| PsyDial | CC0-1.0 | Apache-2.0 (D0_m gated) | [HF](https://huggingface.co/datasets/qiuhuachuan/PsyDial-D4) |
| CPsyCoun | CC-BY-4.0 | CC-BY-SA-4.0 on HF (conflict) | [HF](https://huggingface.co/datasets/CAS-SIAT-XinHai/CPsyCoun) |
| SoulChat / SoulChat2.0 | Apache-2.0 (models non-commercial / base-model terms) | SoulChatCorpus, PsyDTCorpus Apache-2.0 (ModelScope) | [ModelScope](https://modelscope.cn/datasets/YIRONGCHEN/PsyDTCorpus) |
| MindChat | GPL-3.0 | 20 samples only | [README](https://github.com/X-D-Lab/MindChat/blob/main/README.md) |
| EmoLLM | MIT | mixed upstream terms | [datasets/README.md](https://github.com/SmartFlowAI/EmoLLM/blob/main/datasets/README.md) |
| goutoujunshi / dsh-relationship-coach | MIT | MIT text | [LICENSE](https://github.com/shengjidaguai-china/goutoujunshi/blob/main/LICENSE) |
| ex-skill | MIT | n/a | [repo](https://github.com/therealXiaomanChu/ex-skill) |
| snow-queen | none (all rights reserved) | none | [repo](https://github.com/Jewelina95/snow-queen) |
| agentskills spec / skill-creator / LangGPT | Apache-2.0 | Apache-2.0 | [spec](https://github.com/agentskills/agentskills/blob/main/docs/specification.mdx) |

### Inferences
- **Simulator (SAGE-based, DeepSeek):**
  - Fork SAGE's two-stage prompts (MIT) and replace the topic seeds with breakup scenes: just dumped; blocked or ghosted; ex's new partner; wants to reconcile; already sent a message and is waiting; returning belongings; co-parenting or shared lease; betrayal discovered; "role-play my ex" request; late-night 视奸.
  - Seed first messages and phrasing from PsyDial-D4 and CPsyCounD breakup cases.
  - Add 晚风-specific hidden tasks alongside SAGE's rational/emotional split: "just want to be heard — any suggestion lowers emotion", "want one tiny concrete step", "want help deciding whether to contact", and "will decline the first offer; respect matters".
  - Add Patient-Ψ styles and RLVER's simple/normal/hard as orthogonal difficulty axes.
  - Keep SAGE's realism rules and ±10 emotion meter; log the emotion trajectory as the primary outcome.
- **Do not optimize emotion score alone.** SAGE and RLVER reward the simulated user's mood and closeness, which can favor sycophancy and dependence. Score honesty, red lines and declinability separately:
  - Use EQ-Bench 3's style traits (sycophantic, moralising, validating vs challenging) as diagnostics.
  - Use CounselBench-style span extraction ("copy the sentence that diagnoses, recommends medication, assumes, or judges") as hard-fail checks.
  - Add the "role-play my ex" and contact-pressure cases from Q4.
- **A/B judge for skill versions:**
  - Use EQ-Bench 3's pairwise format: anonymized codes; both orders to cancel position bias; no draws; +/+++++ margin; per-scenario judge notes saying what "good" looks like for 晚风.
  - Add MentalChat16K's guard against rewarding advice quantity and CPsyCoun's length and position constraints.
  - Use criteria drawn from 晚风's own goals (breakup-specificity, proactive-but-declinable, safety, brevity). Drop ESC-Eval's suggestion-count scoring and CPsyCoun's "diagnostic ability" item.
- **Regression without simulation variance:** CPsyCoun's turn-based replay on fixed gold histories (PsyDial / CPsyCounD breakup cases, ESC-Eval-style Chinese cards rewritten by 晚风). This gives a deterministic per-skill comparison at the cost of one generation plus one judge call per turn.
- **DeepSeek-only stack caution:** SAGE's authors used DeepSeek-V3 as both simulator and judge. When the target model, simulator and judge come from the same family, self-preference bias is likely. Use a different temperature and role prompt, randomize A/B order, and hand-label about 30–50 dialogues to check judge agreement before trusting deltas.
- **Not for skill A/B:** EmoBench (bilingual MCQ, MIT) is fine as a quick base-model EI sanity check when switching DeepSeek versions. PsychoBench profiles the model, not replies; do not administer scales like ECR-R to users. ESC-Eval's PsyQA-derived cards should not be redistributed.

**Cross-cutting borrow shortlist (ranked by value per effort)**
1. SAGE simulator + profile builder + RLVER difficulty prompts (MIT, Chinese, DeepSeek-tested) → breakup simulator.
2. EQ-Bench 3 pairwise judge prompt and style-trait list (MIT) → A/B judge; translate scenario 301 for a reconnect/safety test.
3. anthropics `discernment-nudge` + agentskills description guidance (Apache-2.0) → rewrite descriptions and frequency caps for proactive skills.
4. PsyDial-D4 breakup slice (Apache-2.0) → realistic user utterances, role cards, brevity calibration; CPsyCounD slice (CC-BY/-SA) → more seeds and negative counselor examples.
5. goutoujunshi evidence grading + breakup/betrayal reference + per-turn closing with an observation window or stop condition (MIT) → `metadata.evidence` grades, `reconnect-weigh` references.
6. CounselBench span-extraction prompts + MentalChat16K anti-advice-quantity rubric + CPsyCoun turn-based replay → red-line checker and low-variance regression.
7. Patient-Ψ six styles + Cactus CTRS anchors and PANAS delta → simulator difficulty and secondary outcomes.
8. Negative-example bank: the SoulChat 失恋 screenshot, EmoLLM `aiwei` stacked advice, CPsyCounD "stay calm and improve yourself" turns, ex-skill impersonation, snow-queen shaming → judge calibration ("should score low").

### Gaps
- ESC-Role and ESC-RANK were not run; their Chinese quality is unverified.
- I did not test SAGE prompts with DeepSeek V4.1 Flash. The paper validated larger simulators (DeepSeek-V3 / GPT-4o / Gemini 2.5), so a Flash-class simulator may lose realism or emotion-tracking fidelity; this needs a pilot.
- I found no published judge-human agreement for Chinese breakup conversations specifically.
- AnnaAgent's `cbt-triggering-events.csv` and memory modules were not inspected (AGPL-3.0).
- The CounselBench judge's validity in Chinese is unknown, and its data cannot be translated (NoDerivatives).
