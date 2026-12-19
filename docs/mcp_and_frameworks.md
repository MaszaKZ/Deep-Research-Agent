# Tools from MCP servers, and the same task in three frameworks

## Tools from MCP servers

`--mcp FILE` gives the agent the tools of other MCP servers beside its own, in either mode. The file has the form other
MCP clients use. The example server searches this project's own results:

```powershell
.venv\Scripts\python -m deep_research ask "What did this project's experiments find about the judge?" --mcp examples/mcp/mcp.json
```

A result is saved as a numbered source, so it can be cited, searched and checked like a web page. A tool that its server
does not mark as read-only needs your approval before it runs. A server does not see this program's API keys: it gets
only the variables its entry names, and `"${NAME}"` there stands for a variable of yours.

Starting a server runs the command in the file, with your account's rights, so name only servers you trust.

## The same task in three frameworks, and MCP

`examples/frameworks/` runs one small question with LangGraph, CrewAI and the OpenAI Agents SDK,
each using this project's own search and fetch, so that only the framework differs. The Agents
SDK example has no tools of its own: it gets them from `deep_research/mcp_server.py`, which
serves `web_search`, `web_fetch` and `find_in_page` over the Model Context Protocol to any MCP
client.

```
python -m venv .venv-frameworks
.venv-frameworks/Scripts/python -m pip install langgraph langchain-openai openai-agents mcp -r requirements.txt
python -m venv .venv-crewai
.venv-crewai/Scripts/python -m pip install crewai -r requirements.txt

.venv-frameworks/Scripts/python examples/frameworks/mcp_check.py     # the MCP server; uses free scraped search
.venv-frameworks/Scripts/python examples/frameworks/run_all.py       # all three, a cent or so
```

What each run did, and what the frameworks do and do not give you compared with the loop
written here by hand, is in `results/frameworks.md`.
