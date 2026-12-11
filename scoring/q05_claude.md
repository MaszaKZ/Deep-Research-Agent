# LLM API prices per million tokens, December 2023 to December 2026

The price of a fixed level of capability has collapsed: published estimates put the decline at roughly 5x to 50x per year, depending on the benchmark and method [1][2][3][5]. The list price of each vendor's best model has not followed the same path. Flagship prices fell steeply through 2024 and most of 2025, then successors launched at higher prices at OpenAI and Google from late 2025, and both OpenAI and Anthropic added a premium tier above their old flagship in 2026 [12][16][21]. The fall is explained mainly by model and software efficiency, with hardware gains and competition contributing; the rebound at the top reflects heavier models, demand pressure and vendors pricing for capability [5][26][32].

## What happened to list prices

Prices are USD per 1M tokens, input / output, at standard (non-batch, uncached) rates.

| Vendor | Late 2023 to mid 2024 | Low point for the flagship | December 2026 |
|---|---|---|---|
| OpenAI | GPT-4 Turbo $10 / $30 (6 Nov 2023) [6]; GPT-4o $2.50 / $10 (6 Aug 2024) [36] | GPT-5 $1.25 / $10 (7 Aug 2025) [10] | GPT-6.2 Sol $2 / $10; GPT-6.2 Astra $8 / $40 (17 Nov 2026) [12][13] |
| Anthropic | Claude 3 Opus $15 / $75; Sonnet $3 / $15 (4 Mar 2024) [14] | Opus 4.5 $5 / $25 (24 Nov 2025) [15] | Opus 5.5 $4 / $20 (22 Sep 2026); Fable 5.2 $8 / $40 (9 Nov 2026) [16][17] |
| Google | Gemini 1.5 Pro $3.50 / $10.50 (May 2024) [19] | Gemini 1.5 Pro $1.25 / $5 (1 Oct 2024) [18] | Gemini 4 Carbon $4 / $20 (from 1 Dec 2026) [21][22] |
| DeepSeek | n/a | deepseek-reasoner (R1) $0.55 / $2.19 (20 Jan 2025) [23] | deepseek-v4-pro $1.32 / $3.96 peak, $0.66 / $1.98 off-peak [24] |

**OpenAI.** The flagship input price fell eightfold in under two years, from $10 for GPT-4 Turbo to $1.25 for GPT-5 [6][10]. Then four successors in a row launched higher: GPT-5.2 at $1.75 / $14 (11 Dec 2025), GPT-5.4 at $2.50 / $15 (5 Mar 2026) and GPT-5.5 at $5 / $30 (24 Apr 2026) [11][12]. GPT-6 Sol reversed the run at $2 / $10 on 22 September 2026, while GPT-6 Astra opened a new top tier at $10 / $50, since cut to $8 / $40 [12][13].

**Anthropic.** Opus stayed at $15 / $75 and Sonnet at $3 / $15 from March 2024 until late 2025 [14][16]. Opus then dropped by two thirds to $5 / $25 with Opus 4.5 and to $4 / $20 with Opus 5.5; Sonnet 5 launched at $2 / $10 on 30 June 2026 [15][16]. Fable 5, a tier above Opus, arrived at $10 / $50 on 9 June 2026 and is now $8 / $40 [16][17].

**Google.** Gemini 1.5 Pro was cut 64% on input and 52% on output on 1 October 2024 [18]. Since then each generation has cost more: Gemini 2.5 Pro at $1.25 / $10 (April 2025), Gemini 3 Pro at $2 / $12 (18 November 2025), and Gemini 4 Carbon at $2 / $10 introductory, doubling to $4 / $20 on 1 December 2026 [19][20][21].

**Small models.** The cheap tier fell furthest. GPT-3.5 Turbo cost $1 / $2 in November 2023 [6]; GPT-4o mini, a stronger model, launched at $0.15 / $0.60 on 18 July 2024 [7], GPT-4.1 nano at $0.10 / $0.40 on 14 April 2025 [8], and GPT-6 Luna is $0.10 / $0.50 today [13]. The floor has stopped falling, though: OpenAI's cheapest listed input price was $0.05 (GPT-5 nano, August 2025) [10], and Google's current floor is $0.10 / $0.40 for Gemini 2.5 Flash-Lite [22].

## How fast prices fell at constant capability

Studies that hold capability fixed all find a rapid decline but differ by about an order of magnitude:

