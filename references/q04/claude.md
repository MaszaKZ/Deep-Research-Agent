# How coding agents keep long sessions inside the context window

Coding agents do not rely on one trick. Published sources describe four families of technique, usually layered: (1) **compaction**, where the harness replaces older turns with a model-written summary when a token threshold is reached; (2) **pruning**, where old tool outputs are cleared or masked while the rest of the dialogue stays; (3) **offloading**, where state lives in files (instruction files, notes, progress logs, git, saved tool output) and is re-read when needed; and (4) **isolation and just-in-time loading**, where sub-agents, on-demand tool definitions and search keep material out of the main window in the first place. Claude Code uses all four. Vendors disagree on how far to trust summaries, and independent evidence on which method is best is thin.

## Why agents manage context at all

Two reasons recur. The first is quality: Anthropic describes context as a finite "attention budget" [1], and its API docs say accuracy and recall degrade as token count grows [23]. Chroma's 2025 study of 18 models found that reliability falls as input grows, even on simple tasks [18]. The second is cost: each request resends the history, so OpenAI's Codex team notes that data sent grows quadratically over a conversation unless prompt-cache hits keep it linear [11]. A larger window does not remove the problem. On current 1M-token models Claude Code still compacts near 400K tokens by default, a setting its docs justify by the cost of long sessions [4].

## Compaction: summarise and continue

In Claude Code, auto-compaction and the manual `/compact` command replace the conversation with a structured summary [2]. The summary keeps the user's requests and key code snippets, but detailed instructions from early in the conversation may be lost [3]. Recovery leans on disk more than on the summary: the project-root CLAUDE.md, auto memory, skill descriptions and any plan are reloaded, and up to five recently modified files come back as text or as a path [2]. Path-scoped rules and nested CLAUDE.md files are summarised away until a matching file is touched again [2]. Users can steer the summary with `/compact <focus>` or a "Compact Instructions" section in CLAUDE.md [3]. On current models the default trigger is about 367K tokens; older models compact at the 200K boundary [4]. Compaction is itself a large request and it invalidates the prompt cache [5]. `/clear` starts fresh at no cost and is recommended between unrelated tasks [5].

Other agents follow the same pattern with different triggers and summary formats:

| Agent | Trigger | What replaces the history | Escape hatch |
|---|---|---|---|
| Claude Code | About 367K tokens by default on 1M models; 200K boundary on older ones [4] | Structured summary plus files re-read from disk [2] | `/clear`, focused `/compact`, CLAUDE.md [3][5] |
| OpenAI Codex | Per-model token limit; numeric default not published [11] | Items from `/responses/compact`, including an opaque encrypted compaction item [11] | Manual `/compact` existed first [11] |
| Gemini CLI | 50% of the window by default (`model.compressionThreshold`) [13] | Compressed summary of the chat [13] | Threshold is configurable [13] |
| OpenHands | Condenser runs as the event history grows [14] | Summary of the middle; first events and recent tail kept [14] | n/a |
| Cursor | When the window fills; no threshold published [12] | Summary, described as lossy [12] | Chat history kept as a file the agent can search [12] |
| Amp | No automatic compaction promoted [15] | New thread started from a drafted prompt and file list [15] | "Handoff" [15] |

The clearest disagreement is over whether compaction should happen at all. Amp's "Handoff (No More Compaction)" post argues that summaries are lossy and encourage meandering threads with "summary on top of summary", and prefers focused new threads [15]. OpenAI goes the other way and makes the compressed state unreadable to humans: its compaction item is encrypted content said to preserve the model's "latent understanding" of the conversation [11]. Factory's own evaluation rated its incrementally merged structured summary above Anthropic's and OpenAI's approaches (3.70 vs 3.44 and 3.35 out of 5), but every method scored only 2.19 to 2.45 on tracking which files had been touched [20]. That is a vendor judging itself, so the ranking deserves caution.

## Pruning: clear tool outputs, keep the dialogue

Tool results dominate agent context, so several systems drop them selectively instead of summarising everything. Anthropic calls tool-result clearing one of the "safest lightest touch" forms of compaction [1]. Its API feature, context editing, clears the oldest tool results past a default of 100,000 input tokens, keeps the three most recent, and leaves a placeholder [7]. Anthropic reported a 29% gain on an internal agentic search evaluation from context editing alone, 39% with a memory tool added, and 84% lower token use on a 100-turn web search evaluation [8]. These are internal results without a published test set. Claude Code's cost docs confirm that it clears old tool results, without stating the rule [5]. Clearing also breaks the prompt cache [5][7].

The research precedent is SWE-agent, which collapses observations older than the last five steps into one line each; its ablation scored 18.0% against 15.0% with full history on SWE-bench Lite [19].

## Offloading: files as memory

What compaction would lose can be kept outside the window. In Claude Code, CLAUDE.md holds user-written rules and auto memory holds Claude's own notes; only the first 200 lines or 25KB of the memory index load at start, with topic files read on demand [6]. Anthropic's engineering posts describe structured note-taking (to-do lists, a NOTES.md file) that the agent reads back after a context reset [1]. For work spanning many windows, Anthropic states that compaction "isn't sufficient": its harness uses a feature list, a progress file, an init script and git commits, so each new session rebuilds its state from files [9].

