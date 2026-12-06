"""Database metadata, tenant-scoped repository, and PostgreSQL connectivity tests."""

import os
import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest

from docintel.config.settings import get_settings
from docintel.infrastructure.database import (
    Base,
    check_database_health,
    dispose_engine,
    models,
)
from docintel.infrastructure.database.repositories import TenantScopedRepository


def test_core_tables_registered_in_metadata() -> None:
    expected_tables = {
        "tenants",
        "tenant_storage_configs",
        "watched_folders",
        "workspaces",
        "source_applications",
        "integration_credentials",
        "documents",
        "document_chunks",
        "document_pages",
        "processing_jobs",
        "processing_stage_runs",
        "document_types",
        "extraction_schemas",
        "extraction_results",
        "extraction_field_evidence",
        "validation_issues",
        "audit_events",
        "outbox_events",
        "features",
        "subscription_plans",
        "plan_features",
        "tenant_subscriptions",
        "api_usage_events",
    }
    assert expected_tables.issubset(set(Base.metadata.tables.keys()))


async def test_tenant_scoped_repository_filters_by_tenant_id() -> None:
    mock_session = MagicMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_session.execute = AsyncMock(return_value=mock_result)

    repo = TenantScopedRepository(mock_session, models.Document)
    tenant_id = uuid.uuid4()
    doc_id = uuid.uuid4()
    await repo.get_by_id(tenant_id, doc_id)

    executed_stmt = mock_session.execute.call_args[0][0]
    compiled = str(executed_stmt)
    assert "documents.tenant_id" in compiled
    assert "documents.id" in compiled


@pytest.mark.skipif(
    os.getenv("DOCINTEL_RUN_DB_TESTS") != "1",
    reason="Set DOCINTEL_RUN_DB_TESTS=1 with configured .env PostgreSQL credentials to run live DB test.",
)
async def test_postgres_database_connectivity() -> None:
    """Verify PostgreSQL connectivity using configured DATABASE_URL."""
    try:
        ok, error = await check_database_health(get_settings())
        assert ok is True, f"PostgreSQL connection failed: {error}"
    finally:
        await dispose_engine()
