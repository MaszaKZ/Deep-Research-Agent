Between late 2023 and late 2026, the price per million tokens for leading large language model (LLM) APIs experienced a steep downward trajectory, dropping by nearly an order of magnitude on standard flagship endpoints and by several orders of magnitude when measured per unit of benchmark capability [1][2][3][4]. On a nominal basis, OpenAI’s primary flagship API pricing fell 9.4-fold from $30.00 input / $60.00 output per million tokens (GPT-4 in early 2023) to $2.00 input / $10.00 output (GPT-6.1 Sol in late 2026) [1][2]. Anthropic’s top-tier Opus series dropped from $15.00 / $75.00 to $4.00 / $20.00 [1][2], while workhorse models like Claude Sonnet declined from $3.00 / $15.00 to $2.00 / $10.00 [1][2]. Concurrently, the market stratified: providers introduced ultra-frontier reasoning tiers priced between $8.00–$10.00 input and $40.00–$50.00 output [1][8], while lightweight distilled models dropped to $0.10 input and $0.50 output [1][8].

When normalized for fixed intelligence levels (e.g., matching original GPT-4 performance), prices collapsed at rates between 10× and 40× per year (roughly a 47% drop per quarter) [3][4]. This structural deflation was driven by a combination of generational hardware leaps (particularly NVIDIA's transition from Hopper to Blackwell architectures) [5][6], architectural inference efficiencies (Mixture-of-Experts routing, FP4/FP8 quantization, and speculative decoding) [5][6], and intense market pressure from high-performing open-weights models [7][8]. However, physical infrastructure bottlenecks—specifically accelerator supply, high-bandwidth memory (HBM), and datacenter power—established an economic floor beneath pricing [7].

---

### Historical API Pricing Trajectories (2023–2026)

API token pricing evolved across distinct model tiers: flagship workhorses, new ultra-frontier/reasoning tiers, and lightweight models.

#### Flagship and Frontier Tiers
* **OpenAI:** In April 2023, standard `gpt-4` debuted at $30.00 input and $60.00 output per million tokens [2]. Successive iterations reduced costs, reaching $2.00 / $8.00 with GPT-4.1 and $1.25 / $10.00 with GPT-5 in September 2025 [1][2]. While intermediate versions experienced fluctuations—such as GPT-5.5 listing at $5.00 / $30.00 in May 2026 [1][2]—OpenAI subsequently established the workhorse flagship GPT-6.1 Sol at $2.00 / $10.00 in October 2026 [1][2]. Above this tier, OpenAI established a high-capability tier, introducing GPT-6 Astra at $10.00 / $50.00 and GPT-6.2 Astra at $8.00 / $40.00 [1][8].
* **Anthropic:** Claude 3 Opus launched in March 2024 at $15.00 input and $75.00 output [1][2]. This price held through Opus 4 and 4.1 before falling to $5.00 / $25.00 (Opus 4.5 and 5) and reaching $4.00 / $20.00 with Opus 5.5 in October 2026 [1][2]. Anthropic’s mid-tier workhorse, Claude Sonnet, held steady at $3.00 / $15.00 across six versions (Claude 3 Sonnet through Sonnet 4.6) before dropping to $2.00 / $10.00 with Sonnet 5 and 5.5 [1][2]. Similar to OpenAI, Anthropic introduced an ultra-premium tier, Claude Fable, priced at $10.00 / $50.00 (later $8.00 / $40.00 for Fable 5.2) [1][8].
* **Google:** Gemini 1.5 Pro debuted in April 2024 at $7.00 input / $21.00 output before being lowered to $1.25 / $5.00 [1][2]. Subsequent enterprise generations moved between $2.00 / $12.00 (Gemini 3.1 Pro Preview) and $2.00 / $10.00 promotional rates ($4.00 / $20.00 list) for Gemini 4 Argon and Carbon [1][2].

#### Lightweight and Distilled Tiers
Small models experienced aggressive deflation followed by divergence as context window capacities expanded:
* OpenAI's small-model pricing moved from `gpt-3.5-turbo-0125` at $0.50 / $1.50 in early 2024 [2] and GPT-4o mini at $0.15 / $0.60 [1] down to $0.10 input and $0.50 output per million tokens with GPT-6 Luna [1][2][8].
* Anthropic's Claude 3 Haiku launched at $0.25 / $1.25 in March 2024 [1][2]. Although intermediate versions like Haiku 4.5 rose to $1.00 / $5.00 [1][2], Claude Haiku 5.5 reduced standard short-prompt (<100K tokens) pricing down to $0.10 / $0.50 [1][8].
* Google’s lightweight pricing shifted from Gemini 1.5 Flash at $0.075 / $0.30 to higher pricing tiers for Gemini 3.5 Flash ($1.50 / $9.00) before settling at $0.75 / $3.75 promotional rates for Gemini 3.8 Flash [1][2].

#### Historical Pricing Comparison Across Providers (Per 1M Tokens)

| Provider | Model Tier | Historical Launch Price (2023–2024) | Late 2026 Price | Overall Price Trend |
| :--- | :--- | :--- | :--- | :--- |
| **OpenAI** | Flagship Workhorse | $30.00 In / $60.00 Out (GPT-4) [1][2] | $2.00 In / $10.00 Out (GPT-6.1 Sol) [1][2] | ~9.4× decline (blended 3:1) [2] |
| **OpenAI** | Ultra-Frontier | *Tier did not exist* | $8.00–$10.00 In / $40.00–$50.00 Out (GPT-6/6.2 Astra) [1][8] | New premium tier established [1][8] |
| **OpenAI** | Small / Distilled | $0.50 In / $1.50 Out (GPT-3.5 Turbo) [2] | $0.10 In / $0.50 Out (GPT-6 Luna) [1][2][8] | ~5× decline on input; 3× on output [2] |
| **Anthropic** | Flagship Workhorse | $15.00 In / $75.00 Out (Claude 3 Opus) [1][2] | $4.00 In / $20.00 Out (Claude Opus 5.5) [1][2] | 3.75× decline (blended 3:1) [2] |
| **Anthropic** | Mid-Tier Workhorse | $3.00 In / $15.00 Out (Claude 3 Sonnet) [1][2] | $2.00 In / $10.00 Out (Claude Sonnet 5.5) [1][2] | 33% decline [1][2] |
| **Anthropic** | Ultra-Frontier | *Tier did not exist* | $8.00–$10.00 In / $40.00–$50.00 Out (Claude Fable) [1][8] | New premium tier established [1][8] |
| **Anthropic** | Small / Distilled | $0.25 In / $1.25 Out (Claude 3 Haiku) [1][2] | $0.10 In / $0.50 Out (Claude Haiku 5.5, <100K) [1][8] | 60% decline on standard context [1][8] |
| **Google** | Flagship Workhorse | $7.00 In / $21.00 Out (Gemini 1.5 Pro) [1][2] | $2.00 In / $10.00 Out (promo) to $4.00 / $20.00 [1][2] | Net decline from initial peak [1][2] |

#### Mechanism of Reductions
Price deflation did not occur primarily through providers lowering the prices of existing deployed models. Analysis of historical endpoints shows that providers repriced existing checkpoints rarely: OpenAI repriced only 5 of 77 endpoints, Google repriced 2 of 23, and Anthropic repriced 1 of 26 [2]. Instead, price reductions were executed almost entirely by deploying newer, architecturally distinct model generations at lower price schedules [2].

---

### Deflation per Unit of Capability and the Shift to Reasoning Costs

Tracking list prices per raw token understates the magnitude of cost deflation for delivered intelligence. When price is measured against fixed performance benchmarks, the cost of intelligence fell exponentially [3][4].

According to research from Epoch AI, the cost per token required to match or exceed performance thresholds on major academic benchmarks (such as MMLU, GPQA Diamond, and LMSys Chatbot Arena) declined at rates between 10× and 40× per year (or roughly 47% per quarter) [3][4]:
* **GPT-4 Benchmark Equivalent:** In March 2023, achieving GPT-4-level performance (an MMLU score $\ge 86.0$ or GPQA Diamond score $\ge 33.0$) cost $37.50 per million blended tokens (3:1 input/output ratio) [3]. By late 2024, Microsoft’s Phi-4 achieved that GPQA threshold at $0.12 per million tokens [3], and by February 2025, Gemini 2.0 Flash matched the MMLU threshold at $0.18 per million tokens—a greater than 200-fold decline in under two years [3].
* **Chatbot Arena Performance:** A GPT-4 Turbo score threshold (ELO $\ge 1,256.0$), which cost $15.00 per million tokens in late 2023, was reached by DeepSeek-V3 in December 2024 at $0.48 per million tokens [3].
* **Problem-Solving Task Costs:** For specialized reasoning benchmarks, the cost reductions were even sharper. OpenAI’s o3 scored 75% on GPQA Diamond at launch in January 2025 at an average cost of $0.30 per question; less than 18 months later, GPT-5.6 Luna reached the same score at $0.0004 per question, representing a 725-fold cost reduction [4].

#### The Reasoning Token Caveat
While nominal price per token fell, total cost dynamics changed with the widespread deployment of reasoning models beginning with OpenAI's o1 in late 2024 [3][4]. Reasoning models generate hidden "thinking" or deliberation tokens that are billed as output tokens [1][3][4]. Consequently, while the cost per token to run underlying models dropped, real-world cost per task became heavily dependent on deliberation length and token volume [1][3][4].

---

### Hardware and Infrastructure Efficiency Gains

A primary driver of reduced inference costs was the transition in datacenter compute hardware, specifically from NVIDIA’s Hopper generation (HGX H100/H200) to the Blackwell architecture (GB200/GB300 NVL72) [5][6].

While hourly rental costs for newer hardware increased, massive throughput gains drastically lowered the cost per delivered token [5][6]:
* **Total Cost of Ownership (TCO) Economics:** NVIDIA and SemiAnalysis benchmarks demonstrate that while a Blackwell GB300 NVL72 system has an hourly cost roughly 2× higher than Hopper ($2.65/hour vs. $1.41/hour per GPU equivalent), it achieves a 65× increase in token generation throughput (increasing from 90 tokens/sec/GPU to 6,000 tokens/sec/GPU on models like DeepSeek-R1) [5].
* **Cost Per Million Tokens (CPMT):** For workloads like DeepSeek-R1, hardware improvements lowered direct inference cost from $4.20 per million tokens on Hopper to $0.12 per million tokens on Blackwell—a 35-fold reduction [5].
* **Tokens Per Dollar:** Across various interactivity constraints, SemiAnalysis reported that Blackwell and Blackwell Ultra delivered a 9.7× to 65× improvement in tokens delivered per dollar compared to Hopper [6]. On an energy-efficiency basis, Blackwell achieved up to 50× higher token throughput per megawatt (2.8 million tokens/sec/MW vs. 54,000 tokens/sec/MW on Hopper) [5].

---

### Model Architecture and Inference Serving Optimizations

Alongside silicon improvements, algorithmic and software optimizations substantially reduced the compute required per token:

1. **Mixture-of-Experts (MoE) Sparsity:** Mainstream models transitioned from dense architectures to MoE designs [5][6]. MoE activates only a subset of total parameters per token, lowering FLOP requirements per forward pass while retaining large model capacity [5][6].
2. **Reduced Precision Quantization (FP8 and FP4):** The deployment of native FP8 and subsequent FP4 quantization formats doubled compute throughput and halved memory bandwidth demands without degrading benchmark scores [5][6]. SemiAnalysis benchmarks show that FP4 execution on rack-scale NVLink clusters delivered up to 100× higher performance compared to baseline FP8 configurations on H100 hardware [6].
3. **Disaggregated Prefill and Decode (PD Separation):** Decoupling the compute-bound prompt prefill phase from the memory-bandwidth-bound token decode phase maximized hardware utilization, preventing latency-bound idle cycles [5][6].
4. **Speculative Decoding and Multi-Token Prediction (MTP):** Deploying draft heads and small draft models enabled systems to predict and accept multiple tokens per step, significantly cutting generation latency and boosting decode throughput [5][6].
5. **Prompt Caching and Billing Structures:** Providers introduced KV-cache reuse, dropping the price of cached input tokens to between $0.01 and $0.20 per million tokens—a 90% to 95% discount compared to uncached context reads [1][8].

---

### Competitive Dynamics and Market Economics

API pricing trends were also shaped by market dynamics and provider competition:

* **The Open-Weights Ceiling:** The rapid emergence and performance parity of open-weights models (such as DeepSeek, Meta's Llama, Alibaba's Qwen, Z.ai's GLM, and Moonshot's Kimi) created an effective price ceiling [7][8]. Because these open models could be deployed across low-margin cloud hosting providers (e.g., CoreWeave, Cloudflare, DigitalOcean), closed API labs could no longer command premium prices for sub-frontier intelligence [7][8]. By late 2026, open-weights models accounted for 71.5% of token volume on major multi-model routing gateways (e.g., Vercel AI Gateway) while capturing only 23% of total spend [8].
* **Head-to-Head Duopoly Competition:** Direct rivalry between OpenAI and Anthropic reinforced downward price pressure, with each lab matching cuts and synchronizing releases to prevent developer churn given near-zero customer switching costs [8].
* **The Infrastructure Price Floor:** Despite competitive deflation, prices did not fall to zero. A physical and economic floor was maintained by compute availability limits, datacenter power availability, and supply bottlenecks in high-bandwidth memory (HBM) [7]. When compute shortages struck or providers hit datacenter capacity limits, aggressive price-cutting paused, prompting providers to increase rates, introduce peak-hour surcharges (such as DeepSeek raising V4 API pricing in August 2026), or split models into premium tiers [7][8].

## Sources

[1] AI API Price Changes 2026: Token Price Charts. https://inferencehub.org/blog/ai-api-price-changes-2026

[2] OpenAI vs Anthropic vs Google API price history | BroadRouter. https://broadrouter.com/blog/openai-anthropic-google-api-price-history

[3] LLM inference prices have fallen rapidly but unequally across tasks | Epoch AI. https://epoch.ai/data-insights/llm-inference-price-trends

[4] The plunging price of thought | Epoch AI. https://epoch.ai/publications/the-plunging-price-of-thought

[5] Rethinking AI TCO: Why Cost per Token Is the Only Metric That Matters. https://blogs.nvidia.com/blog/lowest-token-cost-ai-factories

[6] InferenceX v2: NVIDIA Blackwell Vs AMD vs Hopper - Formerly InferenceMAX | InferenceX. https://inferencex.semianalysis.com/blog/inferencex-v2-nvidia-blackwell-vs-amd-vs-hopper

[7] Beyond DeepSeek: China's 2026 model wave and the repricing of the AI stack. https://www.ssga.com/us/en/individual/insights/beyond-deepseek-chinas-2026-model-wave-and-the-repricing-of-the-ai-stack

[8] Why Are OpenAI and Anthropic Cutting AI Prices?. https://capitalandcompute.net/blog/why-are-openai-and-anthropic-cutting-prices/