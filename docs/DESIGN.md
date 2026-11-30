# DESIGN.md — DocIntel™ Product and UX Design

## 1. UX philosophy
DocIntel™ is API-first and UI-independent. A customer may use its existing Angular, React, mobile, MES, ERP, legal or utility interface. DocIntel™ must not force users to switch to a separate portal.

The optional DocIntel™ Angular UI is primarily for platform administration, document operations, monitoring, knowledge management and review workflows when a customer chooses DocIntel™-hosted review.

## 2. Supported interaction models
### A. External application UI (default integration pattern)
1. User uploads a document in the consuming application.
2. Consuming application sends file and metadata to DocIntel™ API.
3. DocIntel™ processes asynchronously.
4. Consuming application receives webhook or polls status.
5. Consuming application displays extracted fields/evidence using its own UI.
6. Corrections and approvals may be sent back to DocIntel™ or handled by the consuming application, according to the integration contract.

### B. DocIntel™ standalone Angular portal
Users can upload documents, monitor jobs, review extraction, manage knowledge and administer configuration if enabled.

### C. Hybrid review
A consuming application starts processing but opens a DocIntel™-hosted Angular review screen through secure, short-lived, scoped access. This is optional and must not be assumed for every integration.

## 3. Optional DocIntel™ screens
- Operations dashboard: document volume, processing status, failures, latency and usage.
- Document inbox: documents, source application, document type, tenant/workspace and status.
- Document viewer/review: source document, extracted fields, tables, evidence and validation issues.
- Document type/schema studio: configure schema, field descriptions, extraction instructions and versions.
- Workflow studio: configure review/approval steps and thresholds.
- Knowledge management: manage sources, chunks, embedding status, approvals and retrieval diagnostics (when RAG is enabled).
- Connector management: configure source/destination systems, credential references, mappings and webhooks.
- Administration: tenant, workspace, roles, policies, retention and audit.

## 4. External UI integration requirements
Expose APIs for:
- Submit document.
- Get document/job status.
- Get extraction result and evidence.
- Submit corrections.
- Resolve validation issues.
- Submit review/approval decision when DocIntel™ owns that workflow.
- Retry eligible processing.
- Register/manage callback endpoints through authorized administration.

Use versioned JSON contracts. UI-specific formatting must remain in the consuming application.

## 5. Review experience guidelines
- Show original document beside extracted data.
- Highlight source page/region where coordinates are available.
- Clearly distinguish extracted value, AI suggestion, verified value and user-corrected value.
- Show confidence only when a provider supplies a meaningful score; do not invent scores.
- Show validation error, warning and informational messages separately.
- Preserve original extraction and correction history.
- Prevent approval when blocking rules remain unresolved.
- Allow consuming application to own approval if configured.

## 6. Industry-specific UX
Industry packs may provide optional templates:
- Pharma invoice review grid.
- Water quality result table.
- Legal document metadata and clause review.
- Smart factory logbook/inspection field review.

These are extensions. Core screens must be generic and schema-driven.

## 7. Visual design and frontend stack
- **Optional standalone UI stack:** Angular (TypeScript), using a clean enterprise design system, responsive layout and accessible controls.
- Keep the UI decoupled from the DocIntel™ core API so consuming applications can continue using their own frontends.
- Use reusable schema-driven forms and tables rather than one hard-coded screen per document type.
