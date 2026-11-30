# MCP Connection — Optional Development and Platform Extension

## 1. Is MCP mandatory?
No. DocIntel™ does not require MCP to ingest, process, extract or return documents. MCP is different from RAG:
- **RAG:** retrieves relevant knowledge to provide context to a model (also optional).
- **MCP:** exposes tools/resources to an AI client through a standard protocol.

## 2. Development-time MCP
Antigravity may use supported MCP servers for controlled development tasks:
- Workspace-scoped filesystem/repository access.
- Git inspection.
- Read-only local database schema inspection.
- Allow-listed test/build commands.
- Official technical documentation retrieval.

Use the current Antigravity documentation for exact setup and supported configuration. Do not invent or copy unverified server configuration.

## 3. Security
- Start with read-only, least-privilege tools.
- Restrict filesystem access to the repository.
- Use a disposable development database.
- Require confirmation for destructive commands and external writes.
- Never expose production invoices, credentials or unrestricted shell/database access.
- Log and review tool access.

## 4. Future DocIntel™ MCP server
A future optional DocIntel™ MCP server could expose narrow, authenticated tools:
- Submit document to a tenant-authorized workspace.
- Get processing status.
- Search approved knowledge.
- Retrieve extraction summary.
- List validation issues.

Do not expose arbitrary SQL, unrestricted file access, cross-tenant search, approval bypass or downstream business posting. Any write tool requires authorization, audit and explicit confirmation.
