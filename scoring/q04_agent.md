Coding agents such as **Claude Code**, **Aider**, and **SWE-agent** prevent context window exhaustion and mitigate "context rot" through a multi-tiered architecture: **dynamic token budgeting and conversational compaction**, **subagent context isolation**, **tool output windowing and observation pruning**, **external scratchpad offloading**, and **prompt-cache-aligned prefix ordering** [1][6][9][12][13].

---

### 1. Conversational Compaction and Summarization

When a development session accumulates thousands of tokens across iterative edits, terminal outputs, and chat turns, agents employ automated or manual compaction to compress historical context without losing task continuity [1][6].

#### Claude Code Compaction
* **Auto-Compaction & Triggers:** Claude Code operates within context limits (including models with extended context windows up to 1M tokens), but automatically triggers compaction at configurable token boundaries (such as 200k or 400k tokens, or via environment variables like `CLAUDE_CODE_AUTO_COMPACT_WINDOW` and `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE`, or the `/autocompact` command) [1][3].
* **Compaction Requests:** Compaction makes a separate API call passing the current system prompt, tool definitions, full history, and summarization instructions [9]. The resulting gist replaces prior history in the main prompt, while dropping path-scoped rules and nested repository instructions until re-read [3][9]. 
* **Manual & Platform Compaction:** Users can invoke `/compact` with optional custom instructions, or roll back turns using `/rewind` [1]. Anthropic's Claude Platform also provides server-side compaction (under beta header `compact-2026-09-04`), which can run in the background, swapping in a server-generated summary block placed first in the `messages` array while keeping recent turns word-for-word, alongside rule-based "context editing" that drops raw tool outputs or thinking blocks without summarizing them [2].

#### Aider’s Dual-Buffer Summarization
* **Dual-Buffer Chat History:** Aider partitions history into `done_messages` (completed user and assistant exchanges) and `cur_messages` (the active turn) [7]. Only `done_messages` are eligible for summarization; once a turn finishes, `cur_messages` are merged into `done_messages` [7].
* **Token Budget & Recursive Split-Point:** Aider caps chat history by default to `min(max_input_tokens / 16, 8192)` tokens (with a minimum floor of 1024 tokens) [6][7]. When `done_messages` exceed this threshold, the `ChatSummary` class splits messages into `head` (older) and `tail` (recent) chunks [6][7]. A secondary or "weak" model summarizes the `head` [6][7]. If `summary + tail` still breaches the budget, the compaction recurses up to depth 3; if messages are 4 or fewer or recursion exceeds 3, all messages are compressed into a single summary block [7].
* **Asynchronous Background Execution:** To avoid blocking the terminal UI, Aider runs this summarization in a separate background worker thread (`summarize_worker`), injecting the compacted summary at the start of the next turn assembly [6][7].

---

### 2. Context Isolation via Subagents and Progressive Disclosure

Rather than executing every exploration, code search, and file read in the primary context window, coding agents isolate heavy intermediate operations:

* **Subagent Context Isolation:** Claude Code employs a specialized `Agent` tool (and commands with `context: fork`) to spawn isolated subagents [1][5][9]. The subagent executes tool calls, navigates directory structures, and inspects files inside its own independent context window [1][4][5]. Once finished, the subagent returns only a high-level summary or final answer to the parent agent, discarding all intermediate file reads, searches, and bash outputs from the parent's context history [1][4][5].
* **Progressive Tool & Skill Disclosure:** Instead of loading full tool definitions and custom skills into the context upfront, Claude Code uses progressive disclosure: it loads brief descriptions (~200 tokens) initially, pulling the complete schema into the context only when that tool or skill is invoked [4][5].

---

### 3. Tool Output Truncation, Viewports, and Pruning

Unchecked command-line output, directory scans, and full-file dumps quickly saturate token budgets. Coding agents implement strict input/output bounds:

* **Interactive File Viewports:** Rather than dumping whole files into context using commands like `cat`, SWE-agent's Agent-Computer Interface (ACI) enforces a maximum 100-line viewport via its interactive file viewer [11][12]. The agent inspects code using line navigation commands (`scroll_up`, `scroll_down`, `goto`), and the environment reports line numbers alongside counts of omitted lines above and below the viewport [12].
* **Search Result Suppression:** In SWE-agent, search commands (`find_file`, `search_file`, `search_dir`) cap results at 50 matches [12]. If a query exceeds 50 matches, output is suppressed entirely, and the agent is instructed to write a more specific query rather than flooding the context [12].
* **Observation Collapsing:** SWE-agent collapses tool observations older than the last 5 turns into a single line [12]. This retains the chain of actions and decisions in the prompt while shedding obsolete command outputs and intermediate file views [12].
* **Error Message Pruning:** When an agent issues malformed commands and requires multiple correction retries, SWE-agent strips all intermediate error turns once a successful execution is achieved, retaining only the initial error to document the fix [12].
* **Structural Codebase Compression (AST Stubs):** Aider builds an Abstract Syntax Tree (AST) outline of the repository using Tree-sitter (RepoMap), dynamically sized by a token budget (defaulting to 1024 tokens) [6][7][8]. Files can be added as structural outlines (`/read-stubs`) instead of complete files [6].

---

### 4. External Memory and Persistent Scratchpads

To allow state to survive compaction, `/clear` events, and session resets, agents offload information to the local filesystem:

* **Two-Tier File Memory in Claude Code:**
  1. `CLAUDE.md` (or repository `AGENTS.md`): Human-authored, read-only project architecture, workflow guidelines, and build instructions loaded into context at session start [5][13].
  2. `MEMORY.md`: An agent-maintained scratchpad where Claude Code records user preferences, patterns, and feedback across sessions [13][14].
