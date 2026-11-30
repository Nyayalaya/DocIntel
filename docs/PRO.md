# PRO.md — DocIntel™ Product Requirements Overview

## 1. Product identity
- **Project Name:** DocIntel™
- **Full Name:** Intelligent Document Processing and Understanding Platform
- **Tagline:** One Document Intelligence Platform. Any Industry. Any Application.
- **Purpose:** Provide reusable document ingestion, extraction, understanding, optional retrieval, validation, workflow and integration capabilities for enterprise systems across industries.
- **Deployment:** On-premises, private cloud or public cloud, subject to deployment requirements.
- **Primary integration model:** API-first, UI-independent, multi-tenant and configurable.

## 2. Product vision
DocIntel™ is a generic document intelligence platform. It accepts documents from external business applications or its optional standalone Angular interface, identifies document content and structure, extracts text, tables and layout, uses AI/LLM and optional RAG where appropriate, applies configurable validation and workflows, and returns structured, traceable results to the consuming system.

DocIntel™ is not an ERP, MES, legal case-management system, laboratory system or water-management application. Those systems remain the owners of their business records and processes.

## 3. Supported industry examples
- **Healthcare and pharmaceuticals:** purchase invoices, prescriptions where legally permitted, batch/expiry records, laboratory reports and regulatory documents.
- **Water and utilities:** water-quality reports, sampling sheets, inspection records, maintenance reports and compliance certificates.
- **Judiciary and legal:** petitions, affidavits, court orders, judgments, notices, contracts and case bundles.
- **Smart manufacturing and factories:** production logbooks, shift reports, inspection sheets, quality reports, maintenance records, work instructions and certificates.
- **Other industries:** configurable document types, schemas, rules and workflows.

These are examples, not hard-coded platform assumptions.

## 4. Core product principles
1. **Industry agnostic:** no industry-specific assumptions in the core processing engine.
2. **Application agnostic:** consuming systems can use their own UI/UX.
3. **API first:** all core capabilities are accessible through secured APIs.
4. **Optional standalone UI:** DocIntel™ may provide an Angular administration, monitoring and document-review portal, but it is not mandatory.
5. **Configurable industry packs:** domain schemas, extraction instructions, validation rules, terminology and workflow templates are extensions.
6. **Human-in-the-loop:** critical or uncertain results require review according to policy.
7. **Evidence and traceability:** extracted values link to source page/region and processing provenance where available.
8. **Secure multi-tenancy:** strict tenant, workspace and integration boundaries.
9. **Provider independent:** PDF/OCR/LLM/embedding/vector storage providers can be replaced through interfaces.
10. **Business-system ownership:** the consuming system remains the source of truth for its business data and transactions.
11. **Optional knowledge intelligence:** RAG, embeddings, vector search and MCP are optional and never mandatory for basic document processing.

## 5. Problem statement
Organizations receive documents in many formats and layouts: born-digital PDFs, scanned PDFs, images, office documents and mixed files. Manual reading and re-entry into business applications is slow, inconsistent and difficult to scale. A reusable platform is needed to extract, understand, classify, retrieve and validate document information without forcing every business application to build its own OCR/AI pipeline.

## 6. Goals
- Accept documents from external systems, APIs, SDKs, watched folders and optional DocIntel™ Angular UI.
- Support born-digital PDFs, scanned PDFs, mixed PDFs and configured image/document formats.
- Detect document type and route pages to suitable processing engines.
- Extract text, tables, layout, key-value pairs and document metadata.
- Support configurable LLM-based extraction into versioned schemas.
- Support optional RAG over authorized knowledge sources with provenance.
- Apply configurable deterministic validation rules.
- Provide human review and exception workflows where required.
- Return structured data, evidence, confidence and processing status.
- Integrate with multiple consuming systems through connectors and webhooks.
- Support industry-specific packs without contaminating the generic core.
- Provide audit, monitoring, security, retention and operational controls.

## 7. Non-goals
- Replacing consuming applications or their business databases.
- Owning ERP inventory, MES production, legal case, laboratory or utility transactions.
- Treating LLM output as automatically correct.
- Automatically executing high-impact business actions without the consuming system's authorization.
- Training a foundation model as a requirement for MVP.
- Hard-coding one industry's document schema into the core platform.

## 8. Product capabilities
### Document intake
Upload APIs, SDKs, UI upload, connector ingestion, metadata, idempotency, file validation and secure storage.

### Document understanding
File/page detection, digital PDF extraction, OCR, layout/table recognition, classification, language detection where supported and document splitting.

### AI extraction
Schema-driven extraction, prompt templates, structured output, provider adapters, source evidence and confidence handling.

### Optional knowledge and RAG
Knowledge ingestion, chunking, embeddings, metadata filtering, retrieval, reranking (optional), source references, access control and optional MCP integration.

### Validation
Schema validation, configurable rule engine, cross-field checks, consuming-system lookups and exception creation.

### Workflow
Review, correction, approval/rejection, assignment, status tracking, audit and retry.

### Integration
REST APIs, webhooks, SDKs, connector adapters, event/outbox pattern and optional message broker.

### Administration and observability
Tenant/workspace management, integration credentials, document types, schemas, rules, workflow configuration, usage, logs and metrics.

## 9. Product deployment modes
1. **Embedded mode:** consuming application owns UI; DocIntel™ provides APIs and processing.
2. **Standalone mode:** users work through DocIntel™'s optional Angular portal.
3. **Hybrid mode:** consuming application initiates and owns business workflow while DocIntel™ provides a shared review/administration UI when configured.
4. **Private/on-premises mode:** processing and data remain in customer-controlled infrastructure where supported.

## 10. Functional requirements
- FR-01: Accept authenticated document submissions from multiple source applications.
- FR-02: Associate every submission with tenant, workspace, source application and correlation ID.
- FR-03: Securely store original documents and calculate content hashes.
- FR-04: Detect file type and document/page characteristics.
- FR-05: Route digital and scanned pages to appropriate engines.
- FR-06: Produce a provider-neutral extraction result.
- FR-07: Classify documents using configured taxonomy.
- FR-08: Extract fields/tables using a selected versioned schema.
- FR-09: When RAG is enabled, retrieve only authorized and relevant knowledge.
- FR-10: Run deterministic validation rules and optional external lookups.
- FR-11: Support configurable review and approval policies.
- FR-12: Return results through API and/or webhooks.
- FR-13: Support connector-specific payload mapping.
- FR-14: Preserve versions, evidence, audit events and processing provenance.
- FR-15: Support deletion and retention policies.
- FR-16: Support industry packs as separately versioned extensions.

## 11. Quality requirements
Security, tenant isolation, traceability, reliability, modularity, observability, portability, API compatibility, predictable cost and maintainability are mandatory design qualities.

## 12. MVP acceptance criteria
1. A client application can submit a document without using DocIntel™ UI.
2. DocIntel™ returns a document/job identifier immediately.
3. Digital, scanned and mixed PDFs are processed.
4. Text and tables are normalized into a common result.
5. At least one configurable document schema can produce structured extraction.
6. Validation issues and source evidence are returned.
7. A client can retrieve status and results through API.
8. A webhook can notify the client when processing completes.
9. Tenant and source-application isolation are tested.
10. RAG is optional and can be enabled for a configured knowledge domain without being required for basic document processing.
11. No consuming-system business transaction is executed without its own authorization and validation.
