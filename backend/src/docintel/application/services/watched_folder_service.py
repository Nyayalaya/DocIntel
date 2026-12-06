"""Watched-folder auto-ingestion service for scanned documents."""

from __future__ import annotations

import fnmatch
import mimetypes
import shutil
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from docintel.application.services.document_service import process_and_ingest_document
from docintel.application.services.identity_service import record_audit_event
from docintel.config.settings import Settings
from docintel.domain.exceptions import NotFoundError, ValidationDomainError
from docintel.domain.value_objects.tenant_context import TenantContext
from docintel.infrastructure.database.models.tenancy import WatchedFolder


async def list_watched_folders(
    db: AsyncSession, tenant_id: str | uuid.UUID
) -> list[WatchedFolder]:
    tenant_uuid = uuid.UUID(str(tenant_id))
    rows = (
        await db.execute(
            select(WatchedFolder)
            .where(WatchedFolder.tenant_id == tenant_uuid)
            .order_by(WatchedFolder.created_at.desc())
        )
    ).scalars().all()
    return list(rows)


async def create_watched_folder(
    db: AsyncSession,
    *,
    context: TenantContext,
    display_name: str,
    folder_path: str,
    processed_folder_path: str | None = None,
    file_patterns: list[str] | None = None,
    workspace_id: uuid.UUID | None = None,
    source_application_id: uuid.UUID | None = None,
    document_type_hint: str | None = None,
    schema_id: uuid.UUID | None = None,
    callback_url: str | None = None,
    platform_code: str | None = None,
    poll_interval_seconds: int = 15,
    correlation_id: str = "-",
) -> WatchedFolder:
    if not folder_path.strip():
        raise ValidationDomainError(
            code="INVALID_FOLDER_PATH", message="Watched folder path is required."
        )
    tenant_uuid = uuid.UUID(context.tenant_id)
    row = WatchedFolder(
        tenant_id=tenant_uuid,
        workspace_id=workspace_id
        or (uuid.UUID(context.workspace_id) if context.workspace_id else None),
        source_application_id=source_application_id
        or (
            uuid.UUID(context.source_application_id)
            if context.source_application_id
            else None
        ),
        display_name=display_name.strip(),
        folder_path=folder_path.strip(),
        processed_folder_path=processed_folder_path.strip() if processed_folder_path else None,
        file_patterns=file_patterns or ["*.pdf", "*.png", "*.jpg", "*.jpeg", "*.tiff"],
        document_type_hint=document_type_hint,
        schema_id=schema_id,
        callback_url=callback_url,
        platform_code=platform_code,
        poll_interval_seconds=max(5, poll_interval_seconds),
        created_by=context.actor_uuid,
        updated_by=context.actor_uuid,
    )
    db.add(row)
    await db.flush()
    await record_audit_event(
        db,
        tenant_id=tenant_uuid,
        actor=context.subject,
        resource_type="watched_folder",
        resource_id=str(row.id),
        action="watched_folder_created",
        correlation_id=correlation_id,
        details={"folder_path": row.folder_path},
    )
    await db.commit()
    await db.refresh(row)
    return row


async def delete_watched_folder(
    db: AsyncSession,
    *,
    context: TenantContext,
    folder_id: uuid.UUID,
    correlation_id: str = "-",
) -> None:
    tenant_uuid = uuid.UUID(context.tenant_id)
    row = (
        await db.execute(
            select(WatchedFolder).where(
                WatchedFolder.id == folder_id, WatchedFolder.tenant_id == tenant_uuid
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise NotFoundError(code="WATCHED_FOLDER_NOT_FOUND", message="Watched folder not found.")
    await db.delete(row)
    await record_audit_event(
        db,
        tenant_id=tenant_uuid,
        actor=context.subject,
        resource_type="watched_folder",
        resource_id=str(folder_id),
        action="watched_folder_deleted",
        correlation_id=correlation_id,
    )
    await db.commit()


async def scan_watched_folder_once(
    db: AsyncSession,
    *,
    folder: WatchedFolder,
    settings: Settings,
) -> dict[str, Any]:
    """Scan a tenant's watched folder for new files, ingest once, and archive."""
    root = Path(folder.folder_path)
    if not root.is_dir():
        folder.last_polled_at_utc = datetime.now(UTC)
        folder.last_error = f"Folder does not exist: {folder.folder_path}"
        await db.commit()
        return {"folder_id": str(folder.id), "ingested": 0, "error": folder.last_error}

    archive_dir = (
        Path(folder.processed_folder_path)
        if folder.processed_folder_path
        else root / "_processed"
    )
    archive_dir.mkdir(parents=True, exist_ok=True)

    patterns = list(folder.file_patterns or ["*.pdf"])
    ctx = TenantContext(
        subject="watched_folder_profiler",
        tenant_id=str(folder.tenant_id),
        workspace_id=str(folder.workspace_id) if folder.workspace_id else None,
        source_application_id=str(folder.source_application_id)
        if folder.source_application_id
        else None,
        roles=["worker"],
        permissions=["document.upload", "document.process"],
    )

    ingested_ids: list[str] = []
    dedup_count = 0
    for entry in sorted(root.iterdir()):
        if not entry.is_file():
            continue
        if not any(fnmatch.fnmatch(entry.name.lower(), p.lower()) for p in patterns):
            continue

        data = entry.read_bytes()
        guessed_type, _ = mimetypes.guess_type(entry.name)
        res = await process_and_ingest_document(
            db,
            context=ctx,
            settings=settings,
            filename=entry.name,
            content_type=guessed_type or "application/octet-stream",
            data=data,
            document_type_hint=folder.document_type_hint,
            external_document_id=entry.stem,
            schema_id=folder.schema_id,
            callback_url=folder.callback_url,
            platform_code=folder.platform_code,
            run_idp=True,
            async_mode=False,
            correlation_id=f"wf-{uuid.uuid4().hex[:10]}",
        )
        ingested_ids.append(str(res.get("document_id")))
        if res.get("deduplicated"):
            dedup_count += 1
        target = archive_dir / entry.name
        if target.exists():
            target = archive_dir / f"{entry.stem}_{uuid.uuid4().hex[:6]}{entry.suffix}"
        shutil.move(str(entry), str(target))

    folder.last_polled_at_utc = datetime.now(UTC)
    folder.last_error = None
    await db.commit()
    return {
        "folder_id": str(folder.id),
        "ingested": len(ingested_ids),
        "deduplicated": dedup_count,
        "document_ids": ingested_ids,
    }


async def scan_all_active_watched_folders(
    session_factory: async_sessionmaker[AsyncSession], settings: Settings
) -> int:
    """Poll all active watched folders across tenants."""
    processed = 0
    async with session_factory() as db:
        folders = (
            await db.execute(select(WatchedFolder).where(WatchedFolder.is_active.is_(True)))
        ).scalars().all()
        for folder in folders:
            res = await scan_watched_folder_once(db, folder=folder, settings=settings)
            processed += int(res.get("ingested") or 0)
    return processed
