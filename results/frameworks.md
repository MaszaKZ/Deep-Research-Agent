# The same small question in three frameworks, and over MCP

Each example in `examples/frameworks/` was run once on 2026-12-11 with the same question, the
same model (`openai/gpt-6-luna` through OpenRouter) and this project's own search and fetch tools.

Question: what is the Model Context Protocol, who introduced it and when, and what are its three
core server primitives?

| Example | How the agent is put together | Tool calls it made | Time | Answer |
|---|---|---|---|---|
| LangGraph (`langgraph_agent.py`) | `create_react_agent`: a ready-made graph of a model node and a tools node | 3 searches, 3 fetches | 22 s | correct, 3 pages listed |
| CrewAI (`crewai_crew.py`) | two agents described as roles (researcher, writer), two tasks run in order | 3 searches, 3 fetches | 23 s | correct, 3 pages listed |
| OpenAI Agents SDK over MCP (`openai_agents_mcp.py`) | an `Agent` with no tools of its own, connected to `deep_research/mcp_server.py` | 1 search, 2 fetches | 11 s | correct, 2 pages listed |

All three gave Anthropic, November 2024, and prompts, resources and tools. The key's usage figure
moved by about a tenth of a cent across the three runs; it trails the calls, so the per-example
costs the runner printed are not reliable, but each run is a handful of calls on a model priced
at $0.10 per million input tokens.

`examples/frameworks/mcp_check.py` connects to the MCP server as a plain client, lists its three
tools and calls one, with no model involved.

## What the frameworks do that this project's loop does by hand

- The loop itself. `create_react_agent` and `Runner.run` are the `for` loop in
  `deep_research/agent.py`: ask the model, run the tool it calls, append the result, repeat
  until it answers without a tool call or a turn limit is reached.
- Tool declarations. Each takes a Python function with a docstring and type hints and builds the
  schema that `deep_research/tools.py` writes out by hand.
- CrewAI adds a layer above the loop: roles, tasks and the hand-over between them.

## What they do not do, which this project had to build

- Nothing here plans first, keeps notes that survive, compresses old steps, saves pages to
  files, or caps spending. Each example keeps the whole history in the prompt, which is fine
  for six tool calls and would not be for sixty.
- None reports what a run cost.

## Notes on running them

- CrewAI pins older versions of `openai` and `mcp` than the Agents SDK needs, so it has its own
  environment (`.venv-crewai`); the other two share `.venv-frameworks`.
- The installed `mcp` is version 2, where the server class `FastMCP` was renamed `MCPServer`.
  `mcp_server.py` accepts either.
- The Agents SDK uploads a trace of each run to OpenAI unless tracing is turned off, and CrewAI
  sends telemetry unless told not to. Both are off in these examples.
