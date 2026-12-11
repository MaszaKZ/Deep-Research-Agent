Since its introduction in late 2024, the Model Context Protocol (MCP) has evolved from an Anthropic-maintained, stateful, session-based protocol into a vendor-neutral, stateless standard governed by the Linux Foundation's Agentic AI Foundation (AAIF) [4][5][6]. Technically, the protocol has transitioned from stateful JSON-RPC connections over stdio and HTTP Server-Sent Events (SSE) to a stateless core operating over Streamable HTTP and stdio, replacing bidirectional callbacks with Multi Round-Trip Requests (MRTR), introducing OAuth Resource Server security standards, and adding extensions for tasks and interactive user interface applications (MCP Apps) [2][3][8][9].

Today, MCP is natively supported across the industry's major commercial AI products, foundation model ecosystems, and developer environments, including **Anthropic Claude**, **OpenAI ChatGPT and Codex**, **Microsoft Copilot and Visual Studio Code**, **Google Gemini** (including the Gemini Enterprise Agent Platform and Gemini Notebook API), and developer platforms such as **Cursor**, **Zed**, and **Replit** [4][5][6][8][10][11].

---

### Technical Evolution: From Stateful Handshakes to a Stateless Standard

#### Baseline Launch (November 2024)
Anthropic released the Model Context Protocol on November 25, 2024, as an open standard to solve the $M \times N$ integration problem between AI models and external data sources or tools [4][5]. The initial specification provided:
* **Architecture:** A client-host-server topology built on JSON-RPC 2.0 [4].
* **Core Primitives:** Three foundational capabilities—**Tools** (executable functions), **Resources** (file-like data attachments and context), and **Prompts** (pre-templated interaction patterns) [4].
* **Transports:** Local process communication via standard input/output (`stdio`) and remote communication over HTTP with Server-Sent Events (`HTTP+SSE`) [4].
* **Connection Lifecycle:** A stateful connection requiring a bidirectional `initialize` and `notifications/initialized` handshake and persistent protocol sessions [2][4].

#### Intermediate Revisions (Specification 2025-06-18)
The mid-2025 specification introduced stricter enterprise and security controls [3]:
* **OAuth Resource Server Model:** MCP servers were formally classified as OAuth 2.0 Resource Servers with protected resource metadata and mandatory support for Resource Indicators (RFC 8707) [3].
* **Removal of Batching:** JSON-RPC batching was eliminated to streamline transport processing and security boundary enforcement [3].
* **Structured Output:** Added support for schema-enforced, structured tool return values [3].

#### Modern Specification (Specification 2026-07-28)
The `2026-07-28` specification overhaul refactored the protocol architecture to accommodate scalable, remote, and distributed agent workloads [2][7]:
* **Stateless Protocol Core:** The protocol-level session (`Mcp-Session-Id`) and the `initialize`/`notifications/initialized` handshake were removed [2][11]. Every individual request is self-describing, carrying the protocol version (e.g., `MCP-Protocol-Version: 2026-07-28`) and client capabilities in a `_meta` parameter or in standard HTTP headers (`Mcp-Method`, `Mcp-Name`) to enable edge and proxy routing without parsing request bodies [2][10][11].
* **Streamable HTTP:** HTTP+SSE was formally deprecated in favor of **Streamable HTTP** for remote connections (POST requests using JSON-RPC 2.0 payloads with streaming capabilities) [2][10][11].
* **Multi Round-Trip Requests (MRTR):** Server-initiated backward callbacks into the client (`roots/list`, `sampling/createMessage`, `elicitation/create`) were removed [2]. Servers requiring user intervention, parameter clarification, or confirmation return an `InputRequiredResult` (`resultType: 'input_required'`), allowing clients to prompt users and resubmit with `inputResponses` [2][8][11].
* **State Management via Server Handles:** Cross-call state is preserved without protocol sessions by using server-minted handles passed within tool arguments (SEP-2567, SEP-2575) [2].
* **Discovery and Subscriptions:** Added a mandatory `server/discover` RPC and replaced `resources/subscribe` with `subscriptions/listen` [2].
* **Deprecations and Extensibility:** Roots, Sampling, and Logging were deprecated from the protocol core [2]. Long-running background operations were relocated to the official tasks extension (`io.modelcontextprotocol/tasks`) utilizing polling methods (`tasks/get`, `tasks/update`) [2].
* **MCP Apps (Interactive UI):** Introduced experimental standards for rich, interactive user interfaces [8][9]. Servers deliver UI resources using MIME type `text/html;profile=mcp-app` referenced by `_meta.ui.resourceUri`, which hosts render in sandboxed, cross-origin iframes governed by Content Security Policy directives (`_meta.ui.csp`) [9].

