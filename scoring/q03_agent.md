The **Model Context Protocol (MCP)**, open-sourced by Anthropic on November 25, 2024, has transitioned from a vendor-led project into an open, multi-stakeholder standard governed by the Linux Foundation's Agentic AI Foundation (AAIF) [1][2]. Architecturally, the protocol evolved from a stateful, bidirectional JSON-RPC model into a stateless, cache-friendly request-response core optimized for distributed web gateways, introducing Multi Round-Trip Requests (MRTR), header-based routing, and a formalized extensions framework while deprecating legacy features like Sampling, Roots, Logging, and the older HTTP+SSE transport [4][5]. 

Today, MCP is supported across all major AI platforms and ecosystems, including **Claude**, **ChatGPT**, **Microsoft Copilot**, **Google Gemini**, **Cursor**, **Devin Desktop** (formerly Windsurf), and **Visual Studio Code with GitHub Copilot**, alongside enterprise cloud infrastructure from **AWS**, **Microsoft Azure**, **Google Cloud**, and **Cloudflare** [2][6][7].

---

### Key Architectural and Specification Changes

Anthropic engineers David Soria Parra and Justin Spahr-Summers initially designed MCP as an open standard to establish two-way connections between AI clients and external data sources or tools [1]. Between late 2024 and 2026, the specification underwent substantial technical revisions:

#### 1. Shift from Stateful Sessions to a Stateless Core
* **Elimination of Protocol Sessions and Handshakes:** In earlier versions, MCP relied on a stateful connection requiring an initial `initialize` and `notifications/initialized` handshake and an `Mcp-Session-Id` header [4][5]. The `2026-07-28` specification eliminated protocol-level sessions and mandatory handshakes [4][5]. Requests now self-describe their protocol version and client capabilities using an embedded `_meta` field, while cross-call state relies on explicit, server-minted handles passed as tool arguments [4][5].
* **Discovery Endpoint:** The protocol added a `server/discover` remote procedure call (RPC) allowing servers to expose supported protocol versions, identity, and capabilities on demand [4][5].
* **Method Removals:** Core housekeeping methods such as `ping`, `logging/setLevel`, SSE stream resumability (`Last-Event-ID`), and `notifications/roots/list_changed` were removed [5].

#### 2. Multi Round-Trip Requests (MRTR)
* Previously, servers initiated out-of-band callbacks to clients using held-open bidirectional streams (such as `sampling/createMessage`, `roots/list`, and `elicitation/create`) [4][5]. 
* The `2026-07-28` specification replaced these server-to-client callbacks with Multi Round-Trip Requests (MRTR) using an `InputRequiredResult` (`resultType: "input_required"`), standardizing all client-server interaction into structured request-response exchanges [4][5].

#### 3. Gateway Routing and Response Caching
* **Header-Based Routing:** For Streamable HTTP deployments, incoming requests must carry explicit `Mcp-Method` and `Mcp-Name` headers to enable HTTP reverse proxies, gateways, and load balancers to route traffic without parsing the JSON-RPC payload [4].
* **Response Caching:** The protocol introduced a `CacheableResult` schema allowing endpoints (`tools/list`, `prompts/list`, `resources/list`, and `resources/read`) to declare cache validity using `ttlMs` and `cacheScope` (`"public"` or `"private"`) [4][5].

#### 4. Notification Subscriptions and Streaming
* Replaced the HTTP GET endpoint and `resources/subscribe`/`unsubscribe` methods with `subscriptions/listen`, a single long-lived POST-response stream [5].

#### 5. Security and Authentication Hardening
* Added mandatory OAuth 2.0 RFC 9207 `iss` (issuer) parameter validation [4].
* Bound client credentials directly to the minting authorization server to prevent reuse across different authorization servers [4].
* Deprecated RFC 7591 OAuth 2.0 Dynamic Client Registration (DCR) in favor of Client ID Metadata Documents (CIMD) [4][5].