* **Strict Memory Ingestion Caps:** To prevent external memory files from bloating the prompt, Claude Code limits auto-memory ingestion to the first 200 lines or 25 KB of `MEMORY.md` during session initialization; any content beyond that threshold is truncated and accompanied by a warning [5][13][14].
* **Offloaded Topic Files:** Claude Code can organize notes by writing to separate topic files stored in `~/.claude/projects/<project>/memory/` and keeping one-line reference links inside `MEMORY.md` [14]. Detailed topic notes remain on disk and out of the active prompt until the agent explicitly chooses to read them [14].
* **Session State Serializing:** Claude Code saves raw session transcripts as plaintext JSONL files in `~/.claude/projects/`, enabling users to `/rewind`, resume, or branch past interactions without keeping them loaded continuously [5].

---

### 5. Architectural Alignment with Prompt Caching

Because modern LLM inference relies heavily on prompt caching to reduce cost and latency, context management techniques must avoid invalidating the static prefix of the prompt [9].

#### Layered Context Prefix Ordering
Claude Code assembles the prompt payload into three strict layers [9]:
1. **System Prompt Layer:** Core instructions and tool definitions (static across turns).
2. **Project Context Layer:** `CLAUDE.md`, auto-memory (`MEMORY.md`), and unscoped project rules (reloaded on `/clear`, `/compact`, or initial startup).
3. **Conversation Layer:** User turns, assistant outputs, and tool results (appended turn-by-turn).

Aider similarly constructs its prompt payload in a strict, cache-friendly sequence:
`system + examples + readonly_files + repo + done + chat_files + cur + reminder` [7].

#### Cache Trade-offs: Compaction vs. Rewinding
* **Compaction Cache Penalty:** Because compaction synthesizes an entirely new summary message and replaces historical turns, it alters the message prefix in the conversation layer [9]. This invalidates the cached conversation prefix for subsequent calls until a new cache baseline is established [9].
* **Rewind Cache Preservation:** Using `/rewind` rolls back the conversation to a previously seen state [9]. Because the prefix up to that point is already cached, rewinding does not incur the cache-rebuilding latency or token reprocessing cost seen with newly generated summaries [9].
* **Batch Media Pruning:** When requests exceed image or PDF token and file-count thresholds, Claude Code purges old media attachments in batches rather than removing them one by one, reducing the frequency of cache invalidations caused by mutating earlier conversational turns [9].

---

### Summary Comparison of History and Context Management

| Technique | Claude Code | Aider | SWE-agent |
| :--- | :--- | :--- | :--- |
| **History Compression** | Auto-compaction at threshold; manual `/compact` and `/rewind`; server-side compaction block [1][2][3][9] | `ChatSummary` recursive LLM summarization of `done_messages` [6][7] | Observation collapsing (turns $>5$ collapsed to a single line) [12] |
| **Execution Model** | Compaction request via separate API call; subagent context forks [5][9] | Non-blocking async background thread (`summarize_worker`) [7] | Synchronous turn-by-turn environment filter [12] |
| **Tool & Output Bounds** | Progressive tool disclosure (~200 tokens); subagent isolation [4][5] | AST RepoMap dynamic budget (default 1024 tokens); `/read-stubs` [6][7][8] | Interactive 100-line viewport; search capped at 50 results; error trail pruning [12] |
| **External Memory** | `CLAUDE.md` + `MEMORY.md` (capped at 200 lines / 25 KB) + linked topic files [5][13][14] | Read-only file list; `/clear` and `/drop` commands [6][7][8] | Problem statement and issue tracker input in scratchpad environment [11][12] |
| **Prompt Cache Strategy** | 3-layer prefix (System $\to$ Project $\to$ History); batch media pruning [9] | Ordered assembly (`system` $\to$ `readonly` $\to$ `repo` $\to$ `history`) [7] | N/A (single task episode execution focus) [12] |

## Sources

[1] Using Claude Code: session management and 1M context | Claude by Anthropic. https://claude.com/resources/articles/using-claude-code-session-management-and-1m-context

[2] Compaction overview - Claude Platform Docs. https://platform.claude.com/docs/en/build-with-claude/compaction

[3] Tune auto-compaction | Claude Code Guide. https://bogdanmatasaru.github.io/claude-code-guide/guides/auto-compact

[4] Claude Code Context Window: What Fills It and How to Free Space. https://www.damiangalarza.com/posts/2025-12-08-understanding-claude-code-context-window/

[5] How Claude Code works - Claude Code Docs. https://code.claude.com/docs/en/how-claude-code-works

[6] Context Management and Token Budgets | dwash96/aider-ce | DeepWiki. https://deepwiki.com/dwash96/aider-ce/4.3-context-management-and-token-budgets

[7] Context Management — Aider - AI Engineering Book from SovIAR. https://soviar-systems.github.io/ai_engineering_handbook/aider/

[8] How to Manage the Aider Context Window and Token Budgets | Fastio. https://fast.io/resources/aider-context-window/

[9] How Claude Code uses prompt caching - Claude Code Docs. https://code.claude.com/docs/en/prompt-caching

[11] Agent tools - SWE-agent documentation. https://swe-agent.com/latest/background/aci/

[12] SWE-agent: Agent-Computer Interfaces Enable Automated Software Engineering. https://arxiv.org/html/2405.15793

[13] How Claude remembers your project - Claude Code Docs. https://code.claude.com/docs/en/memory

[14] Claude MEMORY.md: What It Is, Where It Lives, Limits. https://clockedcode.com/blog/claude-memory-md-explained