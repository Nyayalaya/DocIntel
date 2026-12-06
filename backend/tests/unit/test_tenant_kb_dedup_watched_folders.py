"""Unit tests for per-tenant KB config, SHA-256 zero-AI deduplication, and watched folders."""

from __future__ import annotations

import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from docintel.application.services.documents.ingest_service import process_and_ingest_document
from docintel.application.services.tenant_policy_service import (
    get_tenant_features,
    get_tenant_kb_policy,
    update_tenant_features,
    update_tenant_kb_policy,
)
from docintel.application.services.watched_folder_service import scan_watched_folder_once
from docintel.config.settings import Settings
from docintel.domain.value_objects.tenant_context import TenantContext
from docintel.infrastructure.database.models.tenancy import WatchedFolder


async def test_tenant_kb_policy_read_and_update() -> None:
    tenant_id = uuid.uuid4()
    tenant = SimpleNamespace(
        id=tenant_id,
        settings_json={"knowledge_base": {"enabled": False, "llm_provider": "ollama"}},
        updated_by=None,
    )
    res_mock = MagicMock()
    res_mock.scalar_one_or_none.return_value = tenant
    db = MagicMock()
    db.execute = AsyncMock(return_value=res_mock)
    db.commit = AsyncMock()

    settings = Settings(app_env="test", rag_enabled=True, llm_provider="gemini")
    policy = await get_tenant_kb_policy(db, tenant_id=tenant_id, settings=settings)
    assert policy["enabled"] is False
    assert policy["llm_provider"] == "ollama"

    ctx = TenantContext(
        subject="admin@pcbl.com",
        tenant_id=str(tenant_id),
        roles=["tenant_admin"],
        permissions=["settings.manage"],
    )
    with patch(
        "docintel.application.services.tenant_policy_service.record_audit_event",
        new=AsyncMock(),
    ):
        updated = await update_tenant_kb_policy(
            db,
            context=ctx,
            settings=settings,
            enabled=True,
            auto_index_on_ingest=True,
            llm_provider="gemini",
            top_k_default=8,
            correlation_id="t1",
        )
    assert updated["enabled"] is True
    assert updated["top_k_default"] == 8
    assert tenant.settings_json["knowledge_base"]["enabled"] is True


async def test_sha256_deduplication_returns_saved_json_with_zero_ai() -> None:
    tenant_id = uuid.uuid4()
    doc_id = uuid.uuid4()
    job_id = uuid.uuid4()

    existing_doc = SimpleNamespace(
        id=doc_id,
        external_document_id="MES-001",
        status="processed",
        data_exposed_status="ready",
    )
    existing_ext = SimpleNamespace(result_json={"invoice_no": "INV-99", "total": 1200})
    existing_job = SimpleNamespace(id=job_id, status="completed")

    r_doc = MagicMock()
    r_doc.scalars.return_value.first.return_value = existing_doc
    r_ext = MagicMock()
    r_ext.scalars.return_value.first.return_value = existing_ext
    r_job = MagicMock()
    r_job.scalars.return_value.first.return_value = existing_job

    db = MagicMock()
    db.execute = AsyncMock(side_effect=[r_doc, r_ext, r_job])

    ctx = TenantContext(
        subject="mes@pcbl.com",
        tenant_id=str(tenant_id),
        roles=["integration"],
        permissions=["document.upload"],
    )
    res = await process_and_ingest_document(
        db,
        context=ctx,
        settings=Settings(app_env="test"),
        filename="scan.pdf",
        content_type="application/pdf",
        data=b"%PDF-1.4\nsame-bytes",
        correlation_id="c1",
    )
    assert res["deduplicated"] is True
    assert res["document_id"] == str(doc_id)
    assert res["idp_data"] == {"invoice_no": "INV-99", "total": 1200}


async def test_watched_folder_scan_ingests_and_archives_files(tmp_path: Path) -> None:
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    sample = inbox / "inv_100.pdf"
    sample.write_bytes(b"%PDF-1.4\ninvoice")

    folder = WatchedFolder(
        id=uuid.uuid4(),
        tenant_id=uuid.uuid4(),
        display_name="PCBL Scanner",
        folder_path=str(inbox),
        file_patterns=["*.pdf"],
        document_type_hint="purchase_invoice",
        platform_code="mes",
    )
    db = MagicMock()
    db.commit = AsyncMock()

    with patch(
        "docintel.application.services.watched_folder_service.process_and_ingest_document",
        new=AsyncMock(return_value={"document_id": str(uuid.uuid4()), "deduplicated": False}),
    ):
        summary = await scan_watched_folder_once(db, folder=folder, settings=Settings(app_env="test"))

    assert summary["ingested"] == 1
    assert not sample.exists()
    assert (inbox / "_processed" / "inv_100.pdf").is_file()


async def test_tenant_feature_flags_matrix_read_and_update() -> None:
    tenant_id = uuid.uuid4()
    tenant = SimpleNamespace(
        id=tenant_id,
        settings_json={"features": {"knowledge_base": True, "watched_folders": True}},
        updated_by=None,
    )
    res_mock = MagicMock()
    res_mock.scalar_one_or_none.return_value = tenant
    db = MagicMock()
    db.execute = AsyncMock(return_value=res_mock)
    db.commit = AsyncMock()

    flags = await get_tenant_features(db, tenant_id=tenant_id)
    by_key = {f["key"]: f for f in flags}
    assert by_key["knowledge_base"]["enabled"] is True
    assert by_key["watched_folders"]["enabled"] is True
    assert by_key["portal_upload"]["enabled"] is True

    ctx = TenantContext(
        subject="admin@docintel.local",
        tenant_id=str(tenant_id),
        roles=["platform_admin"],
        permissions=["*"],
    )
    with patch(
        "docintel.application.services.tenant_policy_service.record_audit_event",
        new=AsyncMock(),
    ):
        updated = await update_tenant_features(
            db,
            context=ctx,
            tenant_id=tenant_id,
            features={"knowledge_base": False, "ai_copilot_chat": False},
            correlation_id="f1",
        )
    updated_by_key = {f["key"]: f for f in updated}
    assert updated_by_key["knowledge_base"]["enabled"] is False
    assert updated_by_key["ai_copilot_chat"]["enabled"] is False
