"""PostgreSQL pgvector + tsvector hybrid implementation of IVectorStore."""

from __future__ import annotations

import json
import uuid
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from docintel.domain.interfaces.vector_store import IVectorStore


def _vector_literal(vec: list[float]) -> str:
    return "[" + ",".join(f"{float(v):.8f}" for v in vec) + "]"


class PgVectorStore(IVectorStore):
    """Tenant-isolated pgvector HNSW + PostgreSQL tsvector RRF hybrid store."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def upsert_chunks(self, tenant_id: str, chunks: list[dict[str, Any]]) -> None:
        if not chunks:
            return
        tenant_uuid = uuid.UUID(str(tenant_id))
        async with self._session_factory() as db:
            for chunk in chunks:
                chunk_id = uuid.UUID(str(chunk["id"])) if chunk.get("id") else uuid.uuid4()
                doc_id = uuid.UUID(str(chunk["document_id"]))
                ws_id = uuid.UUID(str(chunk["workspace_id"])) if chunk.get("workspace_id") else None
                vec_lit = _vector_literal(chunk["embedding"])
                await db.execute(
                    text(
                        """
                        INSERT INTO document_chunks (
                            id, tenant_id, workspace_id, document_id, page_number,
                            chunk_index, section_title, chunk_type, content_text,
                            content_hash, token_count, bbox_json, metadata_json,
                            embedding_model, embedding_dim, embedding
                        ) VALUES (
                            :id, :tenant_id, :workspace_id, :document_id, :page_number,
                            :chunk_index, :section_title, :chunk_type, :content_text,
                            :content_hash, :token_count, CAST(:bbox_json AS jsonb),
                            CAST(:metadata_json AS jsonb), :embedding_model, :embedding_dim,
                            CAST(:embedding AS vector)
                        )
                        ON CONFLICT (id) DO UPDATE SET
                            content_text = EXCLUDED.content_text,
                            content_hash = EXCLUDED.content_hash,
                            embedding = EXCLUDED.embedding,
                            embedding_model = EXCLUDED.embedding_model,
                            metadata_json = EXCLUDED.metadata_json
                        """
                    ),
                    {
                        "id": str(chunk_id),
                        "tenant_id": str(tenant_uuid),
                        "workspace_id": str(ws_id) if ws_id else None,
                        "document_id": str(doc_id),
                        "page_number": int(chunk.get("page_number", 1)),
                        "chunk_index": int(chunk.get("chunk_index", 0)),
                        "section_title": chunk.get("section_title"),
                        "chunk_type": str(chunk.get("chunk_type") or "text"),
                        "content_text": str(chunk.get("content_text") or ""),
                        "content_hash": str(chunk.get("content_hash") or ""),
                        "token_count": int(chunk.get("token_count", 0)),
                        "bbox_json": json.dumps(chunk.get("bbox_json"))
                        if chunk.get("bbox_json") is not None
                        else None,
                        "metadata_json": json.dumps(chunk.get("metadata") or {}),
                        "embedding_model": str(chunk.get("embedding_model") or "BAAI/bge-m3"),
                        "embedding_dim": int(chunk.get("embedding_dim") or len(chunk["embedding"])),
                        "embedding": vec_lit,
                    },
                )
            await db.commit()

    async def delete_by_document(self, tenant_id: str, document_id: str) -> None:
        async with self._session_factory() as db:
            await db.execute(
                text(
                    "DELETE FROM document_chunks "
                    "WHERE tenant_id = CAST(:tenant_id AS uuid) "
                    "AND document_id = CAST(:document_id AS uuid)"
                ),
                {"tenant_id": str(tenant_id), "document_id": str(document_id)},
            )
            await db.commit()

    async def query_similar(
        self,
        tenant_id: str,
        query_vector: list[float],
        top_k: int = 5,
        filters: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        vec_lit = _vector_literal(query_vector)
        where_clauses = ["tenant_id = CAST(:tenant_id AS uuid)", "embedding IS NOT NULL"]
        params: dict[str, Any] = {
            "tenant_id": str(tenant_id),
            "query_vec": vec_lit,
            "top_k": max(1, min(top_k, 50)),
        }
        if filters:
            if filters.get("workspace_id"):
                where_clauses.append("workspace_id = CAST(:workspace_id AS uuid)")
                params["workspace_id"] = str(filters["workspace_id"])
            if filters.get("document_id"):
                where_clauses.append("document_id = CAST(:document_id AS uuid)")
                params["document_id"] = str(filters["document_id"])

        where_sql = " AND ".join(where_clauses)
        sql = text(
            f"""
            SELECT id, document_id, workspace_id, page_number, chunk_index,
                   section_title, chunk_type, content_text, bbox_json, metadata_json,
                   1 - (embedding <=> CAST(:query_vec AS vector)) AS score
            FROM document_chunks
            WHERE {where_sql}
            ORDER BY embedding <=> CAST(:query_vec AS vector)
            LIMIT :top_k
            """
        )
        async with self._session_factory() as db:
            rows = (await db.execute(sql, params)).mappings().all()
        return [
            {
                "id": str(r["id"]),
                "document_id": str(r["document_id"]),
                "workspace_id": str(r["workspace_id"]) if r["workspace_id"] else None,
                "page_number": r["page_number"],
                "chunk_index": r["chunk_index"],
                "section_title": r["section_title"],
                "chunk_type": r["chunk_type"],
                "content_text": r["content_text"],
                "bbox_json": r["bbox_json"],
                "metadata": r["metadata_json"] or {},
                "score": float(r["score"] or 0.0),
            }
            for r in rows
        ]

    async def query_hybrid(
        self,
        tenant_id: str,
        query_text: str,
        query_vector: list[float],
        top_k: int = 5,
        filters: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        """Execute dense pgvector + sparse tsvector search fused via Reciprocal Rank Fusion (RRF)."""
        vec_lit = _vector_literal(query_vector)
        where_clauses = ["tenant_id = CAST(:tenant_id AS uuid)"]
        params: dict[str, Any] = {
            "tenant_id": str(tenant_id),
            "query_vec": vec_lit,
            "query_text": query_text.strip(),
            "top_k": max(1, min(top_k, 50)),
            "candidate_k": max(20, top_k * 4),
        }
        if filters:
            if filters.get("workspace_id"):
                where_clauses.append("workspace_id = CAST(:workspace_id AS uuid)")
                params["workspace_id"] = str(filters["workspace_id"])
            if filters.get("document_id"):
                where_clauses.append("document_id = CAST(:document_id AS uuid)")
                params["document_id"] = str(filters["document_id"])

        where_sql = " AND ".join(where_clauses)
        sql = text(
            f"""
            WITH vec_hits AS (
                SELECT id, ROW_NUMBER() OVER (ORDER BY embedding <=> CAST(:query_vec AS vector)) AS r_vec
                FROM document_chunks
                WHERE {where_sql} AND embedding IS NOT NULL
                LIMIT :candidate_k
            ),
            fts_hits AS (
                SELECT id, ROW_NUMBER() OVER (
                    ORDER BY ts_rank_cd(search_tsv, plainto_tsquery('simple', :query_text)) DESC
                ) AS r_fts
                FROM document_chunks
                WHERE {where_sql}
                  AND :query_text <> ''
                  AND search_tsv @@ plainto_tsquery('simple', :query_text)
                LIMIT :candidate_k
            ),
            fused AS (
                SELECT COALESCE(v.id, f.id) AS id,
                       COALESCE(1.0 / (60 + v.r_vec), 0.0) + COALESCE(1.0 / (60 + f.r_fts), 0.0) AS rrf_score
                FROM vec_hits v
                FULL OUTER JOIN fts_hits f ON v.id = f.id
            )
            SELECT c.id, c.document_id, c.workspace_id, c.page_number, c.chunk_index,
                   c.section_title, c.chunk_type, c.content_text, c.bbox_json, c.metadata_json,
                   fused.rrf_score AS score
            FROM fused
            JOIN document_chunks c ON c.id = fused.id
            ORDER BY fused.rrf_score DESC
            LIMIT :top_k
            """
        )
        async with self._session_factory() as db:
            rows = (await db.execute(sql, params)).mappings().all()
        return [
            {
                "id": str(r["id"]),
                "document_id": str(r["document_id"]),
                "workspace_id": str(r["workspace_id"]) if r["workspace_id"] else None,
                "page_number": r["page_number"],
                "chunk_index": r["chunk_index"],
                "section_title": r["section_title"],
                "chunk_type": r["chunk_type"],
                "content_text": r["content_text"],
                "bbox_json": r["bbox_json"],
                "metadata": r["metadata_json"] or {},
                "score": float(r["score"] or 0.0),
            }
            for r in rows
        ]
