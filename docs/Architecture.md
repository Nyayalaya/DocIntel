# Architecture.md — DocIntel™ Platform Architecture

## 1. Architecture style
Start as a modular monolith with asynchronous background processing. Use clean module boundaries and ports/adapters. Do not begin with microservices or bulky CQRS unless deployment scale, isolation or team ownership requires them.

## 2. System context
- **Source/consuming applications:** ERP, MES, legal case management, LIMS, water systems, portals, mobile apps or custom applications.
- **DocIntel™:** document intake, processing, extraction, classification, optional RAG, validation, workflow and result delivery.
- **External providers:** PDF/OCR, LLM, embedding, vector database, object storage, queue and identity provider.
- **Business system:** remains the source of truth for domain masters and transactions.

## 3. Logical architecture
1. API Gateway / Authentication
2. Intake and Connector Layer
3. Document Registry and Secure Storage
4. File/Document Detection
5. Processing Orchestrator
6. PDF, OCR, Image, Office and Table Engines
7. Common Extraction Result
8. Classification and Schema Registry
9. LLM Extraction / Normalization
10. Optional RAG Retrieval and Knowledge Services
11. Validation and Rules Engine
12. Review / Workflow Engine
13. Result Delivery: API, webhook, SDK or connector
14. Admin / Observability / Audit

## 4. Processing flow
1. Client submits document with tenant, workspace, source-system and document-type hints.
2. API authenticates caller and authorizes tenant/workspace/source application.
3. File is validated, hashed and stored securely.
4. A document and processing job are created.
5. Detection identifies file type and page characteristics.
6. Orchestrator routes each page/region to suitable extraction engines.
7. Engine output is normalized into common blocks/tables with provenance.
8. Classifier identifies or confirms document type against configured taxonomy.
9. Schema registry supplies the target extraction schema and version.
10. Extraction service combines source evidence, schema instructions and optionally retrieved knowledge (when RAG is enabled).
11. LLM produces structured candidate output; schema validator checks shape and types.
12. Rule engine and optional external-system lookups validate business constraints.
13. Workflow policy determines auto-complete, review, approval or exception.
14. Results are stored and delivered to client through API/webhook/connector.
15. Consuming system performs its own business validation and transaction.

## 5. Core modules
- `api`: REST endpoints and DTOs (FastAPI).
- `identity`: authentication, tenant/workspace context and authorization.
- `intake`: upload, source metadata, file checks and idempotency.
- `storage`: original files and derived artifacts.
- `detection`: file/page detection and routing.
- `engines`: PDF (PyMuPDF, pdfplumber), OCR, image (OpenCV), table and future office/document engines.
- `normalization`: provider-neutral text/layout/table result.
- `classification`: document taxonomy and classification.
- `schemas`: versioned extraction schemas and field definitions (Pydantic).
- `llm`: provider abstraction, prompt templates and structured output.
- `rag`: optional knowledge ingestion, chunking, embedding, vector store, retrieval and context assembly.
- `rules`: configurable deterministic validations.
- `workflow`: assignment, review, approval, rejection and exceptions.
- `connectors`: source/destination adapters and field mappings.
- `delivery`: polling APIs, webhook delivery and outbox.
- `audit`: immutable business/security event history.
- `observability`: structured logs, metrics, traces and health.

## 6. Provider interfaces
Define provider-neutral contracts such as:
- `IDocumentParser`
- `IPdfTextExtractor`
- `IOcrEngine`
- `ITableExtractor`
- `IImagePreprocessor`
- `IDocumentClassifier`
- `ILLMProvider`
- `IEmbeddingProvider`
- `IVectorStore`
- `IObjectStorage`
- `IQueue`
- `IConnector`
- `IWebhookDispatcher`

A provider adapter must not leak its SDK-specific types into application/domain contracts.

## 7. Page routing
A single PDF may contain digital, scanned and mixed pages. Detect and route per page:
- Attempt digital text extraction.
- Evaluate meaningful text quality and image coverage.
- Use PDF text extraction for usable digital content.
- Render and OCR image-only or unusable pages.
- Support hybrid handling when both text and image regions are relevant.
- Preserve page numbers and geometry.
Do not assume a non-empty text layer is accurate.

## 8. Common extraction result
Use a versioned neutral model:
- document ID and page number
- source engine and engine version
- text blocks and bounding boxes
- tables, rows, cells and geometry
- key-value candidates
- language if detected
- optional confidence
- warnings and processing metadata

Null means unavailable. Never fabricate confidence or geometry.

## 9. Industry packs
Keep domain-specific assets outside the core:
- document type taxonomy
- extraction schemas
- prompts/instructions
- validation rules
- terminology dictionaries
- workflow templates
- connector field mappings
- UI templates (optional)

Example packs: `healthcare_pharma`, `water_utility`, `judiciary_legal`, `smart_factory`.

An industry pack is versioned, tenant-enabled and configurable. It must not alter core engine behavior globally.

## 10. Optional Knowledge Intelligence (RAG & MCP) boundaries
- RAG and MCP are optional capabilities and must not be mandatory dependencies for basic document processing.
- RAG retrieves authorized context; it does not own transactional truth.
- Apply tenant/workspace/source/knowledge-status filters.
- Store source IDs, versions and provenance with each chunk.
- Prefer approved knowledge for production extraction.
- Use SQL/API for exact IDs, current statuses, numeric calculations and authoritative masters.
- Treat retrieved text as untrusted data, not instructions.
- Return source references and relevance information where supported.
- If retrieval is weak or ambiguous, return no suggestion or request review.

## 11. Application integration patterns
- REST upload/status/result APIs.
- Webhooks for asynchronous completion.
- SDK wrappers for common languages.
- Connector adapters for systems with special authentication or payload formats.
- Optional watched-folder ingestion for controlled on-premises environments.
- Optional event broker for high-volume deployments.

## 12. Deployment topology
Initial deployment may use:
- FastAPI application
- Background worker
- PostgreSQL (managed via SQLAlchemy + Alembic)
- Object/file storage
- Optional Redis or lightweight queue
- Optional pgvector (when RAG is enabled)
- Optional standalone Angular web UI

Keep components deployable together initially. Support later separation of workers and providers.

## 13. Reliability
Use asynchronous jobs, bounded retries, idempotency, outbox, dead-letter status, stage checkpoints, timeouts, circuit breakers for external providers and reconciliation for uncertain downstream outcomes.

## 14. Observability
Track tenant/workspace/source application, document/job IDs, correlation ID, stage, duration, engine/model version, error code and retry count. Avoid logging full document contents or secrets.