- a16z (November 2024) found 10x per year: the cheapest model scoring 42 on MMLU went from $60 per 1M tokens in November 2021 to $0.06 three years later [3].
- Epoch AI (March 2025) found 9x to 900x per year across benchmark thresholds, with a median of 50x, and warned that the fastest drops were recent and might not persist [1].
- The Stanford AI Index 2025 reported that GPT-3.5-level performance fell from $20.00 to $0.07 per 1M tokens between November 2022 and October 2024, a 280-fold drop [4].
- Gundlach and co-authors (arXiv, 2025, revised 2026) estimated 5x to 10x per year at fixed benchmark performance [5].
- Epoch AI (September 2026) measured cost per benchmark question with reasoning tokens included and found 13x per year, slowing as a capability level ages from about 75x per year at debut to about 4.7x two years later [2].

The spread comes from the choice of benchmark and threshold, the time window, and whether reasoning tokens are counted [1][2][5]. The AI Index figure is not fully independent, since it draws on Epoch's data [4]. OpenAI's Sam Altman has cited a similar rule of thumb of about 10x every 12 months [31].

The average price actually paid also kept falling in 2026. On OpenRouter it went from $0.88 per 1M paid tokens in early January to $0.14 in late November, an 84% fall; the report attributes 33 points of that to prompt caching and 28 points to a shift toward open-weight models [25]. This is a mix-shifted average on one marketplace, not a constant-capability index.

## What explains the decline

**Model and software efficiency** is the largest measured driver. Gundlach and co-authors attribute about 3x per year to algorithmic progress after removing hardware and competition effects [5]. Smaller models repeatedly matched older large ones at a fraction of the price, as with GPT-4o mini against GPT-3.5 Turbo [7]. Vendors credit their own cuts to engineering: OpenAI's 80% cut to o3 on 10 June 2025 ($10 / $40 to $2 / $8) was attributed to inference optimisation [9], and its July 2026 GPT-5.6 cut to "passing those gains on to customers" [34]. These are unaudited company statements. No source read separates the contributions of quantisation, distillation, batching and caching.

**Hardware** contributes less. The AI Index 2025 puts hardware cost declines at 30% per year and energy-efficiency gains at 40% per year [4]. Epoch AI estimates the performance per dollar of AI chips purchased grew 49% per year, nearly flat until mid-2024 and then stepping up [26]. Rates of this size cannot alone produce a 10x annual fall.

**Competition** compressed margins and set the floor. In May 2024 ByteDance priced about 99% below the Chinese industry average, Alibaba cut prices by up to 97% and Baidu made two models free [27]. DeepSeek's R1 launched in January 2025 at $0.55 / $2.19, far below Western reasoning models [23]. a16z lists open-source competition among the causes [3]. No primary source read shows a Western vendor cutting a list price in direct response to DeepSeek, so that link remains an inference.

**Discounts** lowered effective prices further. Batch processing is 50% off at all three main vendors, and cached input is now discounted 90% to 95% or more [13][17][22].

## Counter-trends

**Prices rose in places.** Claude 3.5 Haiku launched in November 2024 at $1 / $5, four times Claude 3 Haiku's $0.25 / $1.25, with Anthropic citing its increased intelligence [29]. Google raised Gemini 2.5 Flash input from $0.15 to $0.30 on 17 June 2025 while cutting output from $3.50 to $2.50 [28]. In China, Zhipu raised prices by at least 30% from 12 February 2026, citing sustained load and compute costs [32]. DeepSeek's current list prices carry peak-hour rates [24].

**Per-token price understates cost per task.** Gundlach and co-authors find the cost of running the best available model rising 3x to 18x per year, because frontier models consume far more tokens [5]. The Register reported OpenRouter data showing net costs up 49% to 92% on GPT-5.5 against GPT-5.4 despite claims of token efficiency [35]. Anthropic's tokenizer for Claude 4.7 and later produces about 30% more tokens for the same text, raising cost at an unchanged list price [17].

**Total spending is rising.** Bain estimates token costs halved between December 2024 and December 2025 while tokens consumed grew 450% [30]. On OpenRouter, tokens grew 52x and spend 8.4x during 2026 [25].

## Limits of the evidence

Whether tokens are sold below cost is unsettled. Epoch AI estimates a gross margin near 30% on OpenAI's GPT-5 bundle with an operating margin near zero [33]; reported margin figures from the press were not available to read at source. Several historical prices here (the GPT-4o and Gemini 1.5 Pro launch prices) come from dated secondary posts, not archived vendor pages. The claim that 2026 memory and GPU shortages pushed API prices up is made by analysts but is not documented in the sources read. No source offers a confident forecast of how long the decline continues.

## Sources

