Coding agents keep long interactive sessions within model context windows by using a multi-layered combination of **session compaction (summarization)**, **sub-agent context isolation**, **observation masking and pruning**, and **codebase structural mapping** [1][3][4][5][7]. In tools like Claude Code, these techniques are strictly engineered around **prompt caching**, ensuring that compressing or offloading context does not invalidate the reusable prefix cache or cause performance degradation from "context rot" [2][3].

---

### Context Window Bottlenecks and "Context Rot"

In interactive agentic software engineering, conversational text represents only a minor fraction of the context window. Studies of agent trajectories show that tool outputs and environment observations (such as compiler errors, test logs, search hits, and raw file dumps) account for approximately 84% of the tokens consumed per turn [9]. 

Even when modern frontier models provide context windows of up to 1 million tokens (such as Claude Sonnet, Haiku 5.5, and Opus 4.6), letting history accumulate unchecked triggers **"context rot"** [1][2]. As token counts grow, the model's attention spreads across extensive irrelevant content, degrading reasoning capabilities, dropping subtle task constraints, and leading to higher latency and costs [2][8]. Furthermore, coding agents operate under API-level prompt caching constraints, where arbitrarily modifying or truncating the middle of a session breaks the cache prefix, forcing costly reprocessing at uncached rates [3][11].

---

### Claude Code’s Context Management Strategies

Claude Code uses specialized strategies designed to maximize context efficiency while maintaining high prompt cache hit rates [1][3].

#### 1. Session Compaction and Cache-Safe Forking
When a session approaches the context window limit (or an auto-compact threshold), Claude Code triggers **compaction**—either automatically or via the `/compact` command—replacing conversation history with a lossy summary [1][2]. 
* **The Compaction Buffer:** Claude Code reserves a dedicated token buffer in the context window to ensure adequate room remains for both the compaction instruction and the generated summary before hitting the window's ceiling [3].
* **Cache-Safe Forking:** Under standard summarization workflows, making an isolated summarization API call with a modified system prompt or stripped tool schemas invalidates the prompt cache, requiring the entire session history to be read and billed at full uncached rates [3]. Claude Code avoids this by "forking" the conversation: it preserves the exact system prompt, tool definitions, and message history prefix, appending the compaction request as a final user turn. This achieves a 100% cache hit on the session history during the summarization call [3].
* **Steered and Scoped Compaction:** Users can direct compaction through instructions (e.g., `/compact focus on the auth bug fix`) or selectively prune using `/rewind` with "Summarize from here" or "Summarize up to here" [1][2].

#### 2. What Survives Compaction
Rather than storing every detail in model memory, Claude Code differentiates between ephemeral conversational turns and project state [1]. After compaction, the agent discards message history, past tool outputs, and nested path-scoped rules, but deterministically restores state from disk [1]:
* **Reloaded from Disk:** System prompt, output style, project-root `CLAUDE.md`, persistent memory (`MEMORY.md`), active plan mode plans, and fresh repository `git status` [1].
* **File Retention:** Retains up to five of the most recently modified files (either their full text or file paths to reload on demand) [1].
* **Skills and Hooks:** Invoked skill bodies are restored up to total and per-skill token caps (truncated oldest first), and `SessionStart` hooks matching the compact source execute to inject new context [1]. Path-scoped configurations reload on demand when their trigger files are accessed [1].

#### 3. Sub-Agent Delegation
To protect the main session from verbose tool responses, Claude Code delegates tasks to sub-agents (e.g., Explore agents running on lighter models like Haiku) [1][2][3]. The sub-agent executes in its own isolated context window, absorbing file reads, grep queries, and directory crawls [1][2]. Once finished, it returns only a concise synthesized summary and a small metadata trailer to the parent session, completely shielding the main context from token-heavy raw tool outputs [1][2].

#### 4. Deferred Tool Loading and In-Message State Reminders
* **Deferred Tools:** Declaring dozens of Model Context Protocol (MCP) tool schemas inflates the prompt, but adding or removing tools mid-session breaks the prompt cache prefix [3]. Claude Code instead passes lightweight stubs flagged with `defer_loading: true`, keeping the prompt prefix constant and allowing the model to load full schemas on demand via a tool-search mechanism [3].
* **System Reminders:** Instead of mutating the system prompt to reflect environment updates (e.g., file changes, system time), Claude Code appends these updates inside trailing `<system-reminder>` tags within user messages or tool results, preserving upstream cache integrity [3].

---

### In-Context History Compression and Pruning Across Agents

Other coding agents use algorithmic in-context compression, dividing message streams into distinct active buffers, rolling windows, or masked observations [4][7][10].

