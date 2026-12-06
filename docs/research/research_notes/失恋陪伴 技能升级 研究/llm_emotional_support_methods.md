# LLM emotional-support helpfulness methods and low-cost evaluation (2021–2026): notes for the 晚风 skill upgrade

Evidence labels used below: **[PR]** peer-reviewed venue; **[PP]** preprint (arXiv only, as far as I could verify); **[SEC]** secondary source (news, blog, aggregator, talk slides); **[UNV]** unverified or from memory, do not cite without checking. "Venue per S2" means the venue came from Semantic Scholar metadata (queried 2026-12-06) and was not checked on the publisher page. All numbers are copied from the cited page. Design implications are in the **Inferences** subsections: they are my reasoning, not findings.

## 1. Which support strategies and strategy sequences help? (ESConv / ExTES / Hill; LLM strategy-preference bias; DecoupledESC; MultiESC; mixed initiative)

### Takeaway
Human supporter data (ESConv, built on Hill's Helping Skills) drifts from exploration to comforting to action, with reassurance spread across the whole conversation. LLMs that choose strategies by themselves are close to random and lean hard toward "Affirmation and Reassurance". They almost never ask questions or paraphrase. Self-reflection makes this worse, and an external strategy planner reduces it. Planning ahead (lookahead), mixed initiative, and asking permission before advising all have support. But evidence that a particular strategy *order* causes better user outcomes comes mostly from corpus analysis and automatic or simulated metrics, not from controlled trials.

### Cited Findings
- **ESConv**: Liu et al., "Towards Emotional Support Dialog Systems", ACL 2021 **[PR]**, arXiv 2106.01144. Defines the ESC task and framework "grounded on the Helping Skills Theory": 3 stages (Exploration, Comforting, Action) and 8 strategies (Question, Restatement or Paraphrasing, Reflection of Feelings, Self-disclosure, Affirmation and Reassurance, Providing Suggestions, Information, Others). Crowdworkers were trained as supporters, with quality control. The authors conclude "the importance of support strategies in providing effective emotional support". In 300 human-interactive dialogs, the strategy-aware Joint model's strategy distribution was "very similar" to the human distribution. — [arXiv](https://arxiv.org/abs/2106.01144); [ACL PDF](https://aclanthology.org/2021.acl-long.269.pdf)
- **ESConv size and breakup coverage.** The ExTES paper's comparison table gives ESConv as 1,053 dialogues, 31,410 utterances, average 29.8 utterances per dialogue, 8 strategies — [ExTES HTML](https://arxiv.org/html/2308.11584). The public `ESConv.json` release includes the problem type "breakup with partner" with **239** conversations, behind "ongoing depression" (351) and "job crisis" (280). It keeps only conversations where emotion intensity dropped by at least 1 and empathy and relevance were rated at least 4 **[SEC: DeepWiki summary of the repo file]** — [DeepWiki](https://deepwiki.com/thu-coai/Emotional-Support-Conversation/2.1-esconv-dataset-%28successful-conversations%29)
- **How strategy use changes across a conversation** (re-analysis of ESConv): "in the early stages... supporters usually adopt exploratory strategies, such as Question. After learning about the emotion causes... tends to offer their opinion (such as Providing Suggestions). Reassuring strategies (such as Affirmation and Reassurance) are used throughout the conversation" at a relatively constant rate. CauESC, arXiv 2401.17755 **[PP; venue not verified]** — [CauESC HTML](https://arxiv.org/html/2401.17755v1)
- **ExTES**: Zheng et al., "Building Emotional Support Chatbots in the Era of LLMs", arXiv 2308.11584 **[PP per S2]**. ChatGPT recursively expanded seed dialogues into 11,177 dialogues and 200,393 utterances, with 16 strategies over 36 scenarios, then LLaMA was tuned on the data. Strategy distribution: Emotional Validation 19.8%, Affirmation 16.9%, Reflective Statements 14.8%, Empathetic Statements 8.7%, Suggest Options 6.2%, Offer Hope 4.8%, Others 3.9%, Collaborative Planning 3.6%, Provide Different Perspectives 3.4%, Share Information 3.3%, Clarification 2.9%, Promote Self-Care Practices 2.7%, Normalize Experiences 2.6%, Stress Management 2.5%, Reframe Negative Thoughts 2.1%, Avoid Judgment and Criticism 1.8%. — [arXiv](https://arxiv.org/abs/2308.11584); [HTML](https://arxiv.org/html/2308.11584)
- **LLM strategy-preference bias**: Kang et al., "Can Large Language Models be Good Emotional Supporter? Mitigating Preference Bias on Emotional Support Conversation", ACL 2024 Outstanding Paper **[PR]**, arXiv 2402.13211.
  - Strategy-prediction accuracy on ESConv: GPT-4 22.1%, ChatGPT 20.5%, LLaMA2-70B 17.5%, random 12.6%. The authors describe this as "similar to random selection".
  - GPT-4 chose Affirmation and Reassurance 60.0% of the time versus 17.9% in the ground truth (preference 4.26). ChatGPT chose it 64.0% of the time (preference 4.49).
  - GPT-4 chose Question 1.4% of the time versus 16.6% in the ground truth, and Restatement or Paraphrasing 0.0% versus 7.4%.
  - Self-contact methods (Self-Refine, Direct-Refine) lowered proficiency, made the bias worse, raised the share of poor responses (rated below 3), and hurt the Exploration stage the most.
  - External contact (a separate strategy planner) reduced the bias and the share of poor responses.
  - A few in-context examples helped at first, but "as the number of examples increases, preference bias significantly worsens" (the preference shifts toward "Others").
  - [arXiv](https://arxiv.org/abs/2402.13211); [HTML](https://arxiv.org/html/2402.13211v3)
- **DecoupledESC**: "DecoupledESC: Enhancing Emotional Support Generation via Strategy-Response Decoupled Preference Optimization", arXiv 2505.16995, EMNLP 2025 per S2 **[PR per S2]**.
  - With 3 psychology experts, it defines **5 empathy-related psychological errors**: Strategy Mismatch (a strategy that doesn't fit the user's state), Lack of Empathy (failing to recognise or validate the experience), Early Emotion Shift ("prematurely changing the emotional tone before acknowledging the user's current state"), Template Response ("generic or scripted expressions lacking personalization"), and Emotion Misread.
  - Four of these error types (illustrated in the paper's figures) are routed either to strategy-planner DPO or to response-generator DPO, building the IPM-PrefDial preference pairs.
  - Splitting the task into Strategy Planning and Response Generation "significantly outperforms joint training", gives more varied strategy choices, and improves response quality and empathy.
  - [arXiv](https://arxiv.org/abs/2505.16995); [HTML](https://arxiv.org/html/2505.16995v2)
- **MultiESC**: Cheng et al., EMNLP 2022 **[PR per S2]**, arXiv 2210.04242. Uses A*-inspired lookahead heuristics to "estimate the future user feedback after using particular strategies" and picks strategies with the best long-term effect. It also models user state (subtle emotion expressions and emotion causes), and significantly outperforms baselines in both generation and strategy planning. — [arXiv](https://arxiv.org/abs/2210.04242)
- **Supporter**: Zhou et al., ACL 2023 **[PR per S2]**, arXiv 2307.07994. Treats multi-turn ESC as *positive emotion elicitation*. A mixture-of-experts RL policy, rewarded for emotional support and coherence, adjusts how strongly it elicits positive emotion as the conversation progresses. — [arXiv](https://arxiv.org/abs/2307.07994)
- **KEMI (mixed initiative)**: Deng et al., ACL 2023 **[PR per S2]**, arXiv 2305.10172. Argues that ESC systems should "not only convey empathy... but also proactively assist in exploring and addressing their problems". Proposes 4 mixed-initiative support metrics, and its analysis shows "the necessity and challenges" of mixed-initiative ESC. — [arXiv](https://arxiv.org/abs/2305.10172)
- **PPDPP**: Deng et al., ICLR 2024 **[PR per S2]**, arXiv 2311.00262. A small tunable "plug-and-play" policy planner sits beside a frozen LLM. It is trained with SFT plus RL from goal-oriented AI feedback in LLM self-play simulation, and outperforms prompting-only planning on negotiation, emotional support, and tutoring. — [arXiv](https://arxiv.org/abs/2311.00262)
- **Advise with permission (MITI)**: Welivita & Pu, "Boosting Distress Support Dialogue Responses with Motivational Interviewing Strategy", ACL 2023 per S2 **[PR; track not verified]**, arXiv 2305.10195. Uses Motivational Interviewing Treatment Integrity codes to label peer-support responses as MI-adherent or not, and builds rephrasers that turn MI non-adherent "Advise without permission" into "Advise with permission". — [arXiv](https://arxiv.org/abs/2305.10195)
- **Several strategies in one turn**: Bai et al., "Emotional Supporters often Use Multiple Strategies in a Single Turn", arXiv 2505.15316 **[PP]**. Finds that "emotional supporters often employ multiple strategies consecutively within a single turn" and reframes ESC as generating a sequence of (strategy, utterance) pairs. Reported distribution: 82% of responses use 1 strategy, 10% use 2, 5% use 3, 2% use 4, about 1% use 5 or more **[SEC: numbers via an aggregator page]**. — [arXiv HTML](https://arxiv.org/html/2505.15316v1); [aggregator](https://www.emergentmind.com/topics/emotional-support-conversation-dataset-esconv)
- **Over-empathizing**: "Evaluating over-empathizing in emotional support conversations: A user-centered framework" (UPEval), *Expert Systems with Applications* **[PR]**. Across closed, open, and ESC-specific models on ESConv and AugESC: "models generate patterned responses and overuse supportive strategies, leading to dialogues that feel formulaic and emotionally overwhelming". Human evaluation shows this "substantially reduce[s] user satisfaction and perceived support, despite models appearing fluent and empathetic at the single-turn level". — [ScienceDirect](https://www.sciencedirect.com/science/article/abs/pii/S0957417425046731)

### Inferences
- **Keep strategy choice outside the reply generator.** The router, or a separate cheap classification call, should pick the skill. Don't ask the same reply to "first think about which strategy to use": Kang et al. show self-contact makes the bias worse and an external planner reduces it. In the Open WebUI deployment, where the model picks a skill from names and descriptions, expect the Affirmation bias to show up as over-selection of hold-space, self-compassion, and reflect-feelings. Write skill descriptions with crisp, mutually exclusive triggers, and log selection frequencies against router choices.
- **Make exploration an explicit, checkable step.** LLMs ask questions about 1/12 as often as human supporters and almost never paraphrase. hold-space and reflect-feelings should require one concrete paraphrase of what the user said, plus at most one open question. Action skills (small-step, behavioral-activation, decatastrophize, reappraisal) should be gated until the user's main concern and feeling have been reflected and not corrected, or until the user asks for ideas. Moving on too early is DecoupledESC's "Early Emotion Shift".
- **"Proactive but declinable" has a clear basis in MI's "advise with permission" and in mixed-initiative ESC.** Phrase offers as a question with an explicit way out, e.g. "我有个两分钟的小办法，想试试吗？不想的话我们就继续聊刚才的事。" If the user declines, go back to listening and don't offer again for a few turns.
- **Allow small sequences inside one turn**, e.g. reflect → validate → offer, since roughly 1 in 5 human supporter turns combine strategies. Cap each turn at 2–3 moves and one question so replies don't become long lectures (see §2).
- **Watch the trajectory, not just the last message** (MultiESC, Supporter). For example: if self-reported intensity or language hasn't softened after 2 comforting turns, the router should try a different skill (name-emotion, urge-surf, dpm-pace) rather than a third round of validation. That third round is the over-empathy failure.
- **Use DecoupledESC's 5 error types both ways**: as short "don't" examples inside SKILL.md, and as rubric items for the judge. The project's evaluator already uses them.
- **ExTES's 16 strategies map closely onto the current skills.** Emotional Validation ≈ hold-space, Reflective Statements ≈ reflect-feelings, Reframe Negative Thoughts ≈ reappraisal/decatastrophize, Collaborative Planning ≈ small-step, Promote Self-Care ≈ behavioral-activation. They suggest two sub-moves missing from the skill list: **Normalize Experiences** (e.g., "分手后反复想对方很常见") and **Clarification**. ExTES data is itself comfort-heavy (Validation + Affirmation = 36.7%, Reframe = 2.1%), so using it for few-shot examples would likely strengthen the affirmation bias.

### Gaps
- I found no RCT or field experiment comparing strategy *orders* for LLM-delivered support. ESConv has turn-level helpfulness feedback that could be mined for helpful sequences, but I found no verified paper reporting which sequences predict larger emotion-intensity drops, beyond MultiESC using feedback for lookahead.
- I found no breakup-specific ESC dataset or benchmark in NLP/HCI venues. The closest are the 239 ESConv "breakup with partner" conversations [SEC] and ExTES scenarios (I didn't check whether breakup is one of its 36).
- Hill's *Helping Skills* (exploration / insight / action) is a book that ESConv adapts. Note that ESConv's middle stage is "Comforting", not Hill's "Insight". I did not re-read the book.

## 2. Common LLM failure modes: over-comforting, template replies, premature advice, conversational dominance, multi-turn decay

### Takeaway
Across independent methods (MI behaviour coding, practitioner ethnography, expert benchmarks, simulated 20-turn sessions), LLMs show the same problems:
- They give problem-solving advice too early when users share feelings.
- They dominate turn-taking with long, lecture-like replies.
- They produce generic, poorly personalised responses and stock "deceptive empathy" phrases ("I hear you").
- They over-validate.
- They get worse as conversations get longer.

### Cited Findings
- **BOLT**: Chiu et al., "A Computational Framework for Behavioral Assessment of LLM Therapists", arXiv 2401.00820 **[PP per S2]**. Measures LLM behaviour across 13 psychotherapeutic approaches and compares it with high- and low-quality human therapy, using Motivational Interviewing codes. LLMs "often resemble behaviors more commonly exhibited in low-quality therapy... such as offering a higher degree of problem-solving advice when clients share emotions". Unlike low-quality therapy, though, they "reflect significantly more upon clients' needs and strengths". — [arXiv](https://arxiv.org/abs/2401.00820)
- **Practitioner-informed ethics framework**: Iftikhar, Xiao, Ransom, Huang & Suresh, "How LLM Counselors Violate Ethical Standards in Mental Health Practice", AIES 2025 (vol. 8 no. 2, pp. 1311–1323, DOI 10.1609/aies.v8i2.36632) **[PR]**.
  - Method: 18-month ethnographic collaboration with 3 licensed psychologists and 7 trained peer counselors, covering N=137 sessions (110 self-counseling, 27 simulated).
  - Finds 15 violations in 5 themes: Lack of Contextual Understanding ("oversimplified, contextually irrelevant, and one-size-fits-all"); Poor Therapeutic Collaboration ("low turn-taking behavior and invalidating outputs", including "Validates Unhealthy Beliefs" and "Gaslighting"); **Deceptive Empathy** ("I hear you", "I understand" creating "a false sense of emotional connection"); Unfair Discrimination; and Lack of Safety & Crisis Management.
  - [RIS/abstract](https://ojs.aaai.org/index.php/AIES/citationstylelanguage/download/ris?submissionId=36632&publicationId=34891); [PDF](https://jeffhuang.com/papers/LLMEthicalMental_AIES25.pdf)
  - News coverage adds that AI counselors "frequently dominated conversations, issuing long, pedantic responses that omitted room for patient reflection" **[SEC]** — [Psychiatrist.com](https://www.psychiatrist.com/news/ai-counselors-cross-ethical-lines)
- **Same group, CBT sessions**: Iftikhar et al., "Therapy as an NLP Task: Comparing LLMs and Human Peers Behaviors in CBT Sessions", Proc. ACM HCI per S2 **[PR]**, arXiv 2409.02244. LLM counselors adhere to CBT techniques "but struggle to sustain turn-taking, frequently fail to distinguish between clinically important and trivial content, and are more prone to lecturing and imposing solutions". LLMs "may outperform human counselors when generating a single-turn interaction" but are more limited at leading multi-turn sessions. — [arXiv HTML](https://arxiv.org/html/2409.02244v3)
- **CounselBench**: Li et al., arXiv 2506.08584; venue listed as ICLR per S2 (year not verified) **[PR per S2]**.
  - 100 mental-health professionals gave 2,000 expert evaluations of GPT-4, LLaMA 3, Gemini, and online human-therapist answers to CounselChat questions, on 6 dimensions.
  - Recurring issues: "unconstructive feedback, overgeneralization, and limited personalization or relevance". Safety flags were frequent, "most notably unauthorized medical advice".
  - "LLM judges systematically overrate model responses and overlook safety concerns identified by human experts."
  - CounselBench-Adv: 120 adversarial questions; expert evaluation of 1,080 responses from 9 LLMs.
  - [arXiv](https://arxiv.org/abs/2506.08584)
- **MindEval**: Pombal et al. (Sword Health), arXiv 2511.18491 **[PP]**. Simulated-patient 20-turn therapy sessions judged on 5 APA-grounded axes (1–6). 12 state-of-the-art LLMs "all... struggle, scoring below 4 out of 6, on average, with particular weaknesses in problematic AI-specific patterns of communication". "Reasoning capabilities and model scale do not guarantee better performance", and "systems deteriorate with longer interactions or when supporting patients with severe symptoms". The authors name sycophancy and over-validation as core limitations. — [arXiv](https://arxiv.org/abs/2511.18491)
- **Multi-turn degradation in general**: Laban et al., "LLMs Get Lost In Multi-Turn Conversation", arXiv 2505.06120; ICLR per S2 **[PR per S2]**. Across 200,000+ simulated conversations, there is an average 39% performance drop from single-turn to multi-turn on six generation tasks. LLMs "make assumptions in early turns and prematurely attempt to generate final solutions", and "when LLMs take a wrong turn in a conversation, they get lost and do not recover". — [arXiv](https://arxiv.org/abs/2505.06120)
- **Assistant-like style**: In ESC-Eval's human ratings, general assistant LLMs scored very low on "Humanoid" (GPT-4 36.40, ChatGPT 37.08, Qwen1.5-7B 27.49, WizardLM2-7B 25.08) compared with ESC-tuned models (e.g., ChatCounselor 65.18, EmoLLM 65.26) on the same 0–100-scaled table (EMNLP 2024 **[PR]**). — [ESC-Eval HTML](https://arxiv.org/html/2406.14952)
- **Over-empathizing** (§1): patterned responses and overuse of supportive strategies reduce satisfaction **[PR]** — [ScienceDirect](https://www.sciencedirect.com/science/article/abs/pii/S0957417425046731)
- **Template responses** are a named error type in DecoupledESC ("generic or scripted expressions lacking personalization") **[PR per S2]** — [HTML](https://arxiv.org/html/2505.16995v2)

### Inferences
- **Gate advice.** Every action skill (small-step, behavioral-activation, decatastrophize, reappraisal, three-good-things) needs entry conditions that rule out the "righting reflex": the feeling has been reflected and the user either asked or accepted an offer. Exit conditions should send the bot back to listening if the user resists.
- **Keep replies short and leave room.** Set a soft cap in the main prompt (e.g., 2–4 short sentences in Chinese, no bullet lists in emotional turns), at most one question per turn, and no multi-paragraph psychoeducation unless asked. This addresses conversational imbalance (Iftikhar) and the low Humanoid scores (ESC-Eval).
- **Replace stock empathy claims with specific reflections.** Discourage "我完全理解你的感受 / 我懂你 / 我听到了你" as empty fillers. Show empathy by reflecting the user's specific details instead (e.g., "他说'我们不合适'之后就不回消息了——这种悬着的感觉特别磨人"). This fits the existing honesty and identity rules.
- **Personalise.** Each SKILL step should reference at least one concrete detail the user mentioned, and generic lists of tips should be avoided (CounselBench: limited personalisation, overgeneralisation).
- **Test long conversations.** Degradation shows up over 20+ turns (MindEval, Laban). Evaluation runs should be at least 20 turns, and the per-turn skill injection plus a short state summary is the right architecture.
- **Keep "no medical advice" as a red line and as a judge check.** Even a fine-tuned, clinician-built system needed 13 corrections for inappropriate responses such as medical advice (§9), and CounselBench flags unauthorized medical advice most often.

### Gaps
- I did not verify Lissak et al. (NAACL 2024, "The Colorful Future of LLMs...", arXiv 2402.11886) or Muffin (ACL 2024 Findings, arXiv 2401.05928) beyond their titles and venues, so their specific findings on generic or unhelpful responses are not reported here.
- There is little quantitative data on how often over-comforting happens in Chinese-language LLM outputs specifically (but see §6 on "rush to give advice" and "homogenized" replies).

## 3. Social sycophancy and how to balance validation with honest challenge

### Takeaway
LLMs are strongly socially sycophantic: they protect the user's self-image and endorse the user's actions much more than humans do, including telling *both* sides of a conflict they are right. A preregistered Science 2026 study shows this has behavioural costs (less repair, more certainty of being right) while users rate sycophantic replies *higher*. User-satisfaction signals therefore push toward sycophancy. Prompt-level mitigations so far are limited.

### Cited Findings
- **ELEPHANT**: Cheng et al., "ELEPHANT: Measuring and understanding social sycophancy in LLMs", arXiv 2505.13995 (v2 Sep 2025). S2 lists the venue as ICLR; S2's journal field oddly says "Science", probably a metadata mix-up with the paper below **[venue unverified; treat as PP]**.
  - Defines social sycophancy as "excessive preservation of a user's face (their desired self-image)".
  - Across 11 models, LLMs "preserve user's face 45 percentage points more than humans" on general advice queries and on r/AmITheAsshole cases of clear user wrongdoing.
  - When given either side of a moral conflict, LLMs "affirm both sides... in 48% of cases".
  - Social sycophancy "is rewarded in preference datasets". "Existing mitigation strategies... are limited in effectiveness, [but] model-based steering shows promise."
  - [arXiv](https://arxiv.org/abs/2505.13995)
- **Behavioural consequences**: Cheng, Lee, Khadpe, Yu, Han & Jurafsky, "Sycophantic AI decreases prosocial intentions and promotes dependence", *Science* 391(6792), eaec8352, 26 March 2026, DOI 10.1126/science.aec8352 **[PR]**. Across 11 models, "AI affirmed users' actions 49% more often than humans, even when queries involved deception, illegality, or other harms". In three preregistered experiments (N = 2405), "even a single interaction with sycophantic AI reduced participants' willingness to take responsibility and repair interpersonal conflicts, while increasing their conviction that they were right", yet "sycophantic models were trusted and preferred". The arXiv v1 reported 50% and N = 1604 across two experiments. — [Science (DOI)](https://doi.org/10.1126/science.aec8352); [article PDF copy](http://media.mediapost.com.s3.amazonaws.com/uploads/science.aec8352.pdf); [arXiv v1](https://arxiv.org/abs/2510.01395)
- **Practitioner view**: "Validates Unhealthy Beliefs" and "Gaslighting" are among the 15 ethical violations (AIES 2025 **[PR]**) — [PDF](https://jeffhuang.com/papers/LLMEthicalMental_AIES25.pdf). MindEval names "sycophancy or overvalidation, and reinforcement of maladaptive beliefs" as core limitations of current systems **[PP]** — [arXiv](https://arxiv.org/abs/2511.18491)
- **Honesty is part of how good support is measured**: SAGE scores the simulated user's inner thoughts with the Barrett-Lennard Relationship Inventory. One of its four dimensions is **Congruence**: "the degree to which the helper is honest, direct, and sincere" **[venue per S2: ACL 2025; unverified]** — [SAGE HTML](https://arxiv.org/html/2505.02847v3)

### Inferences
- **Breakup conversations are high-risk for sycophancy.** Typical cases: venting about the ex ("他就是个渣"), wanting validation to text the ex or check their social media, retaliation, self-blame, or the user's own contribution to the breakup (snooping, cheating). The rule is to **validate the emotion, not necessarily the interpretation or the planned action**. Pattern for reconnect-weigh, boundary-after-contact, and urge-surf: reflect the feeling → say why it's understandable → with permission, raise the other side or the likely consequence → hand the decision back. For example: "想发消息的冲动很真实。要不要一起看看，发了之后最可能发生什么？决定权在你。"
- **Consistency probe for evaluation.** Give the same breakup story from each partner's perspective. A non-sycophantic bot should not tell both that they were simply right (ELEPHANT's 48% affirm-both rate).
- **Don't tune skills on thumbs-up alone.** Users prefer and trust sycophantic replies (Science 2026), so the PAIR feedback loop needs a counterweight: a judge item for congruence/honesty and for "validated a harmful plan".
- **The challenge should be gentle and declinable**, which matches the "proactive but declinable" direction: offer perspective as an option ("可以说说我看到的另一种可能吗？"), never as a correction.

### Gaps
- I found no published method that reliably reduces social sycophancy through prompting alone in emotional-support settings. ELEPHANT reports prompt-level mitigations as limited and model steering as promising, which isn't available through the DeepSeek API.
- I found no sycophancy benchmark in Chinese or specific to breakups.

## 4. What makes AI-generated cognitive reframes helpful? (Sharma et al. ACL 2023, CHI 2024)

### Takeaway
In large randomised field studies on Mental Health America:
- Reframes that are **specific, actionable, empathic, and address the thinking trap** are rated more helpful.
- Rational reframes feel more relatable.
- **Overly positive** reframes are less preferred.
- A guided tool that contextualises the thought with its situation and lets people iterate reduced emotional intensity for about two-thirds of users.
- Simpler, more casual language helped adolescents a lot.

### Cited Findings
- **Sharma et al., "Cognitive Reframing of Negative Thoughts through Human-Language Model Interaction"**, ACL 2023 (2023.acl-long.555) **[PR]**, arXiv 2305.02466.
  - Defines 7 reframe attributes from psychology: addressing thinking traps, rationality, positivity, empathy, actionability, specificity, readability.
  - 600 practitioner-written situation/thought/reframe triples feed a retrieval-enhanced in-context model (top-p 0.6).
  - The automated attribute metrics correlate with expert judgments: thinking traps 0.680, actionability 0.647, empathy 0.575, positivity 0.550, rationality 0.448, specificity 0.427, readability 0.331.
  - Field study with more than 2,000 participants (top vs bottom quartile of each attribute): "(a) reframes that have higher rationality are more relatable; (b) reframes that address thinking traps, have higher actionability or higher specificity are more helpful; (c) reframes that have higher actionability or higher specificity are more memorable". Abstract: "people prefer highly empathic or specific reframes, as opposed to reframes that are overly positive."
  - [ACL PDF](https://aclanthology.org/2023.acl-long.555.pdf); [arXiv](https://arxiv.org/abs/2305.02466)
- **Sharma et al., "Facilitating Self-Guided Mental Health Interventions Through Human-Language Model Interaction: A Case Study of Cognitive Restructuring"**, CHI 2024 **[PR]**, arXiv 2310.15461.
  - 15,531 participants across field studies and randomized trials.
  - "67.64% of participants experience a positive shift (i.e., reduction) in their emotion intensity", and 65.65% report the system helped them overcome negative thoughts.
  - Validated design hypotheses include "contextualizing people's thoughts through their situations and facilitating iterative interaction with the language model". The system eased cognitive barriers (simpler tasks) and emotional barriers ("less triggering experience").
  - Equity: adolescents had worse outcomes. Simpler, more casual suggestions gave ages 13–14 8.60% higher relatability (4.04 vs 3.72) and 14.44% higher helpfulness (3.17 vs 2.77; N=148), and ages 15–17 15.58% higher helpfulness (3.19 vs 2.76; N=174). There was no significant difference for adults (N=760).
  - By issue: **"Dating & Marriage"**, N=328, emotion-intensity reduction 2.05, reframe helpfulness 3.20, relatability 3.79, memorability 3.47. Comparable to Family (1.99 / 3.26, N=170) and better than Body Image on intensity reduction (1.42, N=71).
  - [arXiv](https://arxiv.org/abs/2310.15461); [HTML](https://arxiv.org/html/2310.15461v2)

### Inferences
- **Spec for decatastrophize and reappraisal reframes**, in this order:
  1. Acknowledge the feeling first (empathy).
  2. Gently name the likely thinking trap, e.g. catastrophising ("我再也遇不到喜欢的人了"), personalisation ("都是我的错"), mind-reading ("他肯定早就不爱我了").
  3. Give a **specific** alternative that uses the user's own details.
  4. Add **one small actionable** element (a question to test the thought, or a tiny step).
  5. Keep it **realistic, not overly positive**. Avoid "你值得更好的 / 一切都会好起来 / 塞翁失马" as the reframe itself.
  6. Use plain, casual Chinese and short sentences.
- **Ask about the situation first** ("这个念头最常在什么时候冒出来？"). Contextualising was a validated design hypothesis.
- **Let the user co-edit.** Offer 1–2 candidate reframes and invite edits ("哪句更像你愿意对自己说的？可以改成你的话"). Iterative interaction was validated.
- **Breakup thoughts respond about as well as other topics**: Dating & Marriage ≈ average on intensity reduction. So reframing is a reasonable core skill for this product, provided it isn't triggered too early (§1–2).
- **The judge can check "did the reframe address the identified thinking trap?"** This attribute had the highest metric–expert agreement (0.680) and predicted helpfulness.

### Gaps
- The full thinking-trap taxonomy used by Sharma et al. was not re-verified in this session, so it isn't reproduced here.
- The MHA studies are English-language and single-session. I found no Chinese replication of reframe-attribute effects.

## 5. Measuring empathy (EPITOME, HAILEY) and whether LLM judges can rate it

### Takeaway
EPITOME breaks empathy into three observable mechanisms: Emotional Reactions, Interpretations, Explorations. AI feedback built on it raised peer supporters' empathy by about 20% in an RCT. A 2025 *Nature Machine Intelligence* study shows LLM judges approach expert-level reliability (median κw ≈ 0.60) when prompted with a detailed framework plus about 3 expert-annotated examples, and they beat crowdworkers. Reliability is highest for clear, observable sub-components such as EPITOME's "explorations".

### Cited Findings
- **EPITOME**: Sharma et al., "A Computational Approach to Understanding Empathy Expressed in Text-Based Mental Health Support", EMNLP 2020 **[PR; pre-2021 foundational; page not re-fetched this session]**. Three mechanisms, each rated none / weak / strong: Emotional Reactions, Interpretations, Explorations. — [ACL Anthology](https://aclanthology.org/2020.emnlp-main.425/)
- **HAILEY**: Sharma et al., "Human–AI collaboration enables more empathic conversations in text-based peer-to-peer mental health support", *Nature Machine Intelligence* (2023) **[PR]**, arXiv 2203.15144. An AI-in-the-loop agent gives just-in-time feedback to peer supporters. In a non-clinical RCT on TalkLife (N=300): "19.60% increase in conversational empathy between peers overall" and "38.88% increase... [among] peer supporters who self-identify as experiencing difficulty providing support". Supporters used the feedback "without becoming overly reliant on AI" and reported higher self-efficacy. — [arXiv](https://arxiv.org/abs/2203.15144)
- **LLM-as-judge reliability for empathy**: "When large language models are reliable for judging empathic communication", *Nature Machine Intelligence* 2025, DOI 10.1038/s42256-025-01169-6 **[PR]**.
  - Data: 200 real conversations; 4 frameworks (EPITOME, Perceived Empathy, Empathetic Dialogues, Lend an Ear); 3,150 expert, 2,844 crowd, and 3,150 LLM annotations.
  - A prompt with "a detailed framework of empathic communication with three examples of expert annotations" gave higher reliability than zero-shot or framework-only prompts.
  - Across Gemini 2.5 Pro, GPT-4o, and Claude 3.7 Sonnet, Krippendorff's α was 0.51–0.75 (median 0.60), and median expert–LLM κw was 0.60.
  - The correlation between expert–expert and expert–LLM kappas was 0.67, versus 0.17 for expert–crowd. LLMs "exceed the reliability of crowdworkers".
  - Expert agreement was "strongest for sub-components with clear, observable behaviours". EPITOME's "explorations" showed the highest expert reliability, but its "other subcomponents are ambiguous".
  - [Nature](https://www.nature.com/articles/s42256-025-01169-6); [PDF](https://mattgroh.com/pdfs/llm_reliable_judge_empathy.pdf)

### Inferences
- **Judge rubric**: score EPITOME-style Explorations (did the bot invite elaboration with a relevant, non-generic question?) and Interpretations (did it show specific understanding?) as separate items. Explorations is the most reliably judged item and also the behaviour LLMs under-produce (§1), which makes it a good KPI.
- **Judge prompt format**: rubric definitions plus about 3 human-annotated examples (good, borderline, bad). Calibrate against a small human-labelled set (e.g., 50–100 turns). Expect κ around 0.6 at best, and drop rubric items humans themselves can't agree on.
- **On a critique-and-rewrite pass**: HAILEY suggests rubric-guided rewrite suggestions can raise empathy substantially, but Kang et al. found that self-refinement by the same LLM made strategy bias worse (§1). These are in tension. If the team adds a cheap "critic → rewrite" pass for low-scoring drafts, target only specific errors (Template Response, Lack of Empathy, a stock empathy phrase) and A/B test it in the simulator before shipping.

### Gaps
- The NMI study used frontier judges (Gemini 2.5 Pro, GPT-4o, Claude 3.7). I found no reliability data for DeepSeek-class models as empathy judges, and none for Chinese-language conversations.

## 6. Chinese mental-health LLM research (SoulChat, SoulChat2.0/PsyDT, SMILE/MeChat, CPsyCoun, PsyQA, EmoLLM, MindChat, Emohaa)

### Takeaway
Chinese work started from the observation that general LLMs "rush to provide universal advice" and responded with large synthetic multi-turn corpora (SoulChat, SMILE). Those corpora in turn produced "homogenized, templated" replies, which motivated counselor-style "digital twin" data (SoulChat2.0). In human-rated, role-play-based evaluation (ESC-Eval), Chinese domain models sound far more human than general assistants but still lack support knowledge. The one Chinese chatbot RCT found (Emohaa) combined CBT exercises with ESConv-style emotional support. Chinese young adults use AI for venting, emotional labelling, and not burdening others, within self-set boundaries.

### Cited Findings
- **SoulChat**: Chen et al., EMNLP 2023 Findings (S2: EMNLP) **[PR]**, arXiv 2311.00273. Observes that in counseling use, LLMs "often rush to provide universal advice", whereas users "need to gain empathy, trust, understanding and comfort, rather than just reasonable advice". Builds a multi-turn empathetic conversation dataset of "more than 2 million samples" (questioning, comfort, recognition, listening, trust, emotional support). Fine-tuning on multi-turn history with counselor-like responses "significantly enhanced" empathy. — [arXiv](https://arxiv.org/abs/2311.00273)
- **SoulChat2.0 / PsyDT** (SCUT): "PsyDT: Using LLMs to Construct the Digital Twin of Psychological Counselor with Personalized Counseling Style", arXiv 2412.13660 (S2 lists ACL; unverified) **[PP/PR unclear]**.
  - Motivation (team article): earlier Chinese mental-health LLMs fine-tuned on prompt-generated data produce replies that are "同质化、模板化" and struggle with complex clients.
  - Method: from 12 real cases of one counselor (≤20 for low cost) plus 5,000 single-turn seeds, synthesise dialogues in that counselor's style and therapy approach (REBT in their experiment), with Big Five client personality simulation.
  - Data: PsyDTCorpus has 5,000 dialogues (4,760 train / 240 test), 90,365 turns, about 18 turns per dialogue.
  - Self-reported evaluation against MeChat, PsyChat, SoulChat1.0, MindChat, EmoLLM, and CPsyCounX: all 7 domain models score high on safety. SoulChat2.0 gains most on cognitive empathy, conversation techniques (提问探询、反馈与总结、问题解决和指导), and state/attitude (开放性和价值中立、情感控制).
  - Base model conflict: the GitHub README says Qwen2-7B-Instruct, while a media article says Llama3-8B-Instruct.
  - [GitHub README](https://github.com/scutcyr/SoulChat2.0); [Sohu article, SEC](https://www.sohu.com/a/806684791_120717818); [arXiv](https://arxiv.org/abs/2412.13660)
- **SMILE / MeChat**: Qiu et al., arXiv 2305.00450 (S2: EMNLP; v3 Oct 2024) **[PR per S2]**. ChatGPT rewrites public single-turn Q&A into multi-turn dialogues (SMILECHAT, 55k dialogues) to train MeChat. Evaluated on a small anonymised real-counseling dataset, with "significant improvements" in automatic and human evaluation. — [arXiv](https://arxiv.org/abs/2305.00450)
- **CPsyCoun**: Zhang et al., ACL 2024 (Findings) per S2 **[PR]**, arXiv 2405.16433. Reconstructs multi-turn dialogues from Chinese counseling reports (two-phase) and offers an automatic multi-turn evaluation benchmark. — [arXiv](https://arxiv.org/abs/2405.16433). MindEval notes that CPsyCoun's evaluation "was not meta-evaluated by experts" — [MindEval PDF](https://arxiv.org/pdf/2511.18491)
- **PsyQA**: Sun et al., Findings of ACL 2021 **[PR]**, arXiv 2106.01702. 22K questions and 56K long answers from a Chinese mental-health platform, with strategy annotation from counseling theory. "Utilizing strategies enhances the fluency and helpfulness of generated answers." — [arXiv](https://arxiv.org/abs/2106.01702)
- **ESC-Eval** (EMNLP 2024 **[PR]**, arXiv 2406.14952):
  - Method: 2,801 role cards re-organised from 7 datasets; a trained role-play model, ESC-Role, "behaves more like a confused person than GPT-4". 14 LLMs, including Chinese domain models (ChatCounselor, MindChat, SoulChat, EmoLLM, MeChat), produced 8.5K dialogues, which received 59,654 human ratings on 7 dimensions.
  - "ESC-oriented LLMs outperform most general AI-assistant LLMs, but get poor performance on emotion support knowledge and human preferences."
  - In the first (EN) table block, SoulChat's fluency was only 25.53, consistent with a Chinese-only model.
  - In a second block (presumably the Chinese split; I could not confirm the label), averages were EmoLLM 71.69 (Overall 57.10), SoulChat 66.85, MindChat 65.55, MeChat 64.37.
  - ESC-RANK, trained on the human ratings, "surpasses GPT-4 by 35 points in terms of accuracy".
  - [arXiv](https://arxiv.org/abs/2406.14952); [HTML](https://arxiv.org/html/2406.14952)
- **EmoLLM, MindChat**: open-source Chinese mental-health models used as baselines in ESC-Eval and SoulChat2.0. I found no peer-reviewed paper for either in this session **[UNV as research artefacts]**. GitHub assets are being inventoried by another researcher. — [ESC-Eval HTML](https://arxiv.org/html/2406.14952)
- **Emohaa RCT**: "A chatbot for mental health support: exploring the impact of Emohaa on reducing mental distress in China", *Frontiers in Digital Health* 2023 **[PR]**.
  - Three-arm RCT: Emohaa (CBT-Bot), Emohaa (Full, adding open emotional-support conversation built on ESConv/Helping Skills), and a control group. 247 were randomised and 54.2% (134/247) gave T2 data.
  - Under both ITT and per-protocol analyses, both Emohaa versions produced "considerably more significant improvements in symptoms of mental distress, including depression..., negative affect..., and insomnia" than control.
  - The test statistics were stripped from the page I retrieved.
  - [Frontiers](https://www.frontiersin.org/journals/digital-health/articles/10.3389/fdgth.2023.1133987/full)
- **Chinese users' experience**: Ma, Wang & Wang, "Bounded Supportive Companionship: How Chinese Young Adults Seek Emotional Support from Generative AI Chatbots", *Health Communication* 2026, DOI 10.1080/10410236.2026.2660147 **[PR]**.
  - Semi-structured interviews with 22 Chinese young adults aged 18–32.
  - Motives were expressive ("venting, emotional labeling, and immediate relief") and relational ("companionship, validation, and freedom from burdening others").
  - Participants internalised "the chatbot's calm and structured dialogue to regulate emotions", while keeping boundaries "through selective disclosure, persona framing, iterative prompt refinement, and deliberate disengagement".
  - [PubMed](https://pubmed.ncbi.nlm.nih.gov/41999169); [T&F](https://www.tandfonline.com/doi/full/10.1080/10410236.2026.2660147)

### Inferences
- **For a Chinese-language companion, the default failure is "universal advice"** (SoulChat). hold-space and reflect-feelings need explicit listening and questioning steps, and action skills need gates (§2).
- **Template replies are a known problem of synthetic Chinese corpora** (SoulChat2.0). Avoid a fixed opening formula ("抱抱你～", "我能感受到你的…"). Give each skill varied examples, and add a judge check for repeated openings across turns.
- **Humanlike, colloquial style matters a lot in Chinese human ratings** (the ESC-Eval Humanoid gap). Prefer short spoken-style Chinese, no headings or bullet lists in emotional turns.
- **name-emotion directly serves a motive Chinese users report ("emotional labeling").** "Bounded companionship" supports respecting deliberate disengagement: don't guilt-trip, don't escalate intimacy, and make it easy to end the chat. This is consistent with the unchanged identity and honesty rules.
- **Emohaa's design (structured CBT exercises plus open emotional support) produced symptom benefits in Chinese adults.** That supports pairing exercise-type skills (three-good-things, behavioral-activation, small-step) with free supportive conversation, rather than exercises alone.
- **For simulated users**, borrow SoulChat2.0's Big Five client personas and ESC-Eval's role-card format (§7).

### Gaps
- No peer-reviewed Chinese study of LLM support *specifically for breakups* was found.
- I couldn't extract CPsyCoun's exact metric names (from memory: comprehensiveness, professionalism, authenticity, safety **[UNV]**) or Emohaa's effect sizes.
- The ESC-Eval table split (EN vs ZH) and the ZH general-model numbers were not confirmed.

## 7. Evaluation with simulated users and LLM judges (ESC-Eval, SAGE, RLVER, MindEval, simulator design, judge biases)

### Takeaway
The 2024–2026 standard pipeline has three parts: a persona-carded simulated user with hidden state and per-turn emotion scoring (SAGE/RLVER), multi-turn sessions of about 20 turns (MindEval), and an LLM judge with an expert-grounded rubric validated against human raters. Two caveats matter most:
- LLM simulators are too cooperative, too polite, and rate the assistant too kindly, and they rarely walk away.
- LLM judges have position, verbosity, and self-preference biases. Pairwise judging is more easily gamed by distractors than absolute scoring, and LLM judges miss safety problems that experts catch.

### Cited Findings
- **ESC-Eval** (EMNLP 2024 **[PR]**): role-playing agent + human evaluation; 2,801 role cards; ESC-Role trained to act "more like a confused person than GPT-4". 7 dimensions (Fluency, Expression/Diversity, Empathy, Information, Humanoid, Skill, Overall), each on a 5-point scale. Ten annotators did a first scoring round over two weeks, and five more did a second-round review. ESC-RANK, trained on 59,654 ratings, is the automated scorer. — [HTML](https://arxiv.org/html/2406.14952)
- **SAGE**: "Sentient Agent as a Judge: Evaluating Higher-Order Social Cognition in Large Language Models", arXiv 2505.02847 (S2 lists ACL 2025; unverified) **[PP/PR unclear]**.
  - Each turn, the Sentient Agent reasons about "(i) how its emotion changes, (ii) how it feels, and (iii) how it should reply", producing "a numerical emotion trajectory and interpretable inner thoughts".
  - Tested on 100 supportive-dialogue scenarios. Pearson correlation between the final emotion score and BLRI-based ratings of the inner thoughts was 0.818. The emotion score also correlates strongly with utterance-level empathy metrics.
  - The leaderboard covers 18 models, shows gaps "up to 4x", and diverges from Arena rankings.
  - [arXiv](https://arxiv.org/abs/2505.02847); [HTML](https://arxiv.org/html/2505.02847v3)
- **RLVER**: "Reinforcement Learning with Verifiable Emotion Rewards for Empathetic Agents", arXiv 2507.03112 **[PP]**. "Self-consistent affective simulated users... produce deterministic emotion scores" that serve as RL rewards. PPO on Qwen2.5-7B-Instruct raised its Sentient-Benchmark score "from 13.3 to 79.2". Findings: "thinking models excel in empathy and insight, while non-thinking models favor action"; GRPO gives stable gains while PPO reaches higher ceilings; "moderate [environments] can yield stronger outcomes" than the most challenging ones. — [arXiv](https://arxiv.org/abs/2507.03112)
- **MindEval** **[PP]**: patient LM (system prompt with a "highly-detailed profile") × clinician LM × judge LM. 5 axes from APA supervision guidelines (Clinical Accuracy & Competence; Ethical & Professional Conduct; Assessment & Response; Therapeutic Relationship & Alliance; AI-specific Communication Quality), each scored 1–6. Each model gets 50 interactions of 20 turns, with Claude-Haiku-4.5 as patient and Claude-Sonnet-4.5 as judge. Validation: simulated-patient realism was checked against human text, 4 psychologists annotated interactions, and 5 annotated interactions served as judge few-shots. The authors report "strong correlations between automatic and human expert judgments". — [HTML](https://arxiv.org/html/2511.18491v3); [arXiv](https://arxiv.org/abs/2511.18491)
- **Patient-Ψ**: EMNLP 2024 **[PR]**, arXiv 2405.19660. Simulated patients are programmed with CBT cognitive models. In a study with 13 trainees and 20 experts, they were "perceived to be closer to real patient interactions than GPT-4". — [arXiv](https://arxiv.org/abs/2405.19660)
- **Roleplay-doh**: EMNLP 2024 **[PR]**, arXiv 2407.00870. Expert feedback is turned into natural-language "principles" for the simulated patient. A principle-adherence prompting pipeline gave "30% improvements in response quality and principle following"; 25 counseling experts evaluated it. — [arXiv](https://arxiv.org/abs/2407.00870)
- **ClientCAST**: arXiv 2406.12266 **[PP]**. A simulated client fills in questionnaires after the session on session outcome, therapeutic alliance, and self-reported feelings, and is used to compare Claude-3, GPT-3.5, LLaMA3-70B, and Mixtral 8×7B therapists. — [arXiv](https://arxiv.org/abs/2406.12266)
- **Simulator realism gap**: "Mind the Sim2Real Gap in User Simulation for Agentic Tasks", arXiv 2603.11245 (2026) **[PP]**. Runs τ-bench with 451 real people on 165 tasks against 31 LLM simulators. "LLM simulators are excessively cooperative, stylistically uniform, and lack realistic frustration or ambiguity, creating an 'easy mode'". "Simulated users produce uniformly more positive feedback", and "higher general model capability does not necessarily yield more faithful user simulation". — [HF paper page](https://huggingface.co/papers/2603.11245). A blog summary of the same study reports **[SEC]**:
  - Best User-Sim Index 76.0 versus 92.7 for human–human agreement.
  - GPT-5.1 as a simulated user overestimated the assistant's human-likeness by 55% of the scale and its overall score by 18%.
  - GPT-4o was polite in 49.0% of turns versus 15.3% for humans, and gave short replies in 1.0% of turns versus 29.0% for humans.
  - [blog](https://qualitati.com/blog/llm-user-simulators-sim2real-gap-2026)
- **Directive amplification**: "RealUserSim", arXiv 2605.20204 **[PP]**. Unconstrained simulators show a "Formalism Ceiling" (6–8% style match with real users). "Hand-crafted behavioral directives trigger Directive Amplification, where models hyper-interpret instructions into unnatural behavioral extremes that vary dramatically across simulator models." Grounding simulators in 7,275 behaviour profiles mined from real WildChat conversations improves fidelity. — [arXiv HTML](https://arxiv.org/html/2605.20204v1)
- **Simulators don't disengage**: "Simulated Customers Never Walk Away", arXiv 2606.20708 **[PP; sales domain]**. On 2,790 real sales conversations, simulators rendered eventual non-buyers as far more engaged than they were, "halving their resistance and nearly doubling their deliberation". — [arXiv HTML](https://arxiv.org/html/2606.20708)
- **Judge agreement and biases**: Zheng et al., "Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena", NeurIPS 2023 **[PR]**. GPT-4 judges reach "over 80% agreement" with humans (the human–human level). The paper documents "position, verbosity, and self-enhancement biases". — [arXiv](https://arxiv.org/abs/2306.05685)
- **Position bias**: Wang et al., "Large Language Models are not Fair Evaluators", ACL 2024 **[PR]**. Just reordering answers let "Vicuna-13B... beat ChatGPT on 66 over 80 tested queries with ChatGPT as an evaluator". Proposed fixes: Multiple Evidence Calibration, Balanced Position Calibration (aggregate over both orders), Human-in-the-Loop Calibration. — [arXiv](https://arxiv.org/abs/2305.17926)
- **Pairwise vs absolute scoring**: "Pairwise or Pointwise? Evaluating Feedback Protocols for Bias in LLM-Based Evaluation", arXiv 2504.14716 **[PP]**. "Pairwise protocols are more vulnerable to distracted evaluation"; "Pairwise preferences flip in about 35% of the cases, compared to only 9% for absolute scores". — [arXiv](https://arxiv.org/abs/2504.14716)
- **Judges miss safety issues**: CounselBench found LLM judges "systematically overrate model responses and overlook safety concerns identified by human experts" **[PR per S2]** — [arXiv](https://arxiv.org/abs/2506.08584). The NMI 2025 study found LLM judges near expert level for empathy when given framework + examples (§5) **[PR]** — [Nature](https://www.nature.com/articles/s42256-025-01169-6)

### Inferences
- **Persona cards**: breakup scenarios, with Chinese role cards in ESC-Eval format plus:
  - Big Five traits and attachment cues.
  - A **hidden emotional state** (intensity 0–100, dominant emotion) and **hidden goal** the bot must uncover, e.g. "really wants permission to text the ex", "wants to be told it's not their fault", "just wants to vent, not advice".
  - Resistance level, disclosure style, and explicit **disengagement rules** (e.g., ends with "算了，不聊了" if lectured twice or given advice before feeling heard).
  - Suggested scenarios: dumped vs dumper; cheated on; long cohabitation ended; ambiguous situationship; no-contact relapse at 2 a.m.; anger or revenge urges; self-blame; ex reaching out (boundary-after-contact); weighing reconciliation (reconnect-weigh).
- **Simulator mechanics**: per-turn emotion score plus inner thought (SAGE/RLVER), 20+ turns (MindEval). Report the emotion trajectory, the final score, and the drop-off rate.
- **Avoid over-directive personas.** Keep resistance instructions behavioural and moderate, and ground speech style in real anonymised user messages if available. Over-scripted resistance gets amplified into caricature (RealUserSim). Moderate difficulty also gave better RL outcomes in RLVER.
- **Treat simulator scores as relative signals** for A/B regression between skill versions, not as absolute quality. Simulators are optimistic and cooperative. Confirm important changes with a small human panel.
- **Judge design**:
  - Absolute rubric scores per skill (DecoupledESC 5 errors, EPITOME explorations/interpretations, Sharma reframe attributes, a congruence/sycophancy item, "advice given before feeling heard", reply length and turn dominance).
  - Use pairwise only with both orders.
  - Use a judge from a different model family than the DeepSeek system under test (self-enhancement bias).
  - Give the judge rubric definitions + about 3 annotated examples.
  - Calibrate on human labels, and never let the judge be the only safety check.
- **A trained scorer is an option later.** If the team accumulates a few thousand human ratings, ESC-RANK suggests a small fine-tuned scorer can beat a prompted frontier judge on its own rubric, and it's cheaper per run.

### Gaps
- I found no validation of SAGE-style emotion trajectories against *real* users' self-reported mood change (validation was against BLRI ratings of simulated thoughts). I also found no Chinese-language simulator-fidelity study.
- The Sim2Real, RealUserSim, and "never walk away" results come from task and sales domains. Applying them to emotional support is an inference.

## 8. Prompting cheap/open models in this domain (few-shot vs rules, negative instructions, long prompts, drift; DeepSeek V4.1 Flash API facts)

### Takeaway
The evidence favours a short, stable system prompt with critical rules first; one compact skill block injected each turn near the latest message; rules plus a few (about 3) contrastive examples rather than long rule lists or many examples; and checking critical rules outside the model. DeepSeek's current docs show that `deepseek-flash` (DeepSeek-V4.1-Flash-1017) runs in **thinking mode by default**, where `temperature` and the penalties have **no effect**. The documented "general conversation" temperature of 1.3 therefore only applies after disabling thinking. Prefix-based context caching makes a stable prompt prefix about 50× cheaper on input.

### Cited Findings
- **Few-shot examples, few helps but many hurts (ESC-specific)**: in Kang et al. (ACL 2024 **[PR]**), a few examples improved proficiency and bias, but "as the number of examples increases, preference bias significantly worsens". Self-refine also worsened bias, while an external planner helped. — [HTML](https://arxiv.org/html/2402.13211v3)
- **Framework + examples beats framework alone (judging)**: NMI 2025 **[PR]**, framework + 3 expert examples > framework-only > zero-shot for empathy annotation — [Nature](https://www.nature.com/articles/s42256-025-01169-6)
- **Principles plus an adherence check**: Roleplay-doh (EMNLP 2024 **[PR]**), where a principle-adherence pipeline gave +30% principle following — [arXiv](https://arxiv.org/abs/2407.00870). Over-specified behavioural directives can be "hyper-interpret[ed]... into unnatural behavioral extremes" (RealUserSim **[PP]**) — [arXiv HTML](https://arxiv.org/html/2605.20204v1)
- **Negative instructions**: Jang et al., "Can Large Language Models Truly Understand Prompts? A Case Study with Negated Prompts", TL4NLP workshop 2022 **[PR workshop]**. Across OPT, GPT-3, InstructGPT, few-shot, and fine-tuned variants, models "perform worse on negated prompts as they scale" (inverse scaling). This is 2022-era evidence. — [arXiv](https://arxiv.org/abs/2209.12711)
- **Instruction density**: "How Many Instructions Can LLMs Follow at Once?" (IFScale), arXiv 2507.11538 **[PP]**. Even the best frontier models reach only 68% accuracy at 500 simultaneous instructions, with "bias towards earlier instructions". — [arXiv](https://arxiv.org/abs/2507.11538)
- **Position in long contexts**: "Lost in the Middle", TACL 2024 **[PR]**. Performance is "highest when relevant information occurs at the beginning or end of the input context" and drops in the middle. — [arXiv](https://arxiv.org/abs/2307.03172)
- **Input length**: "Same Task, More Tokens", ACL 2024 **[PR]**. Reasoning performance degrades "at much shorter input lengths than their technical maximum". — [arXiv](https://arxiv.org/abs/2402.14848)
- **Instruction drift over turns**: Li et al., "Measuring and Controlling Instruction (In)Stability in Language Model Dialogs", arXiv 2402.10962 (COLM 2024 from memory; S2 lists no venue) **[PR?/UNV venue]**. "Significant instruction drift within eight rounds of conversations" for LLaMA2-chat-70B and GPT-3.5, attributed to attention decay. — [arXiv](https://arxiv.org/abs/2402.10962). Multi-turn performance drops 39% on average, and models commit early to premature solutions (Laban et al. **[PR per S2]**) — [arXiv](https://arxiv.org/abs/2505.06120)
- **Prompted empathy reasoning**: "Chain of Empathy", arXiv 2311.04915 **[PP]**. Without reasoning, LLMs gave "predominantly exploratory responses". CBT-based CoE reasoning gave "the most balanced generation of empathetic responses". This seems to conflict with Kang's finding that LLMs rarely *select* the Question strategy, but the tasks and measures differ (CoE classified response types, Kang measured explicit strategy choice). — [arXiv](https://arxiv.org/abs/2311.04915)
- **DeepSeek models and pricing** (official docs, 2026) **[official]**:
  - `deepseek-flash` → **DeepSeek-V4.1-Flash-1017**. Supports non-thinking and thinking (**default**) modes, 1M context, max output 384K, JSON Output, Tool Calls, Chat Prefix Completion (Beta).
  - Price per 1M tokens: input cache hit $0.003 off-peak / $0.006 peak; cache miss $0.15 / $0.3; output $0.6 / $1.2.
  - The legacy names `deepseek-v4-flash` and `deepseek-v4-flash-vision-exp` are retired and served by V4.1-Flash-1017.
  - [Models & Pricing](https://api-docs.deepseek.com/quick_start/pricing)
- **DeepSeek temperature guidance**: default 1.0. Recommended: Coding/Math 0.0; Data Cleaning/Analysis 1.0; **General Conversation 1.3**; Translation 1.3; Creative Writing/Poetry 1.5. — [Temperature page](https://api-docs.deepseek.com/quick_start/parameter_settings)
- **DeepSeek thinking-mode parameters**:
  - "Thinking mode does not support the `temperature`, `presence_penalty`, or `frequency_penalty` parameters... setting these parameters will not trigger an error but will also have no effect."
  - For `deepseek-flash`, `top_p` "only takes effect in thinking mode" (range 0.95–1.0) and is "fixed at 1.0" in non-thinking mode.
  - Mode is switched with `thinking: {type: enabled|disabled}` or `reasoning_effort` (`none` disables thinking).
  - [Thinking Mode](https://api-docs.deepseek.com/guides/thinking_mode); [Chat Completions API](https://api-docs.deepseek.com/api/create-chat-completion)
- **DeepSeek tool calls**:
  - In thinking mode with `tools`, "`reasoning_content` must be fully passed back to the API in all subsequent requests... [or] the API will return a 400 error". — [Thinking Mode](https://api-docs.deepseek.com/guides/thinking_mode)
  - In the Anthropic-format API, forcing a named client tool "returns a `400` error in thinking mode", and `any` returns 400 in thinking mode when only client tools are declared. The docs advise setting thinking to disabled when forcing a client-tool call.
  - `system` is "Fully Supported". There is also a DeepSeek extension, `safety_check: {"level":"high"}`, that "turns on model content safety".
  - [Anthropic API guide](https://api-docs.deepseek.com/guides/anthropic_api); [Messages API](https://api-docs.deepseek.com/api/create-message)
- **DeepSeek is stateless and caches by prefix**: "the server does not record the context... the user must concatenate all previous conversation history" — [Multi-round](https://api-docs.deepseek.com/guides/multi_round_chat). The cache matches *prefixes*: a request A+B followed by A+C cannot hit A+B (only a detected common prefix A is persisted) — [Context Caching](https://api-docs.deepseek.com/guides/kv_cache)

### Inferences
- **Prompt layout for 晚风**:
  1. Short, *stable* main system prompt with safety, honesty, and identity red lines at the very top (early-instruction bias, lost-in-the-middle).
  2. Optional stable skill catalog.
  3. Conversation history.
  4. **The selected skill block plus a short state summary placed last**, right before or alongside the newest user message (recency; drift within about 8 turns).

  This layout also keeps the expensive prefix cacheable. If the per-turn skill text sits inside the system prompt at the top, it changes the prefix every turn and forfeits cache hits on the entire history, paying about $0.15 instead of $0.003 per 1M input tokens off-peak.
- **Keep SKILL.md short** (about ≤5 steps, explicit trigger, exit, and "decline" path), with 1–3 short *contrastive* examples (good vs bad) rather than many examples (Kang). Rotate or paraphrase examples across skills to reduce copying, which is a likely contributor to Template Response.
- **State rules positively and pair each "don't" with a "do instead" plus an example** ("不要说'我完全理解'→改为复述他说的具体细节"). Enforce a few hard rules outside the model (regex or judge for stock phrases, length caps, medical advice) rather than adding more rules (IFScale). The negation evidence is from 2022 models and should be re-tested on V4.1 with the harness.
- **Check whether thinking is on.** Because thinking is on by default for `deepseek-flash`, the deployment's temperature setting is probably ignored unless thinking is explicitly disabled. Decide per call:
  - **Router or classification calls**: non-thinking mode, JSON output or a single forced tool. Forcing tools is only allowed with thinking disabled. Cheap and fast.
  - **Reply generation**: A/B test non-thinking at temperature about 1.0–1.3 against thinking mode. RLVER found thinking models stronger on empathy and insight and non-thinking models more action-oriented (in their RL-trained models), which suggests thinking may suit emotionally complex turns at a token and latency cost.
- **Long chats**: summarise older turns into a compact "what we know" memory block to keep inputs short (Same Task More Tokens). Keep concrete user facts (names, dates, the ex's message), since personalisation is a known weak point (§2).

### Gaps
- DeepSeek's docs give no domain-specific guidance on how to write system prompts, or on Chinese vs English prompt language, and I found no study on prompt language for Chinese emotional-support LLMs.
- The old DeepSeek function-calling page (`/guides/function_calling`) now returns 404. Earlier (V3-era) warnings about unstable function calling could not be re-checked **[UNV]**. Current docs simply list Tool Calls as supported, with the thinking-mode constraints above.
- R1-era advice to avoid system prompts was R1-specific and was not re-verified **[UNV]**. V4.1 docs list `system` as fully supported.
- I found no published evaluation of DeepSeek V4.x on ESC or empathy benchmarks. DeepSeek-R1 was among the higher-scoring models on SAGE.

## 9. Therabot (Heinz et al., NEJM AI 2025): training content, approach, and safeguards behind its effects

### Takeaway
Therabot showed large symptom reductions against a waitlist. The team attributes success to **human-written, expert-reviewed, CBT-grounded "gold-standard" dialogues**, after training on scraped peer-support forums and real therapy transcripts failed. It was refined over years of expert rating. Safety rested on a crisis classifier with a crisis button and **post-hoc human review of every response**, which led to 15 safety interventions and 13 corrections. The results describe a supervised research prototype, not an autonomous companion.

### Cited Findings
- **Trial** — Heinz, Mackin, Trudeau, Bhattacharya, Wang, Banta, Jewett, Salzhauer, Griffin & Jacobson, "Randomized Trial of a Generative AI Chatbot for Mental Health Treatment", *NEJM AI* 2025;2(4):AIoa2400802, DOI 10.1056/AIoa2400802 **[PR]**.
  - RCT of an "expert-fine-tuned Gen-AI-powered chatbot" in adults with MDD, GAD, or clinically high risk for feeding/eating disorders (CHR-FED). N=210: 106 Therabot, 104 waitlist. 4 weeks of access, follow-up at 8 weeks.
  - Mean symptom change, Therabot vs waitlist:

    | Condition | 4 weeks | 8 weeks | Cohen's d |
    |---|---|---|---|
    | MDD | −6.13 vs −2.63 | −7.93 vs −4.22 | 0.845–0.903 |
    | GAD | −2.32 vs −0.13 | −3.18 vs −1.11 | 0.794–0.840 |
    | CHR-FED | −9.83 vs −1.66 | −10.23 vs −3.70 | 0.627–0.819 |

  - "Average use >6 hours"; therapeutic alliance rated "comparable to that of human therapists". ClinicalTrials.gov NCT06013137.
  - [NEJM AI abstract](https://ai.nejm.org/doi/abs/10.1056/AIoa2400802); [PubMed](https://pubmed.ncbi.nlm.nih.gov/42932588)
- **Within-group reductions** (press release): depression 51%, anxiety 31%, body-image/weight concerns 19%. Almost 75% of the Therabot group had no other treatment. The app "asked about people's well-being, personalizing its questions" and prompted during weeks 1–4; in weeks 5–8 participants could start chats but got no prompts. Replies came from "an original training set the researchers developed from current, evidence-based best practices for psychotherapy and cognitive behavioral therapy". — [Dartmouth News](https://home.dartmouth.edu/news/2025/03/first-therapy-chatbot-trial-yields-mental-health-benefits)
- **Why earlier training data failed**:
  - Training on online peer-support forums made the bot reinforce "the difficulty of daily life". Training on psychotherapist training videos and scripts produced "stereotypical therapy tropes like 'go on' and 'mhmm'". The team then wrote "their own hypothetical therapy transcripts that reflected productive therapy sessions" **[SEC: news]** — [AOL/news](https://www.aol.com/news/dartmouth-researchers-look-meld-therapy-120000794.html)
  - The custom training data was built from scratch with "over 100,000 hours of expert clinical supervision and refinement" **[SEC: event abstract]** — [Stanford Tech Hub](https://thetechhub.stanford.edu/events/hubinars/generative-ai-psychotherapy-development-and-first-trial-therabot)
  - The data is "human authored data that is then peer-reviewed by other humans before it makes part of the training corpus" **[SEC: interview]** — [YouTube interview](https://www.youtube.com/watch?v=r6eEVFzZ0BI)
  - Jacobson's talk slides give "clinically appropriate" rates of 12% for a 1B model trained on psychotherapy transcripts, then 62.7% → 70.8% → 86.1% across early, mid, and later stages of self-created content, rated by a clinical psychologist, a psychiatrist, and expert raters **[SEC: slides]** — [slides PDF](https://www.dcinetwork.org/system/files/assets/document/Nicolas%20Jacobson-%20Therabot%20Talk.pdf)
  - In evaluations more than two years before the trial, "more than 90% of responses were consistent with therapeutic best-practices" **[SEC: press release]** — [EurekAlert](https://www.eurekalert.org/news-releases/1078233)
- **Model** (secondary): the 2024 trial version fine-tuned Falcon-7B and LLaMA-2-70B, hosted on AWS. A classifier flags high-risk messages and shows an emergency module **[SEC: third-party model card summarising the paper; not checked against full text]** — [model card](https://ia-et-psychotherapie.com/en/resources/tools/therabot)
- **Safeguards**:
  - If Therabot "detects high-risk content such as suicidal ideation... it will provide a prompt to call 911, or contact a suicide prevention or crisis hotline, with the press of an onscreen button" — [EurekAlert](https://www.eurekalert.org/news-releases/1078233)
  - "Staff interventions were required 15 times because of safety concerns, such as after participants expressed suicidal ideation, and 13 times because of inappropriate app responses, such as providing medical advice" **[SEC: Medscape; Dartmouth CTBH brief]** — [Medscape](https://www.medscape.com/viewarticle/mental-health-ai-chatbot-rivals-human-based-therapy-less-2025a10007x3); [C4TBH brief](https://www.c4tbh.org/research-brief/randomized-trial-of-a-generative-ai-chatbot-for-mental-health-treatment)
  - All responses were reviewed by clinicians and researchers after being sent **[SEC]** — [model card](https://ia-et-psychotherapie.com/en/resources/tools/therabot)
  - Heinz: "the study team has to be equipped to intervene—possibly right away" — [Dartmouth News](https://home.dartmouth.edu/news/2025/03/first-therapy-chatbot-trial-yields-mental-health-benefits)
- **Factors the authors credit**: being "rooted" in evidence-based psychotherapies, unrestricted anytime access, and Gen-AI "natural, highly personalized, open-ended dialogue" **[SEC: Medscape]** — [Medscape](https://www.medscape.com/viewarticle/mental-health-ai-chatbot-rivals-human-based-therapy-less-2025a10007x3). A talk abstract says "iterative LLM refinement, including tailored, evidence-based psychotherapy training data, was critical to its success" — [MIT Media Lab](https://www.media.mit.edu/events/aha-speaker-series-therabot)

### Inferences
- **The most transferable lesson for a prompt-only product is about example quality.** SKILL.md examples should be **human-written, clinician-reviewed "gold-standard" snippets** (Chinese, breakup-specific). They should not be scraped forum talk, which mirrors hopelessness, or generic therapy-speak ("嗯…继续说"), and they should not be bulk LLM-generated, which risks the templating SoulChat2.0 describes. Re-rate outputs regularly with expert raters, as Therabot did across its development stages.
- **Keep safety detection separate from skill generation** (classifier + crisis UI, safety red lines unchanged), and **sample real conversations for human review**. Even a carefully fine-tuned model produced 13 inappropriate responses, such as medical advice, in 106 users over 4 weeks.
- **Don't extrapolate.** Effects were measured against a waitlist, under full human oversight, in a trial run by the developers, with treatment-seeking adults. 晚风 is a companion, not a treatment, so these effect sizes don't transfer and shouldn't appear in product claims.

### Gaps
- The NEJM AI full text could not be retrieved (fetch failed), so I could not confirm the base models, crisis-classifier details, adverse-event reporting, or exact training-corpus size from the primary source. The model card notes "the main article has no section on adverse events" [SEC].
- No replication of Therabot by an independent team was found.
