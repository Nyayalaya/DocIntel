# API.md — DocIntel™ REST API

## 1. Conventions
- Base path: `/api/v1`
- OpenAPI/Swagger title: `DocIntel™ API` — Intelligent Document Processing and Understanding Platform
- JSON UTF-8.
- OAuth2 client credentials, signed service JWT or mTLS for service-to-service calls.
- User identity may be delegated by the consuming application.
- Every request has a correlation ID.
- Tenant/workspace/source application are derived from validated credentials/claims and authorized metadata, not trusted from arbitrary body fields.
- Async processing returns `202 Accepted`.
- Use idempotency keys for submissions and outbound actions.

## 2. Response envelope
```json
{
  "success": true,
  "data": {},
  "error": null,
  "traceId": "correlation-id"
}
```

## 3. Core endpoints
### Submit document
`POST /api/v1/documents`
Multipart file + metadata:
- externalDocumentId
- workspace reference (authorized)
- documentTypeHint (optional)
- sourceRecordType/sourceRecordId (optional business correlation)
- callback reference (only if pre-registered/authorized)

Headers: `Authorization`, `Idempotency-Key`, `X-Correlation-ID`.

Returns `documentId`, `jobId`, `status`.

### Get document
`GET /api/v1/documents/{documentId}`

### Get job status
`GET /api/v1/jobs/{jobId}`

### Get extraction result
`GET /api/v1/documents/{documentId}/extraction`

### Update extraction draft
`PUT /api/v1/documents/{documentId}/extraction`
Use optimistic concurrency and permission checks.

### Review/workflow
- `POST /api/v1/documents/{documentId}/submit-review`
- `POST /api/v1/documents/{documentId}/approve`
- `POST /api/v1/documents/{documentId}/reject`
These endpoints are used only when DocIntel™ owns the review workflow. Otherwise the consuming application owns approval and sends correction/decision data under an agreed contract.

### Retry
`POST /api/v1/documents/{documentId}/retry`

### Document types and schemas
- `GET /api/v1/document-types`
- `GET /api/v1/document-types/{typeId}/schemas`
- `GET /api/v1/schemas/{schemaId}`

### Knowledge (optional RAG)
- `POST /api/v1/knowledge/sources`
- `POST /api/v1/knowledge/sources/{sourceId}/ingest`
- `GET /api/v1/knowledge/sources`
- `GET /api/v1/knowledge/search` (authorized diagnostic/search use only)

### Webhooks
- `POST /api/v1/webhooks/subscriptions`
- `GET /api/v1/webhooks/deliveries`

### Health
- `GET /health/live`
- `GET /health/ready`

## 4. Webhook events
Examples:
- `document.received`
- `document.processing.started`
- `document.processing.completed`
- `document.processing.failed`
- `document.review.required`
- `document.extraction.updated`

Webhook payload should include event ID, event type, document ID, job ID, status, timestamp, correlation ID and result reference. Avoid sending sensitive full document content by default.

## 5. SDKs and connectors
Provide thin SDKs (for example Python and .NET) that wrap the stable REST API. SDKs must not duplicate business logic. Connectors adapt authentication and payload formats for specific external applications.

## 6. Error codes
- `FILE_TYPE_UNSUPPORTED`
- `FILE_TOO_LARGE`
- `FILE_INVALID`
- `DOCUMENT_DUPLICATE`
- `DOCUMENT_NOT_FOUND`
- `PROCESSING_FAILED`
- `SCHEMA_NOT_FOUND`
- `EXTRACTION_SCHEMA_INVALID`
- `VALIDATION_FAILED`
- `TENANT_ACCESS_DENIED`
- `SOURCE_APPLICATION_DENIED`
- `IDEMPOTENCY_CONFLICT`
- `WEBHOOK_DELIVERY_FAILED`
- `PROVIDER_TIMEOUT`

## 7. API security
Validate authentication, audience, scopes, tenant/workspace access, source application, file limits, request size and rate limits. Do not expose stack traces, secrets, local paths, provider credentials or unrestricted internal errors.

## 8. Identity, Multi-Tenancy, RBAC & Source Applications (Phase 1)
- **Authentication:** `POST /api/v1/auth/login`, `POST /api/v1/auth/logout`, `POST /api/v1/auth/refresh`, `POST /api/v1/auth/switch-context`, `POST /api/v1/auth/forgot-password`, `POST /api/v1/auth/reset-password`, `POST /api/v1/auth/change-password`, `POST /api/v1/auth/verify-email`, `POST /api/v1/auth/accept-invitation`, `GET /api/v1/auth/me`, `POST /api/v1/auth/client-token`.
- **Tenants:** `GET /api/v1/tenants`, `POST /api/v1/tenants`, `GET /api/v1/tenants/{id}`, `PUT /api/v1/tenants/{id}`, `PATCH /api/v1/tenants/{id}/status`, `GET /api/v1/tenants/{id}/users`.
- **Workspaces:** `GET /api/v1/workspaces`, `POST /api/v1/workspaces`, `GET /api/v1/workspaces/{id}`, `PUT /api/v1/workspaces/{id}`, `PATCH /api/v1/workspaces/{id}/status`, `GET /api/v1/workspaces/{id}/users`, `PUT /api/v1/workspaces/{id}/users`.
- **Users:** `GET /api/v1/users`, `POST /api/v1/users`, `POST /api/v1/users/invitations`, `GET /api/v1/users/{id}`, `PUT /api/v1/users/{id}`, `PATCH /api/v1/users/{id}/status`, `PUT /api/v1/users/{id}/roles`, `PUT /api/v1/users/{id}/workspaces`.
- **Roles & Permissions:** `GET /api/v1/roles`, `POST /api/v1/roles`, `PUT /api/v1/roles/{id}`, `GET /api/v1/permissions`, `PUT /api/v1/roles/{id}/permissions`.
- **Source Applications:** `GET /api/v1/source-applications`, `POST /api/v1/source-applications`, `PUT /api/v1/source-applications/{id}`, `PATCH /api/v1/source-applications/{id}/status`, `POST /api/v1/source-applications/{id}/credentials`, `POST /api/v1/source-applications/{id}/revoke-credentials`.
