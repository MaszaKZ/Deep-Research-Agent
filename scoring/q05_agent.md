Between late 2023 and late 2026, the price per million tokens across leading large language model (LLM) APIs experienced an unprecedented collapse. For a fixed level of capability (such as original GPT-4-level performance), token costs fell by over **99.8%**, dropping from a blended $37.50 per million tokens ($30 input / $60 output) at GPT-4's release down to under $0.06 per million tokens on hosted lightweight and open-weight models [1][2]. At the frontier flagship tier, nominal list prices declined roughly **12-fold**, with the median new frontier model falling to $1.25 per million input tokens and $4.40 per million output tokens by late 2026 [1][2].

This dramatic price deflation was driven by four reinforcing catalysts:
1. **Structural billing innovations**, specifically prompt caching discounts (offering 50% to 90% off) and asynchronous batch processing tiers (offering 50% off) [4][5].
2. **Algorithmic and architectural breakthroughs**, including sparsely activated Mixture-of-Experts (MoE) architectures, Multi-head Latent Attention (MLA), KV cache compression, native low-precision quantization (FP8, FP4), speculative decoding, and rapidly optimizing inference engines (TensorRT-LLM, vLLM, SGLang) [1][6][7][9].
3. **Hardware generational shifts**, notably the transition from NVIDIA Hopper (H100/H200) to Blackwell (B200, GB200, and GB300 NVL72) systems, disaggregated prefill/decode serving architectures, and higher compute density per megawatt [7][9].
4. **Market dynamics and margin compression**, spurred by the "DeepSeek price shock," intense open-weights competition (Llama, Mistral, Qwen), and hyperscalers driving standard text generation margins toward breakeven to secure developer lock-in and enterprise cloud migrations [1][8][10].

---

### Historical Pricing Trajectory (2023–2026)

In early 2023, frontier intelligence was priced as a scarce premium commodity. OpenAI's original GPT-4 launched in March 2023 at **$30.00 per million input tokens** and **$60.00 per million output tokens** [1]. Over the subsequent 36 months, successive generations systematically undercut previous tiers while expanding context windows and reasoning capabilities [1][2].

#### Provider Trajectories

* **OpenAI:** OpenAI reduced flagship costs through GPT-4 Turbo in November 2023 ($10 input / $30 output) and GPT-4o in May 2024 ($5 input / $15 output, later reduced to $2.50 / $10) [1]. In July 2024, OpenAI introduced GPT-4o mini at **$0.15 input / $0.60 output**, delivering GPT-4-class performance at a 200-fold cost reduction relative to the original GPT-4 base rate [1]. Subsequent releases balanced price and capability: GPT-4.1 (April 2025) launched at $2.00 / $8.00, and GPT-5.4 (March 2026) reached $2.50 / $15.00 [1].
* **Google:** Google targeted low-cost high-throughput generation with the Gemini family. Gemini 1.0 Pro launched in December 2023 at $0.125 / $0.375 per million tokens [1]. In May 2024, Gemini 1.5 Pro launched at $3.50 / $10.50 before being cut by 64% in October 2024 to $1.25 / $5.00 [1]. Meanwhile, Gemini 1.5 Flash debuted in May 2024 at $0.35 / $0.53 and was cut by 78% in August 2024 to **$0.075 / $0.30** per million tokens, followed by Gemini 2.0 Flash in 2025 at $0.10 / $0.40 [1].
* **Anthropic:** Anthropic bifurcated its lineup across Claude Haiku, Sonnet, and Opus. Claude 3 Haiku launched at $0.25 / $1.25 per million tokens [1]. Claude Sonnet held a fixed price point of **$3.00 input / $15.00 output** across Claude 3 (March 2024), Claude 3.5 Sonnet (June 2024), and Claude 4.6 (2026), absorbing major performance increases at a static nominal price [1]. Claude 3 Opus launched in March 2024 at a premium of $15.00 / $75.00, holding for over a year until Claude Opus 4.5 cut pricing by 67% to $5.00 / $25.00 around November 2025 [1].
* **Open-Weights and DeepSeek Disruption:** In September 2024, Mistral slashed Mistral Small by 90% (from $1/$3 down to $0.10/$0.30) and Mistral Large from $3/$9 to $2/$6 [1]. In December 2024, DeepSeek introduced DeepSeek V3 at **$0.14 input / $0.28 output** per million tokens [1]. In January 2025, DeepSeek released DeepSeek R1 at **$0.55 input / $2.19

## Sources

[1] AI Price Index: LLM API Costs Fell 300x (2023-2026). https://tokencost.app/blog/ai-price-index

[2] LLM API Pricing History: Every Price Drop Since 2023. https://gravity.fast/data/llm-api-price-history/

[4] How to Reduce AI API Costs: Prompt Caching, Batch Discounts, and Real-Time Monitoring. https://www.belarc.com/blog/reduce-ai-api-costs

[5] Prompt Caching in the API | OpenAI. https://openai.com/index/api-prompt-caching/

[6] Inference Cost Per Token 2026: The Real AI Hardware Economics. https://www.siliconreport.com/inference-cost-per-token-economics-2026-22d409d7

[7] NVIDIA Blackwell Leads on SemiAnalysis InferenceMAX v1 Benchmarks | NVIDIA Technical Blog. https://developer.nvidia.com/blog/nvidia-blackwell-leads-on-new-semianalysis-inferencemax-benchmarks/

[8] The Inference Price War: OpenAI Cut Prices 20% and Margins Are Collapsing - Brian Blair. https://brianblair.net/llm-pricing/

[9] InferenceX v2: NVIDIA Blackwell Vs AMD vs Hopper - Formerly InferenceMAX | InferenceX. https://inferencex.semianalysis.com/blog/inferencex-v2-nvidia-blackwell-vs-amd-vs-hopper

[10] AI inference economics in 2026: GPT, Claude, Gemini, and the pricing war that is rewriting the application stack: Deluair Consultancy. https://deluair.com/consultancy/insights/ai-inference-economics-2026