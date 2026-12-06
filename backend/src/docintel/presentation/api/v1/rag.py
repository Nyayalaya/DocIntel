"""REST endpoints for BGE-M3 semantic/hybrid search, indexing, and RAG Q&A."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from docintel.application.services.rag.indexing_service import index_document_chunks
from docintel.application.services.rag.rag_service import ask_documents, semantic_search
from docintel.config.security import TenantContext, require_permissions
from docintel.config.settings import Settings, get_settings
from docintel.infrastructure.database.session import get_db_session
from docintel.presentation.api.schemas import ApiResponse, ok

router = APIRouter(tags=["Semantic Search & RAG"])


class SemanticSearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=1000)
    top_k: int = Field(default=8, ge=1, le=30)
    workspace_id: uuid.UUID | None = None
    document_id: uuid.UUID | None = None


class RagAskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=2000)
    top_k: int = Field(default=6, ge=1, le=20)
    workspace_id: uuid.UUID | None = None
    document_id: uuid.UUID | None = None
    llm_provider: str | None = None


@router.post("/search/semantic", response_model=ApiResponse[list[dict[str, Any]]])
async def search_semantic(
    request: Request,
    body: SemanticSearchRequest,
    context: TenantContext = Depends(require_permissions("document.read")),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[list[dict[str, Any]]]:
    trace_id = getattr(request.state, "correlation_id", "-")
    hits = await semantic_search(
        context=context,
        settings=settings,
        query=body.query,
        top_k=body.top_k,
        workspace_id=str(body.workspace_id) if body.workspace_id else None,
        document_id=str(body.document_id) if body.document_id else None,
    )
    return ok(hits, trace_id)


@router.post("/rag/ask", response_model=ApiResponse[dict[str, Any]])
async def rag_ask(
    request: Request,
    body: RagAskRequest,
    context: TenantContext = Depends(require_permissions("document.read")),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[dict[str, Any]]:
    trace_id = getattr(request.state, "correlation_id", "-")
    result = await ask_documents(
        context=context,
        settings=settings,
        question=body.question,
        top_k=body.top_k,
        workspace_id=str(body.workspace_id) if body.workspace_id else None,
        document_id=str(body.document_id) if body.document_id else None,
        llm_provider_override=body.llm_provider,
    )
    return ok(result, trace_id)


@router.post("/rag/documents/{document_id}/reindex", response_model=ApiResponse[dict[str, Any]])
async def reindex_document(
    request: Request,
    document_id: uuid.UUID,
    context: TenantContext = Depends(require_permissions("document.process")),
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[dict[str, Any]]:
    trace_id = getattr(request.state, "correlation_id", "-")
    res = await index_document_chunks(
        db, context=context, settings=settings, document_id=document_id
    )
    return ok(res, trace_id)
