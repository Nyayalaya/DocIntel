"""Document chunking and BGE-M3 vector indexing service."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from docintel.application.services.rag.chunker import StructureAwareChunker
from docintel.config.settings import Settings
from docintel.domain.exceptions import NotFoundError, ProviderError
from docintel.domain.value_objects.tenant_context import TenantContext
from docintel.infrastructure.database.models.documents import Document, DocumentPage
from docintel.infrastructure.di import get_embedding_provider, get_vector_store


async def index_document_chunks(
    db: AsyncSession,
    *,
    context: TenantContext,
    settings: Settings,
    document_id: uuid.UUID,
) -> dict[str, Any]:
    """Chunk normalized pages, generate BGE-M3 embeddings, and upsert into IVectorStore."""
    tenant_uuid = uuid.UUID(context.tenant_id)
    doc = (
        await db.execute(
            select(Document).where(Document.id == document_id, Document.tenant_id == tenant_uuid)
        )
    ).scalar_one_or_none()
    if doc is None:
        raise NotFoundError(code="DOCUMENT_NOT_FOUND", message="Document not found.")

    embedder = get_embedding_provider(settings)
    if embedder is None:
        raise ProviderError(
            code="EMBEDDING_NOT_CONFIGURED",
            message="Embedding provider is not configured (set EMBEDDING_PROVIDER=bge_m3 or local_hash).",
        )

    pages = (
        await db.execute(
            select(DocumentPage)
            .where(DocumentPage.document_id == doc.id, DocumentPage.tenant_id == tenant_uuid)
            .order_by(DocumentPage.page_number.asc())
        )
    ).scalars().all()

    pages_payload = [
        {
            "page_number": p.page_number,
            "text": (p.extraction_result or {}).get("text", ""),
            "tables": (p.extraction_result or {}).get("tables", []),
            "layout": (p.extraction_result or {}).get("layout") or {},
        }
        for p in pages
    ]

    chunker = StructureAwareChunker()
    drafts = chunker.chunk_pages(
        pages_payload,
        metadata={
            "file_name": doc.original_file_name,
            "document_type": doc.detected_document_type or doc.document_type_hint,
        },
    )
    if not drafts:
        return {"document_id": str(doc.id), "chunks_indexed": 0, "model": embedder.model_name}

    vectors = await embedder.embed_texts([c["content_text"] for c in drafts])
    enriched_chunks: list[dict[str, Any]] = []
    for draft, vec in zip(drafts, vectors, strict=True):
        enriched_chunks.append(
            {
                "id": str(uuid.uuid4()),
                "tenant_id": str(tenant_uuid),
                "workspace_id": str(doc.workspace_id) if doc.workspace_id else None,
                "document_id": str(doc.id),
                "embedding": vec,
                "embedding_model": embedder.model_name,
                "embedding_dim": embedder.dimensions,
                **draft,
            }
        )

    vector_store = get_vector_store(settings)
    await vector_store.delete_by_document(str(tenant_uuid), str(doc.id))
    await vector_store.upsert_chunks(str(tenant_uuid), enriched_chunks)

    return {
        "document_id": str(doc.id),
        "chunks_indexed": len(enriched_chunks),
        "model": embedder.model_name,
        "dimensions": embedder.dimensions,
    }