#### 6. Formal Extensions and Lifecycle Deprecations
* **Formal Extension Framework:** Features moving beyond basic context passing were formalized into extensions, such as **MCP Apps**, **Enterprise Managed Authorization (EMA)**, and **Tasks** (migrated from experimental core into `io.modelcontextprotocol/tasks`, utilizing polling via `tasks/get` and `tasks/update` rather than blocking results) [4][5].
* **Deprecation Policy:** A formal feature lifecycle policy was enacted requiring a minimum 12-month deprecation period [5]. Under this policy, **Roots**, **Sampling**, **Logging**, and the legacy **HTTP+SSE** transport were formally deprecated in favor of `stdio` for local processes and `Streamable HTTP` for remote network endpoints [4][5][6].

---

### Governance and Ecosystem Growth

* **Agentic AI Foundation (AAIF):** Anthropic donated the Model Context Protocol to the newly established Agentic AI Foundation under the Linux Foundation [2]. The AAIF was co-founded by Anthropic, Block, and OpenAI, with backing from Google, Microsoft, AWS, Cloudflare, and Bloomberg [2]. Founding projects alongside MCP include Block's *goose* and OpenAI's *AGENTS.md* [2].
* **SDK Standardization:** The ecosystem developed Tier 1 official SDKs spanning TypeScript, Python, Go, and C#, with a Rust SDK entering beta [4]. Downloads for the Python and TypeScript SDKs exceeded 97 million monthly downloads [2].
* **Public Registry & Server Ecosystem:** A community-driven Registry was launched to discover servers, with the active public MCP server ecosystem expanding past 10,000 servers [2].
* **Cloud API Integration:** The Anthropic API added a beta "MCP connector" that connects Claude directly to remote MCP servers via URL, handling discovery, authentication, tool execution, and error recovery natively without client-side harness code [3].

---

### Major AI Products Supporting MCP

MCP adoption spans general consumer assistants, agentic coding environments, developer IDEs, and enterprise cloud runtimes:

#### General AI Assistants and Chat Platforms
* **Claude (Anthropic):** Supports MCP across Claude Desktop (local `stdio` and remote HTTP), Claude web, and mobile apps, offering access to an official directory of more than 75 MCP connectors and supporting interactive MCP Apps [2][6][7].
* **Claude Code:** Terminal-based agent supporting `stdio`, HTTP, legacy SSE, and WebSockets with OAuth integration [6][7].
* **ChatGPT (OpenAI):** Provides remote MCP support in "Developer Mode" for paid tiers (Plus, Pro, Business, Enterprise, and Education) via streaming HTTP and SSE [2][6][7].
* **OpenAI Codex:** Supports local `stdio` and Streamable HTTP via a shared configuration (`config.toml`) across CLI, IDE extensions, and the ChatGPT desktop application [6].
* **Google Gemini:** Supports MCP through tools like Gemini CLI over `stdio`, SSE, and Streamable HTTP [2][6][7].
* **Microsoft Copilot & Copilot Studio:** Integrates MCP to extend Copilot Studio agents and Microsoft 365 Copilot agents over Streamable HTTP [2][6][7][8].
* **Perplexity:** Supports custom remote MCP connectors on paid tiers [7].

#### Developer Environments and AI IDEs
* **Cursor:** Features native integration for MCP servers across `stdio`, SSE, and Streamable HTTP using `.cursor/mcp.json` [2][6][7][8].
* **Visual Studio Code (with GitHub Copilot):** Supports `stdio`, Streamable HTTP, and fallback SSE [6][7]. Initially released to all users in July 2025 (v1.102), its configuration transitioned in late 2026 (v1.146) to the Copilot harness using `~/.copilot/mcp-config.json` and `.mcp.json` (deprecating the older `.vscode/mcp.json` format) [7].
* **Devin Desktop (formerly Windsurf):** Supports local `stdio` and remote HTTP configurations with the Devin Local agent [6][7][8].
* **Zed:** Supports context servers via `stdio` and remote URLs configured through `settings.json` [1][6][7][8].
* **Coding Agents & Extensions:** Autonomous tools including **Cline** (and forks Roo Code, Kilo Code), **Continue** (VS Code and JetBrains), **Sourcegraph Cody** (via OpenCTX), **Goose**, **Theia IDE**, and **GitHub Copilot CLI** [6][7][8].

