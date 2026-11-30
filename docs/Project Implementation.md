# Project Implementation — DocIntel™ Roadmap

## Guiding strategy
Build a generic, working platform core first. Add industry packs and optional RAG after the document pipeline and API contracts are stable. Implement one vertical slice at a time.

## Phase 0 — Product and architecture foundation
- Confirm product scope and deployment mode.
- Create repository and documentation.
- Decide Python version, FastAPI, PostgreSQL, SQLAlchemy, Alembic, storage and queue strategy.
- Define tenant/workspace/source-application model.
- Define common extraction result and API envelope.
- Record architecture decisions.

Deliverable: architecture-approved runnable skeleton.

## Phase 1 — Application foundation
- FastAPI app and versioned routing.
- Configuration and secrets management.
- Structured logging, correlation IDs and health endpoints.
- PostgreSQL connection (SQLAlchemy) and Alembic migrations.
- Dependency injection and interfaces.
- Basic authentication/authorization middleware.

Deliverable: secured API skeleton.

## Phase 2 — Generic document intake
- Upload API.
- File signature/type/size/page validation.
- Secure storage and SHA-256.
- Document/job records.
- Tenant/workspace/source application context.
- Idempotency and duplicate detection.

Deliverable: external application can submit a file without DocIntel™ UI.

## Phase 3 — Document engines
- Digital PDF text extraction (PyMuPDF).
- PDF table extraction (pdfplumber).
- OCR engine for images/scanned pages (replaceable OCR provider).
- Image preprocessing (OpenCV).
- OCR layout/table recognition.
- Per-page detection and routing.
- Common extraction result contract.

Deliverable: digital, scanned and mixed sample documents normalized.

## Phase 4 — Classification and schema registry
- Generic document taxonomy.
- Document classification interface.
- Versioned extraction schema registry.
- Configurable field definitions and data types (Pydantic).
- Schema selection based on source hint/classification.

Deliverable: same core engine can process multiple document types using different schemas.

## Phase 5 — LLM structured extraction
- Provider-neutral LLM interface.
- Prompt template/version management.
- Structured output.
- Evidence mapping.
- Pydantic/schema validation.
- Safe handling of missing and ambiguous fields.

Deliverable: document content converted into schema-driven JSON.

## Phase 6 — Validation and workflow
- Configurable deterministic rules.
- External lookup interface.
- Validation issues and severity.
- Review/correction/version history.
- Configurable approval policy.
- Webhook event on completion/review required.

Deliverable: traceable extraction with exception handling.

## Phase 7 — Integration framework
- Generic source application registration.
- Connector interface.
- Webhook subscriptions and delivery retries.
- Outbox and idempotency.
- .NET/Python SDK wrappers if justified.
- First reference integration: NexMed.

Deliverable: consuming application can submit and receive results through its own UI.

## Phase 8 — Optional RAG and knowledge
- Enable pgvector or selected vector store.
- Knowledge source registration.
- Tenant/workspace metadata filters.
- Chunking and embeddings.
- Retrieval, optional reranking and context assembly.
- Provenance and relevance threshold.
- Knowledge approval/versioning.

Deliverable: context-aware extraction with auditable sources (optional; core processing works without it).

## Phase 9 — Industry packs
Build independent packs one by one:
- Healthcare/pharma pack.
- Water/utility pack.
- Judiciary/legal pack.
- Smart factory/manufacturing pack.

Each pack contains schemas, terminology, prompts, rules, workflows and optional UI templates. The core must remain generic.

## Phase 10 — Optional DocIntel™ Angular UI
- Operations dashboard.
- Document inbox.
- Generic schema-driven review.
- Schema and workflow administration.
- Knowledge management.
- Connector and webhook administration.

Do not block API-only deployments on this Angular UI.

## Phase 11 — Production readiness
Security review, load tests, backup/restore, retention, monitoring, deployment automation, disaster recovery and operational runbooks.
