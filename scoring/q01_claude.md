# Three training signals shape modern LLMs

Post-training, meaning any training after pre-training [1], comes in three families that differ by the signal they learn from. **Supervised fine-tuning (SFT) imitates a target output, preference tuning learns from a comparison between two outputs, and reinforcement learning (RL) from rewards learns from a score on the model's own fresh output.** The choice follows from what you can supply: SFT when you can demonstrate the behaviour, preference tuning when quality is a matter of taste among acceptable answers, and RL when several solutions are possible and you can score them reliably [2]. In practice the families are stacked: InstructGPT, Llama 3 and DeepSeek-R1 all begin with SFT and add preference or reward stages on top [3][1][4]. Only the reward family must generate text during training, which makes it the most expensive and the hardest to stabilise [5]. The pipeline evidence below dates from 2022 to 2025; I found no primary description of how the newest frontier models are post-trained.

## The three families side by side

| Attribute | Supervised fine-tuning | Preference tuning | RL from rewards |
|---|---|---|---|
| Training signal | A desired response per prompt [6] | A preferred and a rejected response, or rankings [3][7] | A scalar score on sampled outputs from a checker or grader [8] |
| Typical algorithms | Cross-entropy training; LoRA and QLoRA adapters; distillation [6][9][10] | Reward model plus PPO (RLHF); DPO and variants [3][7] | PPO; GRPO and successors [11] |
| Data needed | Tens to hundreds of examples for narrow tasks; about 13k prompts in InstructGPT [12][3] | Thousands to tens of thousands of pairs [13] | Prompts plus a grader; 100 to 200 examples to start on Bedrock [14] |
| When used | Formats, classification, instruction following; first stage of lab pipelines [12][1] | Tone, style, helpfulness, harmlessness; refinement after SFT [13][15] | Maths, code and other tasks with measurable success [14][4] |
| Main risks | Overfitting; capped by demonstration quality [12][3] | Annotator disagreement, sycophancy, reward over-optimisation [3][16] | Exploitable rewards, rollout cost, instability [4][5] |

## Supervised fine-tuning comes first and caps at its demonstrations

SFT trains on input and output pairs by minimising the negative log-likelihood of the target; Hugging Face calls it "the simplest and most commonly used method" [6]. Labs use it to turn a base model into an assistant: InstructGPT fine-tuned GPT-3 on about 13k demonstration prompts [3], and Llama 3 mixes human-annotated prompts with rejection-sampled responses, synthetic data and curated examples [1]. Customers use it to specialise an existing assistant. OpenAI lists classification, fixed formats and instruction-following fixes, recommends **starting with 50 well-crafted demonstrations**, and says to invest only after setting up evals [12]. Google recommends it for well-defined tasks with labelled data when prompting is not consistent enough [17].

Adapters make SFT cheaper. LoRA freezes the base weights and trains a low-rank update, cutting trainable parameters by up to 10,000 times and shrinking a GPT-3 175B task checkpoint from about 350GB to about 35MB [9]. QLoRA does the same on a 4-bit base and reports fine-tuning a 65B model on one 48GB GPU while preserving full 16-bit performance [10]. Here the sources disagree: a 2024 study finds that in standard settings LoRA "substantially underperforms full finetuning" on the target domain while forgetting less outside it [18]. I read both of those papers at abstract level only, so the size of the gap by task is unconfirmed. Distillation is SFT on a teacher model's outputs, used to get similar quality on one task from a smaller, cheaper student [19].

SFT's ceiling is its data. InstructGPT's PPO-trained model won 73.4% of human comparisons against the SFT baseline [3], and OpenAI warns that a model can memorise its dataset instead of generalising [12]. Hosted tuning also carries platform risk: OpenAI's deprecations page records that its self-serve fine-tuning API ends on **15 December 2026**, with existing tuned models working until their base model shuts down [20].

## Preference tuning teaches taste, and its best algorithm is disputed

When the ideal answer is hard to write but two answers are easy to rank, comparisons replace demonstrations. The original recipe, RLHF, trains a reward model on human rankings and then optimises the SFT model against it with PPO, held near the SFT model by a KL penalty [3]. DPO shows that the same objective reduces to one classification-style loss on prompt, preferred and rejected triples, with no reward model and no sampling during training [7]. Anthropic's Constitutional AI swaps human harmlessness labels for a model's choices under written principles and reports more harmless behaviour at little cost to helpfulness [15].

Which algorithm wins is unsettled. DPO's original experiments stop at 6B parameters [7]. An ICML 2024 study claims a well-tuned PPO beats DPO on every testbed, including 22.4% against 0.0% on CodeContests, although PPO had ground-truth test-case rewards on the code tasks [21]. Meta reports the opposite for Llama 3: DPO needed less compute and performed better, a qualitative statement without numbers [1].
An archived OpenAI cookbook positions DPO for subjective quality such as tone, clarity and brand voice, recommends running SFT first, and says it is not suited to learning new tasks [13]. The signal is noisy: InstructGPT's labellers agreed with each other only 72.6% to 77.3% of the time [3]. It is also biased: an Anthropic study, read at abstract level, found that humans and preference models sometimes prefer convincingly written sycophantic answers over correct ones [16].