#### Cloud and Enterprise Infrastructure
* **AWS:** Amazon Bedrock AgentCore and AWS infrastructure deployment support [2][4].
* **Cloudflare:** Cloudflare Workers and Cloudflare Agents SDK [2][4].
* **Microsoft Azure & Microsoft Foundry:** Azure cloud hosting and Foundry toolbox unified MCP endpoints [2][4].
* **Google Cloud:** Developer tools and infrastructure support [2][4].
* **Third-Party Integrations:** Production and remote MCP implementations have been deployed by tools such as Asana, Zapier, Supabase, FastMCP, Netlify, and Figma [3][4].

---

### Comparison of MCP Implementation Across Major Products

| AI Product / Platform | Connection Types | Authentication / Setup Methods | Supported MCP Features |
| :--- | :--- | :--- | :--- |
| **Claude Desktop** [1][6][7] | Local `stdio`, Remote HTTP | `claude_desktop_config.json`, `.mcpb` bundles, UI Custom Connectors | Tools, Prompts, Resources, MCP Apps |
| **Claude Web / Mobile** [6] | Remote Streamable HTTP, legacy HTTP+SSE | Cloud-hosted via OAuth, static credentials | Tools, Prompts, Resources, MCP Apps |
| **Claude Code** [6][7][8] | Local `stdio`, Remote HTTP, legacy SSE, WebSocket | CLI login (`claude mcp login`), `.mcp.json`, `~/.claude.json` | Tools, Prompts, Resources, Roots |
| **ChatGPT (Developer Mode)** [6][7] | Remote Streamable HTTP, legacy SSE | OAuth, unauthenticated remote endpoints | Tools, MCP Apps |
| **Cursor** [6][7][8] | Local `stdio`, Remote Streamable HTTP, SSE | `.cursor/mcp.json`, OAuth | Tools, Prompts, Resources, Roots, Elicitation, MCP Apps |
| **VS Code (GitHub Copilot)** [6][7][8] | Local `stdio`, Remote Streamable HTTP, fallback SSE | `~/.copilot/mcp-config.json`, `.mcp.json`, browser OAuth | Tools, Prompts, Resources, Roots, MCP Apps |
| **Devin Desktop** (formerly Windsurf) [6][7][8] | Local `stdio`, Remote HTTP, SSE | Client configuration, OAuth | Tools, Prompts, Resources |
| **Zed** [1][6][7][8] | Local `stdio`, Remote HTTP URLs | `settings.json`, OAuth | Tools, Prompts |
| **Gemini CLI** [6][7] | Local `stdio`, Remote Streamable HTTP, SSE | CLI configuration, OAuth | Tools, Prompts, Resources |

## Sources

[1] Introducing the Model Context Protocol \ Anthropic. https://www.anthropic.com/news/model-context-protocol

[2] Donating MCP to the Agentic AI Foundation \ Anthropic. https://www.anthropic.com/news/donating-the-model-context-protocol-and-establishing-of-the-agentic-ai-foundation

[3] New capabilities for building agents on the Anthropic API | Claude by Anthropic. https://www.anthropic.com/news/agent-capabilities-api

[4] The 2026-07-28 Specification | Model Context Protocol Blog. https://blog.modelcontextprotocol.io/posts/2026-07-28/

[5] Key Changes - Model Context Protocol. https://modelcontextprotocol.io/specification/2026-07-28/changelog

[6] MCP clients list: which apps support MCP, compared. https://fenbs.ai/blog/mcp-clients

[7] Which AI Tools Support MCP in 2026? Full List | ContextBolt. https://contextbolt.com/blog/ai-tools-mcp-support/

[8] docs/clients.mdx at main · modelcontextprotocol/docs · GitHub. https://github.com/modelcontextprotocol/docs/blob/main/clients.mdx