#### Dual-Buffer Streaming (Aider)
Aider manages session tokens through a dual-buffer architecture in its `Coder` engine [4]:
* `cur_messages`: Stores the active, in-progress turn (the current user prompt and model generation) in raw form [4].
* `done_messages`: Contains completed conversational turns [4].
* **Async Background Summarization:** Aider calculates a compaction limit:
  $$\text{max\_chat\_history\_tokens} = \min\left(\frac{\text{max\_input\_tokens}}{16}, 8192\right)$$
  with a floor of 1,024 tokens [4][6]. When `done_messages` exceeds this limit, Aider splits the history into an older `head` and a recent `tail` [4]. The `head` is asynchronously summarized in a non-blocking background thread using a cheaper model, prefixed with `"I spoke to you previously about a number of things..."` and merged back on the subsequent turn [4][6].
* **Cache Warmth Keep-Alive:** To avoid losing prompt cache state due to vendor TTL expirations (typically 5 minutes), Aider runs a background daemon thread that fires a 1-token dummy request every 4 minutes and 55 seconds [6].

#### Condenser Architecture (OpenHands)
OpenHands employs a modular **Condenser** system (such as `RollingCondenser` and `LLMSummarizingCondenser`) [7][8]:
* **Rolling Summarization:** When the total event count exceeds a threshold `max_size` (default: 120 events), the condenser preserves the first `keep_first` events (default: 4, capturing initial goals and system setups) and a recent tail of active steps [7][8].
* **Condensation Events:** The middle events are passed to a dedicated, lower-cost LLM that synthesizes them into an event summary [7]. The view is then compacted to `max_size // 2` (default: 60 events), replacing the raw event objects with a single `Condensation` event containing the summary and a list of `forgotten_event_ids` [7].

#### Observation Masking vs. Full LLM Summarization
Rather than generating LLM summaries of conversational history, several agents use **observation masking** (or server-side context editing) [9][10][11]:
* **Mechanism:** The agent preserves its own reasoning and tool-call invocation metadata, but replaces older tool output payloads (stdout, stderr, large file text) with small placeholders (e.g., `[details omitted]`) [9][10].
* **Performance:** On benchmarks such as SWE-bench Verified, rolling observation masking (e.g., keeping only the last 10 observation outputs intact) cut execution costs by over 50% without degrading task completion [9][10]. In contrast, LLM summarization often backfires: it can smooth over explicit error codes or stop signals, causing models to spin in loops and take 13% to 15% more turns to resolve tasks [10].

---

### History Offloading and Structural Codebase Compression

Beyond conversational history, agents offload session knowledge and codebase representations to persistent disk storage or compact graph structures [1][5][9].

#### Repository Maps via AST Parsing and PageRank (Aider)
To prevent agents from dumping dozens of full source files into context to understand project structure, Aider builds a **Repository Map** [5][6]:
1. **Tag Extraction:** Uses `tree-sitter` to parse AST definitions (classes, functions, types) and references across the codebase, caching results by file modification time [6].
2. **Directed Graph Modeling:** Constructs a dependency graph where files are nodes and references are directed edges pointing to defining files [6]. Edge weights are adjusted based on heuristic relevance: identifiers matching user prompts get a $10\times$ multiplier, camelCase/snake_case terms ($\ge 8$ chars) receive a $10\times$ multiplier, edges originating from files currently loaded in chat receive a $50\times$ multiplier, while private identifiers (starting with `_`) receive a $0.1\times$ weight [6].
3. **Personalized PageRank (PPR):** Runs PPR seeded by the active chat files to surface the most structurally critical declarations [6].
4. **Token Fitting:** Uses binary search to fit the resulting signature map into a strict token budget (an eighth of the context window, clamped between 1,024 and 4,096 tokens) [5][6].

#### Persistent Scratchpads and External Pointers
* **File-Based Memory:** Claude Code offloads persistent directives, user preferences, and evolving architectural notes into root-level `CLAUDE.md` and `MEMORY.md` files, which are read from disk during context initialization and compaction cycles rather than carried through continuous token memory [1].
* **Just-In-Time Pointer Offloading:** Certain agent scaffolds (such as Manus) write oversized tool outputs directly to disk or object storage, injecting a lightweight ~60-token pointer (containing file path, size, and high-level description) into the conversation context [9]. The model can then inspect specific line ranges or grep for exact terms on demand instead of absorbing 40,000+ token dumps [9].

---

### Architectural Comparison of Context Management Techniques

