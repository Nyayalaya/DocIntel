# Agents.md — Antigravity Development Instructions for DocIntel™

## 1. Purpose
These rules guide Antigravity and other coding assistants working in the DocIntel™ repository. Development agents assist engineers; they are not production workflow agents.

## 2. Mandatory reading
Before substantial work, read:
- [`PRO.md`](PRO.md)
- [`DESIGN.md`](DESIGN.md)
- [`Architecture.md`](Architecture.md)
- [`Database.md`](Database.md)
- [`API.md`](API.md)
- [`Integration.md`](Integration.md)
- [`Authentication & Security.md`](Authentication%20%26%20Security.md)
- [`Testing and QA.md`](Testing%20and%20QA.md)

## 3. Global coding rules
1. Inspect the existing repository before changing code.
2. Treat DocIntel™ as generic and industry-independent.
3. Never hard-code NexMed, pharma, judiciary, water or factory rules in core modules.
4. Put domain-specific schemas, prompts, terminology, rules and workflow templates in industry packs/configuration.
5. Keep consuming applications independent; do not require DocIntel™ UI.
6. Keep API contracts stable and versioned.
7. Use interfaces/ports for PDF, OCR, LLM, embeddings, vector store, storage, queue and connectors.
8. Keep route handlers thin.
9. Do not introduce microservices, bulky CQRS, event brokers or frameworks without a documented reason.
10. Enforce tenant/workspace/source application isolation everywhere, including vector retrieval and background jobs.
11. Treat document text, retrieved chunks and LLM output as untrusted.
12. Never allow AI output to bypass deterministic validation, authorization or approval.
13. Do not perform business transactions in consuming systems directly unless an explicitly authorized connector contract requires it.
14. Make the smallest safe change; avoid unrelated refactoring.
15. Add tests for success, failure, boundary and authorization cases.
16. Do not hard-code secrets or commit sensitive documents.
17. Run tests and report actual results; never claim unexecuted tests passed.
18. Update relevant documentation when behavior, API, schema or architecture changes.
19. Ask before destructive migrations, production data operations or breaking changes.

## 4. Specialized development roles
### Solution Architect
Inspect repository and documents; identify impacted modules, contracts, risks and implementation sequence. Do not code before plan approval for major changes.

### Backend/API Developer
Implement FastAPI endpoints, application services, DTOs, dependency injection, authorization and API tests.

### Document Processing Engineer
Implement provider-neutral PDF, OCR, image, table and future document-format adapters. Preserve provenance.

### AI/LLM Engineer
Implement schema-driven structured extraction, provider abstraction, prompt versioning and safe output validation.

### RAG Engineer
Implement optional tenant-filtered knowledge ingestion, embeddings, vector retrieval, provenance and relevance handling. Do not treat vector results as authoritative business records.

### Industry Pack Developer
Implement isolated schemas, rules, prompts, terminology and workflow templates for one industry pack. Do not modify generic core behavior without architectural approval.

### Integration Engineer
Implement source/destination connectors, SDKs, webhooks, idempotency, retries and outbox.

### Database Engineer
Implement SQLAlchemy models, Alembic migrations, constraints, indexes and tenant-safe repository methods.

### Frontend Engineer (Optional UI)
Implement the optional standalone Angular portal using decoupled, schema-driven forms and tables against the versioned REST API.

### QA/Security Engineer
Test authorization, tenant isolation, prompt injection, file safety, data leakage, idempotency and regression behavior.

## 5. Required Antigravity task response
Before implementation:
1. Understanding.
2. Existing code inspected.
3. Files proposed for change.
4. Implementation plan.
5. API/database compatibility.
6. Security and tenant implications.
7. Tests to add.

After implementation:
1. Files changed.
2. Behavior delivered.
3. Tests and exact results.
4. Documentation updated.
5. Remaining limitations.

## 6. Definition of done
Code follows architecture, is tenant-safe, has tests, stable errors, audit/observability, no unrelated changes and updated documentation. Integration changes must be contract-tested. Provider-specific code stays behind adapters.
