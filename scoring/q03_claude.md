# The Model Context Protocol, November 2024 to December 2026: what changed and who supports it

The Model Context Protocol (MCP) began in November 2024 as an Anthropic project for connecting Claude Desktop to local tools over a stateful JSON-RPC session [1][2]. Two years and four further specification revisions later it is a stateless, HTTP-friendly protocol with OAuth-based authorization, optional extensions such as interactive UIs, and a vendor-neutral home at the Linux Foundation [6][7][13]. Every large AI vendor now ships it in some form: Anthropic, OpenAI, Google, Microsoft and AWS all have MCP clients, and most also host MCP servers for their own services. Support is uneven, though. Cloud-hosted products generally accept only remote servers and often only the tools primitive, while local servers remain the preserve of desktop apps, command-line agents and IDEs.

## How the specification changed

At launch on 25 November 2024 Anthropic published the specification and SDKs, added local-server support to Claude Desktop, and released pre-built servers for systems such as GitHub, Slack and Postgres [1]. The first revision defined hosts, clients and servers exchanging JSON-RPC 2.0 messages over stateful connections. Servers offered resources, prompts and tools; clients offered sampling [2]. It had no authorization framework, which arrived in the next revision [3].

| Revision | Main changes |
|---|---|
| 2024-11-05 | Initial protocol: resources, prompts, tools, sampling; stdio and HTTP+SSE transports [2] |
| 2025-03-26 | OAuth 2.1 authorization framework; Streamable HTTP replaces HTTP+SSE; tool annotations (read-only, destructive); JSON-RPC batching; audio content [3] |
| 2025-06-18 | Batching removed; structured tool output; elicitation (servers ask the user for input); resource links; servers classified as OAuth resource servers, with RFC 8707 resource indicators required of clients; `MCP-Protocol-Version` header [4] |
| 2025-11-25 | Experimental tasks for long-running requests; Client ID Metadata Documents for client registration; URL-mode elicitation; tool calling inside sampling; icons; OpenID Connect discovery [5] |
| 2026-07-28 | Stateless protocol: `initialize` handshake, sessions and `Mcp-Session-Id` removed; `server/discover` added; server-initiated requests replaced by Multi Round-Trip Requests; tasks moved to an extension; SSE resumability removed [6] |

The first three updates were additive, and the first of them made remote, authenticated servers practical [3][4][5]. The July 2026 revision was different in kind. Its authors wrote that "MCP is transforming from a bidirectional stateful protocol into a request/response stateless protocol" and acknowledged a migration cost for developers who relied on session identifiers [7]. Each request now carries its own protocol version and client capabilities, so any server instance behind a load balancer can answer it [6][10].

The same revision began retiring parts of the original design. Roots, sampling, logging and Dynamic Client Registration are deprecated; they keep working and become eligible for removal in the first revision on or after 28 July 2027 [8]. Several features had short lives: JSON-RPC batching lasted one revision, and the experimental tasks API of November 2025 was redesigned eight months later [3][4][6].

New capability increasingly ships outside the core. MCP Apps, which lets a tool return an HTML interface that the host renders in a sandboxed iframe, became the first official extension on 26 January 2026, with Claude, ChatGPT, Goose and VS Code named as hosts [9]. By November 2026, Enterprise-Managed Authorization was a stable extension, with Events and Skills over MCP in beta [10].

The current revision is 2026-07-28. Releases now follow a six-month schedule, and the next is targeted for 30 March 2027 [11].

## Governance, registry and scale

MCP's development process was formalised on 31 July 2025 with Specification Enhancement Proposals and a tiered maintainer structure [12]. On 9 December 2025 Anthropic donated the protocol to the Agentic AI Foundation, a Linux Foundation fund co-founded by Anthropic, Block and OpenAI [13]. AWS, Bloomberg, Cloudflare, Google and Microsoft joined the three as platinum members [14]. Anthropic said the governance model would not change [13], and the current governance page still places final authority with individual lead maintainers and reserves no seats for companies [15].

An official registry of public servers launched in preview in September 2025. Its documentation still labelled it a preview in December 2026, and no general-availability announcement was found [16].

Adoption figures come from the project and its sponsors and carry no stated methodology. In December 2025 Anthropic reported more than 97 million monthly SDK downloads and "more than 10,000 active public MCP servers" [13]; the Linux Foundation described the same figure as "published" servers [14]. In November 2026 the project reported 5 billion cumulative SDK downloads, over 700 million of them in the preceding 30 days [10].

## Security

