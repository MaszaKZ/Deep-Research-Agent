Post-training transforms a broadly pretrained base language model into an instruction-following, aligned, and reasoning-capable AI system [1][2]. The three main post-training paradigms are:

1. **Supervised Fine-Tuning (SFT):** Used first to establish baseline instruction-following, syntax, task competence, and output formatting through imitation learning on prompt-response demonstrations [1][5].
2. **Preference Tuning (e.g., DPO, KTO, SimPO):** Used to guide subjective qualities (tone, style, safety, helpfulness) by contrasting preferred versus rejected outputs without the computational overhead of training reward models or running active reinforcement learning (RL) loops [2][5][6].
3. **Reinforcement Learning from Rewards (PPO-based RLHF and GRPO-based RLVR):** Used for complex multi-step reasoning, active error self-correction, and exploration where outcome correctness can be verified automatically or evaluated through reward models [1][3][4].

Modern frontier post-training pipelines rarely select just one approach in isolation; instead, they deploy these methods sequentially across staged training workflows [1][4].

---

### 1. Supervised Fine-Tuning (SFT)

#### Mechanics and Formulation
Supervised Fine-Tuning operates in an off-policy regime using externally prepared datasets of prompt-response pairs $(x_i, y_i)$ [1][5]. The model is trained by minimizing standard autoregressive cross-entropy loss against target token sequences, conditioning on the prompt [5]. In doing so, SFT expands effective support (making latent behaviors from pretraining reliably accessible) and reshapes the model’s policy distribution [1].

#### When SFT Is Used
* **Foundational Instruction-Following:** SFT is used as the initial post-training stage to turn next-token base predictors into conversational assistants that reliably adhere to instructions [1][6].
* **Format and Schema Enforcement:** It is used when strict output formats are required, such as structured JSON schemas, markdown parsing, or specific system delimiters (e.g., `<think>...</think>` tags) [4][5].
* **Domain Adaptation and Demonstrations:** It is applied when clear input-output examples exist, such as code generation with unit tests, domain-specific Q&A, or translation pairs [5].

#### Limitations
* **Imitation Capping:** SFT relies on human or synthetic demonstrations, capping performance at the level of the demonstrator and discouraging exploration beyond human-annotated pathways [4].
* **Exposure Bias and Compounding Errors:** Because training relies strictly on teacher-forced reference trajectories rather than model-generated rollouts, small generation errors during free inference can compound down the generation chain [1].
* **Binary Objective:** SFT evaluates responses in terms of strict token matching; it possesses no comparative mechanism to distinguish between a "good" response and a "better" response [5].

---

### 2. Preference Tuning

Preference tuning directly adjusts language models based on relative feedback, learning to favor desirable behaviors over undesirable ones [2][6].

#### Mechanics and Key Variants
* **Direct Preference Optimization (DPO):** Formulated under the Bradley-Terry preference model, DPO directly derives a maximum likelihood objective on offline preference triplets $(x, y_w, y_l)$, where $y_w$ is the chosen response and $y_l$ is the rejected response [2][5]. By mathematically reparameterizing reward in terms of policy probability ratios relative to a frozen reference model ($\pi_{ref}$), DPO avoids training a separate reward model or executing on-policy RL updates [2][5][6].
* **Kahneman-Tversky Optimization (KTO):** Grounded in prospect theory, KTO trains on unpaired, binary signals (individual responses labeled simply as desirable or undesirable) evaluated against a reference utility baseline [6].
* **Simple Preference Optimization (SimPO):** A lightweight variant that eliminates the reference model ($\pi_{ref}$) altogether, using length-normalized log-probabilities with a target margin $\gamma$ to halve training memory requirements and accelerate alignment [6].

#### When Preference Tuning Is Used
* **Subjective Alignment:** Ideal when the downstream objective involves nuanced stylistic attributes—such as tone steering, politeness, brand voice, and general helpfulness—where writing a single ground-truth reference is difficult [5].
* **Safety and Guardrailing:** Commonly applied to teach models to safely refuse hazardous or toxic queries by penalizing non-compliant responses [1][2].
* **Compute and Engineering Constraints:** Used when teams lack the compute budget, memory infrastructure, or stability needed to run multi-model online RL loops [2][5].

#### Limitations
Offline preference algorithms like standard DPO struggle with multi-step reasoning because coarse, response-level scalar preference fails to identify and rectify intermediate errors in long logic chains [2]. Offline tuning can also suffer from length and stylistic bias (reward hacking), favoring longer or sycophantic responses [2].

---

### 3. Reinforcement Learning from Rewards

Reinforcement learning uses an active, on-policy optimization loop: the policy model generates rollouts dynamically, receives a scalar reward, and updates its parameters to maximize expected reward while penalizing drift via Kullback–Leibler (KL) divergence [1][3][4].

#### Mechanics: PPO vs. GRPO
* **Proximal Policy Optimization (PPO):** A traditional actor-critic framework. It computes Generalized Advantage Estimation (GAE) using a separate learned value model (critic) that predicts expected future token rewards, alongside a learned neural reward model and a reference model [3][6]. PPO clips its surrogate policy objective to avoid destabilizing policy updates [3][6].
* **Group Relative Policy Optimization (GRPO):** Introduced in DeepSeekMath and utilized in DeepSeek-R1, GRPO removes the critic model entirely [1][3]. For each prompt $q$, the policy generates a group of $G$ candidate completions $\{o_1, o_2, \dots, o_G\}$ [3][4]. It computes a group baseline by calculating the mean reward and normalizes advantages using the intra-group standard deviation [3]:
  $$\hat{A}_i = \frac{r_i - \text{mean}(r_1, \dots, r_G)}{\text{std}(r_1, \dots, r_G)}$$
  By replacing the critic network (which is typically as large as the actor model), GRPO roughly halves GPU memory requirements during RL training [2][3].

