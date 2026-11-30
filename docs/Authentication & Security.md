# Authentication & Security — DocIntel™

## 1. Security objectives
Protect documents, extracted data, knowledge, tenant boundaries, integrations and downstream business actions. Assume uploaded files, OCR text, retrieved chunks, prompts and model output may be malicious or incorrect.

## 2. Authentication
### Source applications
Register each consuming application as a client. Use OAuth2 client credentials, signed short-lived service JWT, mTLS or another approved mechanism. Validate issuer, audience (`docintel-api` or configured audience), expiry, signature and scopes.

### Human users
If a consuming application owns identity, accept delegated user context only through a trusted token exchange or signed claims. The optional DocIntel™ standalone Angular UI may use an enterprise identity provider.

### Authorization
Enforce permissions for upload, view, edit, review, approve, knowledge administration, schema administration, connector management and tenant administration.

## 3. Tenant/workspace/source isolation
- Derive tenant and client identity from validated credentials.
- Validate workspace and external record references against caller permissions.
- Enforce tenant scope in database, storage, cache, background jobs, webhooks and vector search.
- Consider PostgreSQL row-level security as defence in depth.
- Prevent cross-tenant document ID enumeration/access.
- Test isolation for all endpoints and retrieval paths.

## 4. File security
- Allow-list file types and verify file signatures.
- Enforce upload size, page count, image dimensions, processing duration and decompression limits.
- Generate random server-side storage keys.
- Store outside web root with least privilege.
- Malware scan where available.
- Protect against malformed PDF/image parser vulnerabilities and archive bombs.
- Do not execute embedded scripts or external links.
- Encrypt storage/backups where supported.

## 5. LLM/RAG security
- Treat document and retrieved content as data, not instructions.
- Defend against prompt injection.
- Do not expose unrestricted tools to the LLM.
- Apply tenant/workspace/access metadata filters before retrieval (when RAG is enabled).
- Prefer approved knowledge for production.
- Validate all structured model output.
- Verify IDs and authoritative values with consuming-system APIs.
- Never let the model approve or execute business transactions.
- Minimize sensitive content sent to external providers; support local/private providers where required.
- Record model, schema and prompt versions without logging sensitive full prompts by default.

## 6. Secrets and network
- Use secret manager or protected environment configuration.
- Never commit credentials.
- Rotate/revoke credentials.
- Use TLS outside local development.
- Configure CORS allow-list, rate limits, request size/time limits and secure headers.
- Restrict database, storage and worker network access.

## 7. Audit and retention
Audit uploads, access where required, corrections, approvals, rejections, schema/rule changes, knowledge ingestion, connector changes and webhook delivery. Define tenant-configurable retention for originals, extracted text, evidence, embeddings and audit.

## 8. Security acceptance tests
- Unauthenticated and unauthorized calls are rejected.
- Wrong audience/expired tokens are rejected.
- Cross-tenant document and vector access is impossible.
- Source application cannot access another source application's restricted data.
- Malicious/oversized files are rejected safely.
- Prompt injection cannot invoke privileged tools or bypass policy.
- Webhook signatures and replay protection are verified.
- Secrets and sensitive document content do not appear in logs.