Researchers documented two kinds of problem in 2025. Invariant Labs described tool poisoning, in which malicious instructions hidden in tool descriptions steer the model [17]. JFrog found CVE-2025-6514 (CVSS 9.6) in the widely used `mcp-remote` proxy, where a malicious server could trigger command execution on the client machine [18].

The protocol's response has centred on authorization: resource indicators in June 2025, a security best-practices document covering confused-deputy and token-passthrough attacks, and issuer validation in July 2026 [4][6][19]. The project states plainly that tool annotations are untrusted hints and cannot prevent prompt injection [20], and the original specification already noted that MCP cannot enforce its security principles at the protocol level [2].

## Which major products support MCP

| Vendor | Product | Support as of December 2026 | Limits |
|---|---|---|---|
| Anthropic | Claude apps (web, desktop, mobile) | Local servers in Claude Desktop since launch [1]; remote custom connectors on all plans [21] | Free plan limited to one custom connector [21] |
| Anthropic | Claude Code | Client over stdio and HTTP [22] | SSE marked deprecated [22] |
| Anthropic | Claude API MCP connector | Connects to remote servers from the Messages API [23] | Still beta; remote only; tool calls only [23] |
| OpenAI | Responses API | Remote MCP servers since 21 May 2025 [24] | Remote servers only [24] |
| OpenAI | ChatGPT | Apps SDK built on MCP since October 2025 [25]; custom remote servers on web [26] | Help Center lists Business, Enterprise and Edu only [26] |
| Google | Google Cloud | Managed remote servers for Maps, BigQuery, Compute Engine and GKE since 10 December 2025 [27] | Server side, not a client |
| Google | Gemini app | Custom apps added by MCP server URL [28] | US, adults, personal accounts, English only [28] |
| Microsoft | GitHub Copilot in VS Code | Generally available since 14 July 2025 [29] | Organisation policy off by default [29] |
| Microsoft | Copilot Studio | Tools and resources [30] | No prompts [30] |
| Microsoft | Windows 11 | On-device registry of agent connectors [31] | Documentation still marks it pre-release [31] |
| AWS | Kiro | Local and remote servers; prompts, resources, elicitation [32] | — |
| AWS | AWS MCP Server | Managed server for AWS services, generally available 6 May 2026 [33] | Server side, not a client |
| xAI | Grok API | Remote MCP tools [34] | Streamable HTTP and SSE only [34] |
| Mistral | Custom connectors | Any remote MCP server [35] | No resources or prompts [35] |
| Zed | Zed editor | Tools and prompts [36] | Resources not listed [36] |
| Apple | Xcode | Exposes an MCP server to external agents [37] | No documented MCP client found |

Three patterns stand out. First, cloud products connect only to remote servers, so stdio survives mainly in desktop, CLI and IDE hosts [23][24][22][32]. Second, the tools primitive is nearly universal while resources and prompts are patchy [23][30][35][36]. Third, product names shifted in 2026 without MCP being dropped: Google replaced Gemini CLI with Antigravity CLI for consumer subscribers in June 2026 [38], and Cursor's MCP documentation now sits under xAI's "Grok Build" [39].

## Where the evidence is thin

- ChatGPT plan availability is unsettled: the Help Center restricts custom MCP servers to business tiers [26], but other descriptions of OpenAI's developer documentation suggest wider access. This could not be reconciled.
- The official per-client feature matrix that once listed which hosts support which primitives is no longer published, so the limits above come from each vendor's own documentation.
- Gemini API support for MCP could not be confirmed on Google's documentation and is omitted from the table.
- Server counts have not been officially updated since December 2025, and the "10,000" figure was worded three different ways [13][14].

## Sources

