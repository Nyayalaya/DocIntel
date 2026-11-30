# Database.md — DocIntel™ Data Model

## 1. Database principles
Use PostgreSQL (with SQLAlchemy and Alembic migrations) for platform metadata, workflow, schemas, audit and optionally pgvector. Store original documents and large derived artifacts in object/file storage. Do not make DocIntel™ the system of record for consuming-system business entities.

## 2. Tenant and integration model
### `tenants`
Platform customer boundary.

### `workspaces`
Optional logical/project/business-unit boundary within a tenant.

### `source_applications`
Registered consuming applications, such as NexMed, MES, legal case system or water portal.

### `integration_credentials`
Credential references and metadata only. Secret values belong in a secret manager or protected environment configuration.

## 3. Document and job tables
### `documents`
- id UUID PK
- tenant_id, workspace_id
- source_application_id
- external_document_id nullable
- original_file_name
- storage_key
- content_type, file_size, sha256
- document_type_hint, detected_document_type
- status
- submitted_by
- correlation_id
- created_at_utc, updated_at_utc

### `document_pages`
- id UUID PK
- tenant_id, document_id FK
- page_number
- detected_content_type
- selected_engine
- extraction_result JSONB
- processing_status
- created_at_utc

### `processing_jobs`
- id UUID PK
- tenant_id, document_id FK
- status, current_stage
- attempt_count
- started_at_utc, completed_at_utc
- last_error_code, sanitized_error_message

### `processing_stage_runs`
- id UUID PK
- tenant_id, job_id FK
- stage_name, provider_name, provider_version
- status, duration_ms
- input/output artifact references
- error_code
- started_at_utc, completed_at_utc

## 4. Schema and extraction tables
### `document_types`
- id UUID PK
- tenant_id nullable for platform templates
- code, name, description
- industry_pack_code nullable
- is_active

### `extraction_schemas`
- id UUID PK
- tenant_id nullable for platform templates
- document_type_id FK
- schema_code, version
- schema_definition JSONB
- extraction_instructions
- status, created_at_utc

### `extraction_results`
- id UUID PK
- tenant_id, document_id FK
- extraction_schema_id FK
- schema_version
- result_json JSONB
- validation_status
- review_status
- version
- created_at_utc, updated_at_utc

### `extraction_field_evidence`
- id UUID PK
- tenant_id, extraction_result_id FK
- field_path
- source_page_number
- source_bbox JSONB nullable
- source_text
- engine_name
- confidence nullable
- evidence_metadata JSONB

### `validation_issues`
- id UUID PK
- tenant_id, extraction_result_id FK
- field_path, code, severity, message
- rule_id nullable
- is_resolved
- resolved_by, resolved_at_utc, resolution_note

## 5. Optional Knowledge/RAG tables
### `knowledge_sources`
- id UUID PK
- tenant_id, workspace_id nullable
- source_type, source_name, external_source_id
- access_scope
- approval_status
- version, is_active
- created_at_utc

### `knowledge_chunks`
- id UUID PK
- tenant_id, workspace_id nullable
- knowledge_source_id FK
- source_version
- chunk_text
- metadata JSONB
- embedding vector (dimension configured per embedding model)
- is_active
- created_at_utc

### `embedding_models`
- id UUID PK
- provider, model_name, dimensions, version
- is_active

### `retrieval_audits`
- id UUID PK
- tenant_id, document_id nullable
- query_hash or safely minimized query reference
- retrieved_chunk_ids JSONB
- filters JSONB
- model/provider version
- created_at_utc

## 6. Rules and workflow
### `validation_rule_sets`, `validation_rules`
Versioned rule definitions scoped by platform, tenant, workspace or industry pack.

### `workflow_definitions`, `workflow_steps`
Configurable review/approval states and permissions.

### `workflow_instances`, `workflow_actions`
Per-document workflow state and action history.

## 7. Integration and audit
### `webhook_subscriptions`
Tenant/source-scoped endpoint metadata, event subscriptions and secret reference.

### `webhook_deliveries`
Payload reference, status, attempts, next retry, response code and timestamps.

### `integration_outbox`
Durable outbound event queue with unique idempotency key.

### `audit_events`
Actor, tenant, resource, action, before/after snapshot (minimized), correlation ID and timestamp.

## 8. Data rules
- Every tenant-owned record has `tenant_id`.
- Enforce tenant/workspace filtering in all repositories and vector searches.
- Use UTC timestamps.
- Use decimal/numeric for business numeric values; document-specific schema can define precision.
- Keep original file immutable or controlled by retention/version policy.
- Store source evidence separately from normalized values.
- Keep secrets out of ordinary tables.
- Use Alembic migrations and reviewed rollback procedures.
- Index tenant/status/time and foreign-key lookup paths.
- Configure vector dimensions and index based on the chosen embedding model and measured scale.

## 9. Retention
Retention is configurable by tenant and data category: originals, rendered pages, extracted text, results, evidence, embeddings and audit events. Removing a source must deactivate or remove derived chunks according to retention policy and legal obligations.
