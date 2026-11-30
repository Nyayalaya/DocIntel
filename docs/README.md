# DocIntel™

**Intelligent Document Processing and Understanding Platform**

One Document Intelligence Platform. Any Industry. Any Application.

## What is DocIntel™?
DocIntel™ is a generic, API-first platform that ingests documents, detects their format, extracts text, tables and layout, classifies and understands content using configurable schemas and AI, optionally retrieves authorized knowledge through RAG, validates results and returns structured information to enterprise applications.

## Industry examples
- Healthcare and pharmaceuticals
- Water and utilities
- Judiciary and legal
- Smart manufacturing and factories
- Other document-driven industries

## UI independence
DocIntel™ does not require every customer to use its own UI:
- NexMed can upload medical purchase invoices through its existing Angular application.
- A MES can upload production logbooks and inspection documents through its own UI.
- A judiciary application can submit petitions, affidavits, court orders and judgments through its own interface.
- A water application can submit water-quality reports and inspection documents through its own interface.

DocIntel™ processes the documents through APIs and returns structured results. An optional standalone DocIntel™ Angular portal can support administration, monitoring, knowledge management and review.

## Core capabilities
- Document intake and secure storage
- Born-digital PDF, scanned PDF, image and mixed PDF processing
- Replaceable OCR, layout and table extraction
- Document classification
- Schema-driven LLM extraction
- Optional RAG and knowledge retrieval
- Configurable validation rules
- Human review and exception workflow
- Audit and provenance
- REST APIs, webhooks, SDKs and connectors
- Multi-tenancy and observability

## Technology direction
- Python + FastAPI
- PostgreSQL + SQLAlchemy + Alembic
- Pydantic
- PyMuPDF and pdfplumber
- OpenCV
- Replaceable OCR provider (e.g., PaddleOCR)
- Replaceable LLM and embedding providers
- Background workers
- Optional pgvector for RAG when enabled
- Optional object storage and lightweight queue
- Optional standalone Angular UI

Exact versions and providers must be selected and pinned after compatibility testing.

## System ownership
DocIntel™ is not the system of record for ERP, MES, legal case, laboratory or utility transactions. The consuming application remains responsible for its business masters, permissions and final transaction posting.

## Documentation
Start with [`INDEX.md`](INDEX.md), or read [`PRO.md`](PRO.md), [`DESIGN.md`](DESIGN.md), [`Architecture.md`](Architecture.md), [`Database.md`](Database.md), [`API.md`](API.md), [`Agents.md`](Agents.md), [`Integration.md`](Integration.md) and [`Authentication & Security.md`](Authentication%20%26%20Security.md).

## Development sequence
Foundation → intake → PDF/OCR → tables/layout → common result → classification/schema → LLM extraction → validation/workflow → integrations → optional RAG → industry packs → optional Angular UI → production hardening.
