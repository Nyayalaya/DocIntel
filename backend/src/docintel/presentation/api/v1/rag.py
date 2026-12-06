"""REST endpoints for BGE-M3 semantic/hybrid search, indexing, and RAG Q&A."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from docintel.application.services.rag.indexing_service import index_document_chunks
from docintel.application.services.rag.rag_service import ask_documents, semantic_search
from docintel.application.services.tenant_policy_service import get_tenant_kb_policy
from docintel.config.security import TenantContext, require_access
from docintel.config.settings import Settings, get_settings
from docintel.domain.exceptions import ValidationDomainError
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
    context: TenantContext = Depends(require_access("document.read", feature="knowledge_base")),
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[list[dict[str, Any]]]:
    trace_id = getattr(request.state, "correlation_id", "-")
    kb_policy = await get_tenant_kb_policy(db, tenant_id=context.tenant_id, settings=settings)
    if not kb_policy["enabled"]:
        raise ValidationDomainError(
            code="KB_DISABLED_FOR_TENANT",
            message="Knowledge Base is disabled for this tenant.",
        )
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
    context: TenantContext = Depends(require_access("document.read", feature="ai_copilot_chat")),
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[dict[str, Any]]:
    trace_id = getattr(request.state, "correlation_id", "-")
    kb_policy = await get_tenant_kb_policy(db, tenant_id=context.tenant_id, settings=settings)
    if not kb_policy["enabled"]:
        raise ValidationDomainError(
            code="KB_DISABLED_FOR_TENANT",
            message="Knowledge Base is disabled for this tenant.",
        )
    result = await ask_documents(
        context=context,
        settings=settings,
        question=body.question,
        top_k=body.top_k or kb_policy["top_k_default"],
        workspace_id=str(body.workspace_id) if body.workspace_id else None,
        document_id=str(body.document_id) if body.document_id else None,
        llm_provider_override=body.llm_provider or kb_policy["llm_provider"],
    )
    return ok(result, trace_id)


@router.post("/rag/documents/{document_id}/reindex", response_model=ApiResponse[dict[str, Any]])
async def reindex_document(
    request: Request,
    document_id: uuid.UUID,
    context: TenantContext = Depends(require_access("document.process", feature="knowledge_base")),
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[dict[str, Any]]:
    trace_id = getattr(request.state, "correlation_id", "-")
    res = await index_document_chunks(
        db, context=context, settings=settings, document_id=document_id
    )
    return ok(res, trace_id)