## Rewards drive reasoning models where a checker exists

RL from rewards scores the model's own outputs. GRPO, a PPO variant, samples a group of answers per prompt and uses the group's mean reward as the baseline instead of a learned value network [11]. DeepSeek-R1-Zero applied it to a base model with no SFT, using only rule-based accuracy and format rewards, and raised AIME 2024 pass@1 from **15.6% to 77.9%** [4]. The shipped R1 nonetheless interleaved SFT and RL in four stages, because R1-Zero's reasoning was hard to read and mixed languages [4]. Lambert's RLHF book calls this approach RL with verifiable rewards and credits it for the first reasoning models [8].

Managed services expose the same idea as reinforcement fine-tuning with graders. Amazon Bedrock, which uses GRPO, advises it when success criteria are clear and measurable, SFT first if rewards sit at 0%, and no RL if they exceed 95% [14]. I could not retrieve OpenAI's own reinforcement fine-tuning guide, so its usage advice is omitted here.

The limits are concrete. DeepSeek avoided neural reward models for reasoning because they invite reward hacking, and reports that writing lacks reliable rewards and that slow evaluation blocked large-scale RL for software engineering [4]. Microsoft warns that rising reward proves nothing if the model exploits the grader [2].

Whether this training adds capability is disputed. DeepSeekMath's authors found RL improved majority-vote accuracy but not pass@K, and attributed the gain to boosting correct answers already in the model's top samples [11]. A NeurIPS 2025 paper, read at abstract level, reports base models outscoring RL-trained ones at large k and concludes that no fundamentally new reasoning patterns emerge [22]. A 2025 survey records the opposing finding that, with enough training, RL discovers solution paths the base model lacks entirely [23].

## Conclusion

The practical rule is to ask what supervision you can produce cheaply and trust. Gold answers point to SFT, ranked pairs to preference tuning, and a dependable scorer to RL, in that order of cost. The later stages usually build on SFT, since comparisons and rewards mostly amplify behaviour the model already produces at some rate [14][11].

## Sources

[1] The Llama 3 Herd of Models. https://arxiv.org/html/2407.21783
[2] Training in Microsoft Foundry. https://learn.microsoft.com/en-us/azure/foundry/fine-tuning/overview
[3] Training language models to follow instructions with human feedback (InstructGPT). https://ar5iv.labs.arxiv.org/html/2203.02155
[4] DeepSeek-R1: Incentivizing Reasoning Capability in LLMs via Reinforcement Learning. https://arxiv.org/html/2501.12948
[5] Large Language Model Post-Training: A Unified View of Off-Policy and On-Policy Learning. https://arxiv.org/html/2604.07941
[6] SFT Trainer (Hugging Face TRL docs). https://huggingface.co/docs/trl/sft_trainer
[7] Direct Preference Optimization: Your Language Model is Secretly a Reward Model. https://arxiv.org/html/2305.18290v3
[8] RLHF Book, chapter 7 (reasoning training and RLVR). https://rlhfbook.com/c/07-reasoning
[9] LoRA: Low-Rank Adaptation of Large Language Models. https://ar5iv.labs.arxiv.org/html/2106.09685
[10] QLoRA: Efficient Finetuning of Quantized LLMs. https://arxiv.org/abs/2305.14314
[11] DeepSeekMath: Pushing the Limits of Mathematical Reasoning in Open Language Models. https://arxiv.org/html/2402.03300
[12] OpenAI: Supervised fine-tuning. https://developers.openai.com/api/docs/guides/supervised-fine-tuning
[13] OpenAI Cookbook: Fine-tuning techniques: Choosing between SFT and DPO. https://developers.openai.com/cookbook/examples/fine_tuning_direct_preference_optimization_guide
[14] Customize a model with reinforcement fine-tuning in Amazon Bedrock. https://docs.aws.amazon.com/bedrock/latest/userguide/reinforcement-fine-tuning.html
[15] Constitutional AI: Harmlessness from AI Feedback. https://ar5iv.labs.arxiv.org/html/2212.08073
[16] Towards Understanding Sycophancy in Language Models. https://arxiv.org/abs/2310.13548
[17] Vertex AI: supervised fine-tuning for Gemini. https://docs.cloud.google.com/vertex-ai/generative-ai/docs/models/gemini-supervised-tuning
[18] LoRA Learns Less and Forgets Less. https://arxiv.org/abs/2405.09673
[19] Amazon Bedrock: Customize a model with distillation. https://docs.aws.amazon.com/bedrock/latest/userguide/model-distillation.html
[20] OpenAI: Deprecations. https://developers.openai.com/api/docs/deprecations
[21] Is DPO Superior to PPO for LLM Alignment? A Comprehensive Study. https://arxiv.org/html/2404.10719v3
[22] Does Reinforcement Learning Really Incentivize Reasoning Capacity in LLMs Beyond the Base Model? https://arxiv.org/abs/2504.13837
[23] Reinforcement Learning Meets Large Language Models: A Survey of Advancements and Applications Across the LLM Lifecycle. https://arxiv.org/html/2509.16679v1