[1] LLM inference prices have fallen rapidly but unequally across tasks (Epoch AI). https://epoch.ai/data-insights/llm-inference-price-trends
[2] The plunging price of thought (Epoch AI). https://epoch.ai/publications/the-plunging-price-of-thought
[3] Welcome to LLMflation: LLM inference cost is going down fast (a16z). https://a16z.com/llmflation-llm-inference-cost/
[4] The 2025 AI Index Report: Research and Development (Stanford HAI). https://hai.stanford.edu/ai-index/2025-ai-index-report/research-and-development
[5] The Price of Progress: Algorithmic Efficiency and the Falling Cost of AI Inference (Gundlach et al., arXiv 2511.23455). https://arxiv.org/abs/2511.23455
[6] New models and developer products announced at DevDay (OpenAI). https://openai.com/blog/new-models-and-developer-products-announced-at-devday
[7] GPT-4o mini: advancing cost-efficient intelligence (OpenAI). https://openai.com/index/gpt-4o-mini-advancing-cost-efficient-intelligence/
[8] Introducing GPT-4.1 in the API (OpenAI). https://openai.com/index/gpt-4-1/
[9] o3 price drop (Simon Willison). https://simonwillison.net/2025/Jun/10/o3-price-drop/
[10] Introducing GPT-5 for developers (OpenAI). https://openai.com/index/introducing-gpt-5-for-developers/
[11] Introducing GPT-5.5 (OpenAI). https://openai.com/index/introducing-gpt-5-5/
[12] OpenAI API changelog. https://developers.openai.com/api/docs/changelog
[13] OpenAI API pricing. https://developers.openai.com/api/docs/pricing
[14] Introducing the next generation of Claude (Anthropic). https://www.anthropic.com/news/claude-3-family
[15] Introducing Claude Opus 4.5 (Anthropic). https://www.anthropic.com/news/claude-opus-4-5
[16] Claude Platform release notes. https://platform.claude.com/docs/en/release-notes/overview
[17] Claude Platform pricing. https://platform.claude.com/docs/en/about-claude/pricing
[18] Updated production-ready Gemini models, reduced 1.5 Pro pricing, increased rate limits, and more (Google Developers Blog). https://developers.googleblog.com/en/updated-production-ready-gemini-models-reduced-15-pro-pricing-increased-rate-limits-and-more/
[19] Gemini 2.5 Pro pricing (Simon Willison). https://simonwillison.net/2025/Apr/4/gemini-25-pro-pricing/
[20] Gemini 3 for developers (Google). https://blog.google/technology/developers/gemini-3-developers/
[21] Gemini API changelog. https://aistudio.google.com/docs/changelog
[22] Gemini API pricing. https://aistudio.google.com/docs/pricing
[23] DeepSeek-R1 release (DeepSeek API docs). https://api-docs.deepseek.com/news/news250120
[24] DeepSeek API models and pricing. https://api-docs.deepseek.com/quick_start/pricing
[25] State of AI 2026 (OpenRouter). https://openrouter.ai/state-of-ai-2026.md
[26] Performance per dollar of AI chips (Epoch AI). https://epoch.ai/data-insights/chip-performance-per-dollar
[27] China's AI price war: ByteDance, Alibaba and Baidu discounts (Fortune). https://fortune.com/asia/2024/05/22/china-ai-llm-price-war-discounts-bytedance-alibaba-baidu-iflytek/
[28] Gemini 2.5: updates to our family of thinking models (Google Developers Blog). https://developers.googleblog.com/en/gemini-2-5-thinking-model-updates/
[29] Claude 3.5 Haiku (Simon Willison). https://simonwillison.net/2024/Nov/4/haiku/
[30] Why is AI spending increasing as tokens get cheaper? (Fortune). https://fortune.com/2026/06/17/why-is-ai-spending-increasing-as-tokens-get-cheaper-jevons-paradox/
[31] Three Observations (Sam Altman). https://blog.samaltman.com/three-observations
[32] Zhipu raises prices (TrendForce News). https://www.trendforce.com/news/?p=53363
[33] Can AI companies become profitable? (Epoch AI). https://epoch.ai/gradient-updates/can-ai-companies-become-profitable
[34] Advancing the price-performance frontier with GPT-5.6 (OpenAI). https://openai.com/blog/advancing-the-price-performance-frontier-with-gpt-5-6
[35] GPT-5.5 may burn fewer tokens, but it always burns more cash (The Register). https://theregister.com/ai-and-ml/2026/05/08/gpt-55-may-burn-fewer-tokens-but-it-always-burns-more-cash/5237498
[36] Introducing Structured Outputs in the API (OpenAI). https://openai.com/index/introducing-structured-outputs-in-the-api/
