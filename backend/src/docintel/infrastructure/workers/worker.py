"""Standalone horizontal worker loop consuming PostgreSQL SKIP LOCKED outbox_events."""

from __future__ import annotations

import asyncio
import logging
import socket
import uuid

from docintel.config.settings import Settings, get_settings
from docintel.infrastructure.adapters.postgres_job_queue import PostgresBackgroundJobQueue
from docintel.infrastructure.database.session import get_session_factory

logger = logging.getLogger(__name__)


async def process_outbox_batch(
    queue: PostgresBackgroundJobQueue,
    *,
    worker_id: str,
    settings: Settings,
    batch_size: int = 5,
) -> int:
    """Claim and process up to batch_size outbox events; returns count processed."""
    events = await queue.claim_next_batch(worker_id=worker_id, batch_size=batch_size)
    for ev in events:
        event_id = ev["id"]
        try:
            if ev["event_type"] == "rag.reindex_document":
                from docintel.application.services.rag.indexing_service import (
                    index_document_chunks,
                )
                from docintel.domain.value_objects.tenant_context import TenantContext

                payload = ev["payload"]
                ctx = TenantContext(
                    subject=str(payload.get("subject") or "worker"),
                    tenant_id=ev["tenant_id"],
                    workspace_id=payload.get("workspace_id"),
                    roles=["worker"],
                    permissions=["document.process"],
                )
                async with get_session_factory(settings)() as db:
                    await index_document_chunks(
                        db,
                        context=ctx,
                        settings=settings,
                        document_id=uuid.UUID(str(payload["document_id"])),
                    )
            await queue.mark_completed(event_id)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Worker %s failed event %s: %s", worker_id, event_id, exc)
            await queue.mark_failed(
                event_id,
                str(exc),
                attempts=ev["attempts"],
                max_attempts=ev["max_attempts"],
            )
    return len(events)


async def run_worker_loop(poll_interval_seconds: float = 2.0) -> None:
    """Run continuous worker polling loop for horizontally scaled worker pods."""
    settings = get_settings()
    worker_id = f"{socket.gethostname()}-{uuid.uuid4().hex[:8]}"
    queue = PostgresBackgroundJobQueue(get_session_factory(settings))
    logger.info("DocIntel™ worker started: %s", worker_id)
    while True:
        processed = await process_outbox_batch(queue, worker_id=worker_id, settings=settings)
        try:
            from docintel.application.services.watched_folder_service import (
                scan_all_active_watched_folders,
            )

            processed += await scan_all_active_watched_folders(
                get_session_factory(settings), settings
            )
        except Exception as wf_exc:  # noqa: BLE001
            logger.warning("Watched folder scan cycle failed: %s", wf_exc)
        if processed == 0:
            await asyncio.sleep(poll_interval_seconds)


if __name__ == "__main__":
    asyncio.run(run_worker_loop())