---

### Governance, Certification, and Standardization

Between late 2025 and 2026, the governance of MCP transitioned from single-vendor stewardship to an open-source consortium:
* **Agentic AI Foundation (AAIF):** On December 9, 2025, the Linux Foundation launched the AAIF as a vendor-neutral body to govern the open-source agentic stack [6]. Anthropic donated MCP to the AAIF as an inaugural project alongside Block's agent framework **goose** and OpenAI's **AGENTS.md** specification [5][6]. The foundation received backing from AWS, Google, Microsoft, Cloudflare, and Bloomberg [5][6].
* **Ecosystem Milestones:** By late 2025, over 10,000 public MCP servers were operational across enterprise and developer workflows [6]. In 2026, Tier 1 SDKs in TypeScript and Python surpassed 1 billion total downloads [7].
* **Industry Certification:** On September 14, 2026, the AAIF released the **Model Context Protocol Associate (MCPA)** certification to validate professional competencies under specification `2026-07-28` across five domains: MCP Fundamentals (16%), Architecture & Components (14%), Interactions & Execution (26%), Security & Governance (24%), and Use Cases & Ecosystem (20%) [7].

---

### Major AI Products Supporting MCP

MCP adoption extends across commercial AI assistants, frontier model APIs, IDEs, and cloud developer platforms [4][5][6][8][10][11]:

#### 1. Anthropic Claude
Anthropic provides first-party MCP client support across **Claude Desktop**, **Claude Enterprise**, and **Claude Code** (e.g., executing commands such as `claude mcp add` to attach Streamable HTTP or stdio servers) and maintains over 75 pre-built connectors [4][5][10]. Claude applications can consume remote MCP servers, including those running on Google Cloud and developer hosts [10][11].

#### 2. OpenAI (ChatGPT & Codex)
OpenAI natively adopted MCP within **ChatGPT** and **OpenAI Codex**, including integrations in ChatGPT Deep Research, custom connectors, and its developer Apps SDK [5][6][7]. Between January and August 2026, user-initiated MCP tool calls within ChatGPT expanded by 98 times [7]. ChatGPT connects to remote MCP servers supporting the standard stateless Streamable HTTP specification [11].

#### 3. Microsoft Copilot & Visual Studio Code
* **VS Code:** Features deep client integration through the Copilot harness [8]. Developers can configure MCP servers locally via `stdio` (command-line invocations like `npx` or `pip`) or remotely via Streamable HTTP/SSE endpoints [8]. Configurations can be scoped to individual workspaces via `.mcp.json` or globally across Copilot instances on a machine [8]. VS Code also includes a Customization Marketplace with `@type:mcp` discovery and supports interactive MCP Apps [8]. (The legacy "Local harness" configuration is deprecated and scheduled for removal in February 2027) [8].
* **Microsoft Copilot Studio:** Enables enterprise agents to connect to custom MCP servers and supports **MCP Apps** within preview chat [8][9]. MCP Apps render interactive UI components (such as status dashboards or interactive forms) directly inside sandboxed iframes using the `ui/*` protocol suite [9].

#### 4. Google Gemini Ecosystem
* **Gemini Enterprise Agent Platform:** Hosts remote MCP servers allowing external AI assistants (including Claude and ChatGPT) to manage Agent Platform resources using specification `2026-07-28` over Streamable HTTP [11]. The implementation uses stateless header routing, including custom properties mirrored via `x-mcp-header` schemas [11].
* **Gemini Notebook API:** Exposes a public preview remote MCP server endpoint (`https://notebook.googleapis.com/mcp`) supporting standard notebook tools (such as `create_notebook`, `upload_source`, and `list_sources`) for tools like Cursor and Claude Code [10].
* **Gemini CLI:** Connects directly to local and cloud-based MCP servers to discover and invoke tools [6].

