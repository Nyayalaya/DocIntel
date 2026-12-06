"""Centralized API v1 router registration."""

from fastapi import APIRouter

from docintel.presentation.api.v1 import (
    auth,
    documents,
    extraction,
    integrations,
    platform,
    rag,
    roles,
    source_applications,
    storage_profiles,
    system,
    tenants,
    users,
    watched_folders,
    workspaces,
)

api_v1_router = APIRouter()
api_v1_router.include_router(system.router)
api_v1_router.include_router(platform.router)
api_v1_router.include_router(auth.router)
api_v1_router.include_router(tenants.router)
api_v1_router.include_router(storage_profiles.router)
api_v1_router.include_router(watched_folders.router)
api_v1_router.include_router(workspaces.router)
api_v1_router.include_router(users.router)
api_v1_router.include_router(roles.router)
api_v1_router.include_router(source_applications.router)
api_v1_router.include_router(documents.ingestion_router, prefix="/documents", tags=["Documents"])
api_v1_router.include_router(documents.query_router, prefix="/documents", tags=["Documents"])
api_v1_router.include_router(extraction.router)
api_v1_router.include_router(integrations.router)
api_v1_router.include_router(rag.router)
