# AGENTS.md — DocIntel™ Coding Agent Instructions

This repository implements **DocIntel™ — Intelligent Document Processing and Understanding Platform**.

## Mandatory Reading
Before modifying code, read [`docs/Agents.md`](docs/Agents.md) and the architecture specifications in `docs/`:
- [`docs/PRO.md`](docs/PRO.md)
- [`docs/Architecture.md`](docs/Architecture.md)
- [`docs/Database.md`](docs/Database.md)
- [`docs/API.md`](docs/API.md)
- [`docs/Authentication & Security.md`](docs/Authentication%20%26%20Security.md)
- [`docs/Integration.md`](docs/Integration.md)

## Non-Negotiable Rules
1. Keep the core platform generic and industry-independent. Never hardcode NexMed, healthcare, judiciary, water, or factory business logic into `docintel.core`, `docintel.modules`, or `docintel.infrastructure.database.models`.
2. Keep external providers (storage, PDF, OCR, layout, table, classifier, LLM, embeddings, vector store, queue, connectors) behind interfaces in `docintel.core.interfaces`.
3. Never trust `tenant_id` from an untrusted request body; derive tenant, workspace, and source application context from authenticated claims.
4. Keep `backend/` and `frontend/docintel-web/` independently buildable and testable, communicating only through versioned REST APIs (`/api/v1`).
5. Run tests and report actual observed results before claiming completion.
6. Whenever a new Python library is added to `backend/`, record its pinned version in `backend/requirements.txt` (and `backend/pyproject.toml`).