| Agent / System | Primary History Compression Strategy | Codebase / Tool Output Handling | Sub-Agent & Offloading Mechanisms | Prompt Caching Considerations |
| :--- | :--- | :--- | :--- | :--- |
| **Claude Code** [1][2][3] | Automatic & manual `/compact`; reserves compaction buffer; truncates skills/turns | Tool outputs truncated at 25k tokens; reloads top 5 modified files and git status from disk | Spawns isolated sub-agents (Explore agents on Haiku) returning summaries + metadata trailers | Forks context with identical prefix for compaction (100% cache hit); deferred tool loading; `<system-reminder>` turn injection |
| **Aider** [4][5][6] | Dual-buffer (`done` / `cur`); async background LLM summarization of `head` when $> \text{threshold}$ | Tree-sitter AST extraction + Personalized PageRank Repository Map (1,024–4,096 tokens) | Architect mode hands off task to editor model with empty history and no repo map | Background keep-alive daemon fires 1-token requests every 4m55s to maintain cache warmth |
| **OpenHands** [7][8] | `Condenser` architecture (`RollingCondenser`, `LLMSummarizingCondenser`); cuts view to `max_size // 2` | Filters forgotten events via `View.from_events()`; preserves head (`keep_first`) and recent tail | Supports sub-agents and tool orchestration via SDK event loops | Rolling history condensation without cache prefix preservation can invalidate prompt cache |
| **SWE-Agent / Trae / Research Scaffolds** [9][10][11] | Observation masking (rolling window of ~10 recent outputs; older stdout/stderr replaced with placeholders) | File dumps and tool results offloaded to disk with ~60-token pointers; server-side context editing | External execution environments and recoverable archives | Batch clearing (e.g., `clear_at_least`) preferred; pruning older turns mid-trajectory invalidates prefix caches |

---

### Trade-offs and Failure Modes

Context compression involves several operational trade-offs and failure modes [2][10][11]:

1. **The Prompt Caching Economic Penalty:** Naively truncating or deleting past dialogue turns from the middle of a session breaks the cache prefix [3][11]. Empirical studies show that under caching-aware API pricing models, uncompressed sessions are often cheaper than aggressive trajectory pruning, because uncached re-reading of shortened histories incurs higher token costs than reading longer, fully cached prefixes [11].
2. **Re-Fetching Loops:** When tool outputs are pruned or deleted prematurely, agents frequently lose track of prior findings [11]. Evaluations show that deleting tool outputs increases command re-fetch rates up to $7.5\times$ with delayed deletion and up to $10.6\times$ with immediate deletion, as models repeatedly run the same bash commands or file inspections to recover missing details [11].
3. **Trajectory Elongation from Summarization:** LLM-generated summaries often blur nuanced technical signals, compiler exit codes, or stop indicators [10]. As a consequence, models frequently take 13% to 15% more steps to finish tasks compared to observation masking [10].
4. **"Bad Compacts" Under Context Rot:** Because auto-compaction occurs when the context window is near full capacity, the LLM is forced to summarize history at its point of highest attention degradation [2]. If the model fails to anticipate upcoming needs, it may omit crucial details (such as unresolved compiler warnings or subtle dependency constraints), permanently stranding future turns [2].

## Sources

[1] Explore the context window - Claude Code Docs. https://code.claude.com/docs/en/context-window

[2] Using Claude Code: session management and 1M context | Claude by Anthropic. https://claude.com/blog/using-claude-code-session-management-and-1m-context

[3] Lessons from building Claude Code: Prompt caching is everything / claude.dev Blog. https://claude.com/blog/lessons-from-building-claude-code-prompt-caching-is-everything

[4] ai_engineering_handbook/ai_agents/architecture/context_management/aider.md at main · soviar-systems/ai_engineering_handbook · GitHub. https://github.com/soviar-systems/ai_engineering_handbook/blob/main/ai_agents/architecture/context_management/aider.md

[5] Repository map | aider. https://aider.chat/docs/repomap

[6] How Aider works under the hood | Masih Moafi. https://masihmoafi.com/blog/aider-under-the-hood

[7] Condenser - OpenHands Docs. https://docs.openhands.dev/sdk/arch/condenser

[8] Context Condenser - OpenHands Docs. https://docs.openhands.dev/sdk/guides/context-condenser

[9] Keeping tool results from flooding context: truncation, masking, summarisation and just-in-time retrieval — Beyond HI Labs. https://beyondhilabs.com/blog/tool-output-pruning-for-agents/

[10] Cutting Through the Noise: Smarter Context Management for LLM-Powered Agents - The JetBrains Blog. https://blog.jetbrains.com/research/2025/12/efficient-context-management

[11] The Hidden Costs of Forgetting: A Study of Trajectory Deletion in Software Engineering Agents. https://arxiv.org/html/2610.35496v1