#### Reward Signal Paradigms: Learned Rewards vs. Verifiable Rewards (RLVR)
* **Model-Based Rewards (RLHF):** Rewards are output by a neural reward model trained on human preference data. This approach is prone to reward hacking and misspecification when trained over extended iterations [2][4].
* **Reinforcement Learning with Verifiable Rewards (RLVR):** Used extensively in reasoning models (such as DeepSeek-R1), RLVR bypasses neural reward models in favor of deterministic, programmatic verifiers [1][3][4]. Rewards are assigned based strictly on final outcome correctness (e.g., exact mathematical match, passing automated unit tests) and adherence to structural tags (`<think>...</think>`) [1][4].

#### When Reinforcement Learning Is Used
* **Complex Multi-Step Reasoning:** Crucial for STEM, formal mathematics, and code generation where the model must self-correct intermediate logic errors across long chains of thought [1][2][4].
* **Mitigating Compounding Rollout Errors:** Because the model generates its own training tokens on-policy, RL addresses exposure bias and deployment mismatch that off-policy SFT cannot resolve [1].
* **Incentivizing Emergent Problem-Solving:** Outcome-driven RLVR encourages the autonomous discovery of test-time verification strategies, self-reflection, and increased thinking capacity without imposing human demonstration bias [4].

#### Limitations
* **Hardware Overhead:** Traditional PPO requires maintaining four models in GPU memory simultaneously (policy, critic, reward, reference), demanding substantial cluster resources and delicate hyperparameter tuning [2][3].
* **Formatting and Readability Degradation:** Pure rule-based RLVR on reasoning tasks can lead to severe language-mixing, broken prose, and deteriorated readability in conversational contexts [4].

---

### Comparative Evaluation

| Post-Training Method | Primary Learning Regime | Memory & Compute Demands | Reward / Feedback Mechanism | Primary Use Cases | Key Vulnerabilities & Limitations |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Supervised Fine-Tuning (SFT)** | Off-policy (static external datasets) [1] | Low to moderate; standard autoregressive training [5] | Next-token cross-entropy loss against reference labels [5] | Cold-starting base models; format adherence; domain imitation [1][5] | Exposure bias; inability to self-correct; capped by demonstrator skill [1][4] |
| **Direct Preference Optimization (DPO)** | Off-policy (static pairwise datasets) [1][2] | Moderate; requires policy and reference models [2][6] | Closed-form implicit reward via Bradley-Terry objective [2] | Subjective alignment (tone, helpfulness); safety guardrailing [2][5] | Response-length/style hacking; lacks step-level error handling for logic [2] |
| **RLHF (via PPO)** | On-policy (learner-generated rollouts) [1] | Very high; requires actor, critic, reference, and reward models in memory [2][3] | Learned neural reward model combined with GAE critic [3][6] | General human alignment, open-domain helpfulness, complex ranking [2][6] | Substantial memory footprint; hyperparameter sensitivity; reward hacking [2][3][4] |
| **RLVR (via GRPO)** | On-policy (learner-generated candidate groups) [1][3] | Moderate to high; eliminates the critic network, halving memory vs. PPO [2][3] | Deterministic outcome verifiers (unit tests, math checks, format rules) [1][4] | Deep mathematical reasoning, competitive programming, STEM logic [3][4] | Language mixing; degraded conversational prose; limited to verifiable tasks [4] |

---

### Integrated Post-Training Workflows

Modern state-of-the-art models do not treat these methods as mutually exclusive. A representative modern post-training architecture—exemplified by systems like DeepSeek-R1—combines these approaches into an integrated sequence [4]:

1. **Initial Support Expansion (SFT):** The base model is briefly fine-tuned on formatted demonstrations to teach syntax, prompt conditioning, and tagging conventions [1][4].
2. **Exploration and Reasoning Expansion (RLVR with GRPO):** The model undergoes large-scale on-policy RL using deterministic verification to autonomously scale chain-of-thought capabilities, self-reflection, and mathematical correctness [3][4].
3. **Consolidation and Rejection Sampling (SFT):** The most accurate, coherent reasoning rollouts discovered during RL are curated and mixed with broad instruction data for a secondary SFT phase to restore linguistic consistency [4].
4. **Final Preference Alignment (DPO / Short-Cycle RLHF):** A final alignment pass over a limited step budget polishes conversational safety, formatting tone, and human preference adherence without triggering reward hacking [4].

## Sources

[1] Large Language Model Post-Training: A Unified View of Off-Policy and On-Policy Learning. https://arxiv.org/html/2604.07941

[2] A Comprehensive Survey of Direct Preference Optimization: Datasets, Theories, Variants, and Applications. https://arxiv.org/html/2410.15595v3

[3] Understanding GRPO: PPO without the critic. https://huggingface.co/blog/garg-aayush/derive-grpo-loss

[4] DeepSeek-R1 incentivizes reasoning in LLMs through reinforcement learning | Nature. https://nature.com/articles/s41586-025-09422-z

[5] Post-Training LLMs: When to Use SFT, DPO, PPO, and GRPO. https://saketv.substack.com/p/post-training-llms-when-to-use-sft

[6] A Guide to Reinforcement Learning Post-Training for LLMs: PPO, DPO, GRPO, and Beyond. https://huggingface.co/blog/karina-zadorozhny/guide-to-llm-post-training-algorithms