#### 5. Developer Tools, IDEs, and Agentic Frameworks
* **Cursor & Zed:** Native IDE support for MCP configurations via `.cursor/mcp.json` and stdio/remote server connections [5][10].
* **Cloud & Runtime Providers:** AWS, Google Cloud, Azure, and Cloudflare offer remote MCP server hosting and deployment primitives [5][6][11].
* **Agent Frameworks:** Block’s open-source **goose** framework is architected around MCP as its native tool integration layer [6].
* **Production Services:** Third-party services such as Resend report processing over 1 million production MCP calls monthly [7].

---

### Product Support and Implementation Summary

| Product / Platform | Primary Role | Supported Transports | Key MCP Capabilities & Extensions |
| :--- | :--- | :--- | :--- |
| **Anthropic Claude** (Desktop, Enterprise, Claude Code) | Host / Client | `stdio`, Streamable HTTP, HTTP+SSE [4][10] | 75+ pre-built connectors; CLI-based remote server addition (`claude mcp add`) [4][5][10] |
| **OpenAI ChatGPT / Codex** | Host / Client | Streamable HTTP [7][11] | Deep Research connectors, Apps SDK, multi-round tool interactions [5][7][11] |
| **Microsoft Visual Studio Code** | Host / Client | `stdio`, Remote HTTP / SSE [8] | Workspace `.mcp.json`, Copilot harness, marketplace discovery (`@type:mcp`), interactive MCP Apps [8] |
| **Microsoft Copilot Studio** | Host / Server Integrator | Remote HTTP / Endpoints [8][9] | Sandboxed iframe rendering for MCP Apps (`text/html;profile=mcp-app`), CSP controls, `ui/*` lifecycle [9] |
| **Google Gemini** (Enterprise Agent Platform & Notebook API) | Server / Host | Streamable HTTP [10][11] | Specification `2026-07-28` stateless header routing (`x-mcp-header`, `MCP-Protocol-Version`), notebook tooling [10][11] |
| **Cursor** | Host / Client | `stdio`, Streamable HTTP [5][10] | Project and user-level server configuration via `.cursor/mcp.json` [10] |
| **Block goose** | Agent Framework / Host | `stdio`, Remote endpoints [6] | Native agent engine standardizing all tool execution around MCP [6] |

## Sources

[2] Key Changes - Model Context Protocol. https://modelcontextprotocol.io/specification/2026-07-28/changelog

[3] Key Changes - Model Context Protocol. https://modelcontextprotocol.io/specification/2025-06-18/changelog

[4] Introducing the Model Context Protocol \ Anthropic. https://www.anthropic.com/news/model-context-protocol

[5] Donating MCP to the Agentic AI Foundation \ Anthropic. https://www.anthropic.com/news/donating-the-model-context-protocol-and-establishing-of-the-agentic-ai-foundation

[6] Linux Foundation Announces the Formation of the Agentic AI Foundation (AAIF), Anchored by New Project Contributions Including Model Context Protocol (MCP), goose and AGENTS.md. https://www.linuxfoundation.org/press/linux-foundation-announces-the-formation-of-the-agentic-ai-foundation

[7] Agentic AI Foundation Launches MCPA Certification to Validate MCP Expertise. https://www.linuxfoundation.org/press/agentic-ai-foundation-launches-mcpa-certification-to-validate-mcp-expertise

[8] Add and use MCP servers in VS Code. https://code.visualstudio.com/docs/agent-customization/mcp-servers

[9] Use MCP apps in Copilot Studio (Microsoft Copilot) - Microsoft Copilot Studio | Microsoft Learn. https://learn.microsoft.com/en-us/microsoft-copilot-studio/agents-experience/mcp-apps

[10] Model Context Protocol (MCP)  |  Gemini Notebook API  |  Google for Developers. https://developers.google.com/notebook/docs/mcp

[11] Use the Gemini platform remote MCP server  |  Google Cloud Documentation. https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/use-agent-platform-mcp