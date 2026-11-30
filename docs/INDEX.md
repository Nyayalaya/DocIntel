# DocIntel™ Documentation Index

**Project:** DocIntel™ — Intelligent Document Processing and Understanding Platform  
**Tagline:** One Document Intelligence Platform. Any Industry. Any Application.

| Document | Purpose |
|---|---|
| [`PRO.md`](PRO.md) | Product vision, scope, requirements and acceptance criteria |
| [`DESIGN.md`](DESIGN.md) | User journeys, optional Angular UI and UX principles |
| [`Architecture.md`](Architecture.md) | Generic runtime architecture and module boundaries |
| [`Database.md`](Database.md) | Multi-tenant data model |
| [`API.md`](API.md) | REST API, webhooks, SDK and connector contracts |
| [`Agents.md`](Agents.md) | Antigravity coding-agent instructions |
| [`README.md`](README.md) | Project overview and technology direction |
| [`Project Implementation.md`](Project%20Implementation.md) | Phased implementation roadmap |
| [`Setup.md`](Setup.md) | Windows and VS Code development setup |
| [`Feature Development.md`](Feature%20Development.md) | Feature workflow and backlog |
| [`Authentication & Security.md`](Authentication%20%26%20Security.md) | Authentication, authorization and security controls |
| [`MCP Connection.md`](MCP%20Connection.md) | Optional MCP usage for development/platform extensions |
| [`Integration.md`](Integration.md) | External application integration and ownership |
| [`Testing and QA.md`](Testing%20and%20QA.md) | Test strategy and release gates |
| [`Debugging.md`](Debugging.md) | Troubleshooting and diagnostics |
| [`Industry Packs.md`](Industry%20Packs.md) | Healthcare, water, judiciary and smart factory extensions |
| [`Feature Development Prompt.md`](Feature%20Development%20Prompt.md) | Reusable Antigravity prompt |

## Recommended reading order
1. [`README.md`](README.md)
2. [`PRO.md`](PRO.md)
3. [`DESIGN.md`](DESIGN.md)
4. [`Architecture.md`](Architecture.md)
5. [`Database.md`](Database.md)
6. [`API.md`](API.md)
7. [`Integration.md`](Integration.md)
8. [`Authentication & Security.md`](Authentication%20%26%20Security.md)
9. [`Agents.md`](Agents.md)
10. [`Project Implementation.md`](Project%20Implementation.md)
11. [`Setup.md`](Setup.md)
12. [`Feature Development.md`](Feature%20Development.md)
13. [`Industry Packs.md`](Industry%20Packs.md)
14. [`Testing and QA.md`](Testing%20and%20QA.md)
15. [`Debugging.md`](Debugging.md)
16. [`MCP Connection.md`](MCP%20Connection.md)
17. [`Feature Development Prompt.md`](Feature%20Development%20Prompt.md)

## Architectural rule
DocIntel™ core stays generic. Industry-specific schemas, rules and prompts belong in industry packs. System-specific authentication and payload mapping belong in connectors. Consuming applications may own their own UI/UX. The DocIntel™ standalone Angular UI is optional, and RAG/knowledge intelligence is optional.