Others treat the file system the same way. Manus calls it the agent's external memory and insists compression be restorable, for example dropping a web page's content but keeping its URL; it also rewrites a todo.md file to keep goals in recent context [16]. Cursor writes long tool outputs and terminal sessions to files and gives the agent its full chat history as a searchable file after summarisation [12].

## Isolation and just-in-time loading

Sub-agents compress by delegation. Each explores in its own window, possibly using tens of thousands of tokens, and returns a condensed summary of often 1,000 to 2,000 tokens [1]. Anthropic also recommends "just in time" retrieval: keep lightweight identifiers such as file paths and load data with tools like grep and glob when needed, instead of pre-loading it [1]. The same idea applies to tool definitions. Anthropic's tool search loads definitions on demand and reports cutting their token cost by over 85% [10]; Cursor reports 46.9% fewer total tokens in runs that used an MCP tool when descriptions were moved to files [12]. Both figures come from the vendors' own tests.

## What the evidence says, and where it is thin

The main independent study is JetBrains Research's "The Complexity Trap" (SWE-agent on SWE-bench Verified, 500 instances, five model configurations). Simply masking old observations roughly halved cost in four of five configurations, and LLM summarisation never significantly beat it. With Qwen3-Coder 480B, cost per instance was $1.29 raw, $0.61 masked and $0.64 summarised, with solve rates of 53.4%, 54.8% and 53.8%. Summarised runs were about 13 to 15% longer [17]. OpenHands reports a similar picture for its condenser: up to 2x lower per-turn cost with 54% versus 53% solved on a SWE-bench Verified subset, which shows no loss more than a gain [14].

Three caveats follow from the sources:

- **Solve rate does not measure forgotten instructions.** Anthropic's own docs warn that early instructions can be lost in compaction [3]. A 2026 workshop poster reports adherence to early-stated instructions falling from above 80% to 22–32% after compaction on non-coding benchmarks [21]. This report relies on that poster's abstract only, and no study measuring this in coding agents was found.
- **Cache effects cut the savings.** Manus calls KV-cache hit rate the most important production metric and keeps context append-only for that reason [16]. Any rewrite of history, whether compaction or clearing, forfeits cached tokens [5][7].
- **Most numbers are self-reported.** Anthropic's, Cursor's, OpenHands' and Factory's figures come from their own tests [8][12][14][20]. No independent comparison of the commercial agents' compaction quality was found, and Anthropic publishes neither Claude Code's summarisation prompt nor a measured loss rate.

Anthropic's own emphasis has also shifted. Its 2025 posts stress context rot [1], while current Claude Code docs say running out of context is rare on 1M-token models and give cost as a main reason to keep context small [4][22].

## Sources

[1] Effective context engineering for AI agents (Anthropic Engineering, 2025). https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents
[2] Explore the context window (Claude Code docs). https://code.claude.com/docs/en/context-window
[3] How Claude Code works (Claude Code docs). https://code.claude.com/docs/en/how-claude-code-works
[4] Model configuration (Claude Code docs). https://code.claude.com/docs/en/model-config
[5] Manage costs effectively (Claude Code docs). https://code.claude.com/docs/en/costs
[6] How Claude remembers your project (Claude Code docs). https://code.claude.com/docs/en/memory
[7] Context editing (Claude API docs). https://platform.claude.com/docs/en/build-with-claude/context-editing
[8] Managing context on the Claude Developer Platform (Anthropic, 2025). https://claude.com/blog/context-management
[9] Effective harnesses for long-running agents (Anthropic Engineering, 2025). https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents
[10] Introducing advanced tool use on the Claude Developer Platform (Anthropic Engineering, 2025). https://www.anthropic.com/engineering/advanced-tool-use
[11] Unrolling the Codex agent loop (OpenAI, 2026). https://openai.com/index/unrolling-the-codex-agent-loop/
[12] Dynamic context discovery (Cursor blog, 2026). https://cursor.com/blog/dynamic-context-discovery
[13] Gemini CLI configuration reference (google-gemini/gemini-cli). https://github.com/google-gemini/gemini-cli/blob/main/docs/reference/configuration.md
[14] OpenHands Context Condensensation for More Efficient AI Agents (OpenHands blog, 2025). https://openhands.dev/blog/openhands-context-condensensation-for-more-efficient-ai-agents
[15] Handoff (No More Compaction) (Amp, 2025). https://ampcode.com/news/handoff
[16] Context Engineering for AI Agents: Lessons from Building Manus (Manus blog, 2025). https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus
[17] The Complexity Trap: Simple Observation Masking Is as Efficient as LLM Summarization for Agent Context Management (Lindenbauer et al., JetBrains Research, 2025). https://arxiv.org/abs/2508.21433
[18] Context Rot: How Increasing Input Tokens Impacts LLM Performance (Chroma, 2025). https://www.trychroma.com/research/context-rot
[19] SWE-agent: Agent-Computer Interfaces Enable Automated Software Engineering (Yang et al., 2024). https://arxiv.org/html/2405.15793
[20] Evaluating Context Compression for AI Agents (Factory Research, 2025). https://factory.com/news/evaluating-compression
[21] What Compression Preserves: Instruction Survival in Long-Horizon LLM Agents (Kirste and Kropiunig, NeurIPS 2026 workshop poster). https://neurips.cc/virtual/2026/176245
[22] Best practices for Claude Code (Claude Code docs). https://code.claude.com/docs/en/best-practices
[23] Context windows (Claude API docs). https://platform.claude.com/docs/en/build-with-claude/context-windows