[1] Introducing the Model Context Protocol (Anthropic). https://www.anthropic.com/news/model-context-protocol
[2] Specification (2024-11-05), Model Context Protocol. https://modelcontextprotocol.io/specification/2024-11-05
[3] Key Changes (2025-03-26), Model Context Protocol. https://modelcontextprotocol.io/specification/2025-03-26/changelog
[4] Key Changes (2025-06-18), Model Context Protocol. https://modelcontextprotocol.io/specification/2025-06-18/changelog
[5] Key Changes (2025-11-25), Model Context Protocol. https://modelcontextprotocol.io/specification/2025-11-25/changelog
[6] Key Changes (2026-07-28), Model Context Protocol. https://modelcontextprotocol.io/specification/2026-07-28/changelog
[7] The 2026-07-28 Specification (MCP Blog). https://blog.modelcontextprotocol.io/posts/2026-07-28/
[8] Deprecated Features (2026-07-28), Model Context Protocol. https://modelcontextprotocol.io/specification/2026-07-28/deprecated
[9] MCP Apps - Bringing UI Capabilities To MCP Clients (MCP Blog). https://blog.modelcontextprotocol.io/posts/2026-01-26-mcp-apps/
[10] Two Years of MCP Builders (MCP Blog). https://blog.modelcontextprotocol.io/posts/mcp-turns-two/
[11] A More Predictable Release Cycle for MCP (MCP Blog). https://blog.modelcontextprotocol.io/posts/mcp-release-cycle/
[12] Building to Last: A New Governance Model for MCP (MCP Blog). https://blog.modelcontextprotocol.io/posts/2025-07-31-governance-for-mcp/
[13] Donating the Model Context Protocol and establishing the Agentic AI Foundation (Anthropic). https://www.anthropic.com/news/donating-the-model-context-protocol-and-establishing-of-the-agentic-ai-foundation
[14] Linux Foundation Announces the Formation of the Agentic AI Foundation (Linux Foundation). https://www.linuxfoundation.org/press/linux-foundation-announces-the-formation-of-the-agentic-ai-foundation
[15] Governance and Stewardship, Model Context Protocol. https://modelcontextprotocol.io/community/governance
[16] The MCP Registry, Model Context Protocol. https://modelcontextprotocol.io/registry/about
[17] MCP Security Notification: Tool Poisoning Attacks (Invariant Labs). https://invariantlabs.ai/blog/mcp-security-notification-tool-poisoning-attacks
[18] Critical RCE Vulnerability in mcp-remote: CVE-2025-6514 Threatens LLM Clients (JFrog). https://jfrog.com/blog/2025-6514-critical-mcp-remote-rce-vulnerability/
[19] Security Best Practices, Model Context Protocol. https://modelcontextprotocol.io/docs/tutorials/security/security_best_practices
[20] Tool Annotations as Risk Vocabulary: What Hints Can and Can't Do (MCP Blog). https://blog.modelcontextprotocol.io/posts/2026-03-16-tool-annotations/
[21] Get started with custom connectors using remote MCP (Claude Help Center). https://support.claude.com/en/articles/11175166-getting-started-with-custom-connectors-using-remote-mcp
[22] Connect Claude Code to tools via MCP (Claude Code docs). https://code.claude.com/docs/en/mcp
[23] MCP connector (Claude Platform docs). https://platform.claude.com/docs/en/agents-and-tools/mcp-connector
[24] New tools and features in the Responses API (OpenAI). https://openai.com/index/new-tools-and-features-in-the-responses-api/
[25] Introducing apps in ChatGPT and the new Apps SDK (OpenAI). https://openai.com/index/introducing-apps-in-chatgpt/
[26] Connecting custom MCP servers in ChatGPT (OpenAI Help Center). https://help.openai.com/en/articles/12584461-developer-mode-apps-and-full-mcp-connectors-in-chatgpt-beta
[27] Announcing Model Context Protocol (MCP) support for Google services (Google Cloud blog). https://cloud.google.com/blog/products/ai-machine-learning/announcing-official-mcp-support-for-google-services
[28] Connect & manage custom apps for Gemini Apps (Gemini Apps Help). https://support.google.com/gemini/answer/17209137?hl=en
[29] Model Context Protocol (MCP) support in VS Code is generally available (GitHub Changelog). https://blog.github.com/changelog/2025-07-14-model-context-protocol-mcp-support-in-vs-code-is-generally-available/
[30] Extend your agent with Model Context Protocol (Microsoft Learn). https://learn.microsoft.com/microsoft-copilot-studio/agent-extend-action-mcp
[31] Model Context Protocol (MCP) on Windows (Microsoft Learn). https://learn.microsoft.com/windows/ai/mcp/overview
[32] MCP (Kiro docs). https://kiro.dev/docs/mcp/
[33] The AWS MCP Server is now generally available (AWS What's New). https://aws.amazon.com/about-aws/whats-new/2026/05/aws-mcp-server/
[34] Remote MCP tools (xAI docs). https://docs.grok.com/docs/guides/tools/remote-mcp-tools
[35] MCP Connectors (Mistral documentation). https://docs.mistral.ai/le-chat/knowledge-integrations/connectors/mcp-connectors
[36] Model Context Protocol (Zed docs). https://zed.dev/docs/ai/mcp
[37] Giving external agents access to Xcode (Apple Developer Documentation). https://developer.apple.com/documentation/xcode/giving-external-agents-access-to-xcode.md
[38] An important update: transitioning Gemini CLI to Antigravity CLI (Google Developers Blog). https://developers.googleblog.com/en/an-important-update-transitioning-gemini-cli-to-antigravity-cli/
[39] Model context protocol (MCP) (Grok Build docs). https://docs.grok.com/build/agents-window/mcp
