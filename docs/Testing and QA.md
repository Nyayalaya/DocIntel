# Testing and QA — DocIntel™

## 1. Test strategy
- Unit tests: detection, routing, schema validation, rules, chunking and mapping.
- Integration tests: database, storage, OCR/PDF providers, vector store and queue.
- Contract tests: REST API, SDK and connector contracts.
- End-to-end tests: external app submission through result delivery.
- Security tests: tenant isolation, file safety, prompt injection and webhook validation.
- Performance tests: concurrent documents, page count and provider latency.
- Regression corpus: synthetic or authorized masked documents from multiple industries.

## 2. Cross-industry test corpus
Include:
- Digital PDF with selectable text.
- Scanned PDF.
- Mixed digital/scanned PDF.
- Ruled and borderless tables.
- Multi-page tables.
- Rotated/low-quality images.
- Different languages if in scope.
- Complex headers/footers and repeated page headings.
- Malformed/password-protected files.
- Prompt-injection-like content in documents.

Add domain-specific examples for:
- Pharma invoice.
- Water-quality report.
- Legal order/petition.
- Smart factory logbook/inspection report.

Use expected ground-truth output for each schema.

## 3. Core tests
### Intake and isolation
- Valid files accepted; invalid/oversized files rejected.
- Duplicate idempotency key handled correctly.
- Tenant/workspace/source app authorization enforced.

### Engines
- Digital pages use PDF extraction.
- Scanned pages use OCR.
- Mixed pages route individually.
- Page order and geometry preserved.
- Table rows and columns remain correctly structured.

### LLM/schema
- Correct schema version selected.
- Missing fields remain null/unknown.
- Invalid output rejected safely.
- Evidence references map to source content.
- Prompt injection cannot change system behavior.

### Optional RAG
- Core document processing succeeds when RAG is disabled.
- When enabled, retrieval respects tenant/workspace/source filters.
- Unapproved knowledge excluded when policy requires.
- Source provenance is returned.
- Low relevance yields no match or review.
- Embedding model change triggers controlled re-indexing.

### Workflow/integration
- Blocking issues prevent configured approval.
- Only authorized roles can approve.
- Webhooks are signed and retry-safe.
- Duplicate handoff is prevented.
- Consuming system remains responsible for business transaction.

## 4. Metrics
- Document classification accuracy.
- Field-level extraction accuracy.
- Table row/column accuracy.
- Evidence coverage.
- Human correction rate.
- RAG retrieval relevance (when enabled).
- Review/exception rate.
- Processing duration and failure rate.
- Provider cost per page/document.
- Webhook delivery and connector retry rate.

Measure separately by document type, industry pack, language and source system.

## 5. Release gates
No critical security/tenant issue, no data leakage, no duplicate integration action, stable API contract, regression corpus passing agreed thresholds, tested backup/restore and documented operational recovery.
