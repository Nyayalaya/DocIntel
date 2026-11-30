# Debugging — DocIntel™ Troubleshooting

## 1. First diagnostic steps
Collect document ID, job ID, tenant/workspace, source application, correlation ID and failed stage. Inspect sanitized logs and stage records. Reproduce with a synthetic or masked document. Add a regression test after fixing.

## 2. Common issues
### API fails to start
Check active virtual environment, Python version, dependencies, import paths and environment variables:
```bat
python --version
where python
pip check
uvicorn app.main:app --reload
```

### PDF text is empty or incorrect
The PDF may be scanned, mixed, malformed or have a bad hidden text layer. Inspect rendered page and detector result; route to OCR when needed.

### Table structure is wrong
Inspect page crop, rotation, border detection, text alignment, repeated headers and multi-page continuation. Compare extracted cells to the rendered page.

### OCR accuracy is poor
Inspect resolution, skew, rotation, contrast, noise, language and preprocessing. Use controlled diagnostic artifacts with access restrictions and retention.

### Wrong document classification
Inspect document hints, classifier version, taxonomy and sample data. Allow user correction and record the corrected label for governed improvement.

### LLM extraction is wrong
Check selected schema version, prompt template, source evidence, context size, provider response and schema validation. Do not patch by blindly increasing temperature.

### RAG returns irrelevant knowledge
Verify RAG is enabled for the tenant/workspace, then check tenant/workspace/source filters, approval state, chunking, embedding model consistency, vector dimensions, metric and relevance threshold.

### Cross-industry behavior leaks
Check whether domain-specific terms/rules were incorrectly added to core. Move them to the relevant industry pack and add regression tests for other packs.

### Connector fails
Check client credentials, token audience/scopes, payload mapping, webhook signature, idempotency key and downstream response. Reconcile uncertain timeouts before retry.

## 3. Diagnostic fields
`correlation_id`, `tenant_id`, `workspace_id`, `source_application_id`, `document_id`, `job_id`, `page_number`, `stage`, `engine/provider version`, `schema version`, `model version`, `error code`, `duration_ms` and `retry count`.

## 4. Safe logging
Do not log secrets, authorization headers, full document bytes, unrestricted OCR text, private legal content, medical data or full prompts containing sensitive information. Use masked fixtures and access-controlled artifacts.

## 5. Incident checklist
1. One document or all documents?
2. One industry pack or all packs?
3. One source application or all connectors?
4. Which stage failed?
5. Is original document intact?
6. Was page routing correct?
7. Did common extraction contract validate?
8. Was the correct schema selected?
9. If RAG is enabled, did it apply correct access filters?
10. Did consuming system accept the result?
11. Is retry safe with the same idempotency key?
12. Has a regression test and documentation update been added?
