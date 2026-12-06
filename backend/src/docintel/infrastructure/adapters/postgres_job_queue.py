"""PostgreSQL FOR UPDATE SKIP LOCKED implementation of IBackgroundJobQueue."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from docintel.domain.interfaces.background_job_queue import IBackgroundJobQueue
from docintel.infrastructure.database.models.audit import OutboxEvent


class PostgresBackgroundJobQueue(IBackgroundJobQueue):
    """Horizontally scalable job queue backed by PostgreSQL SKIP LOCKED outbox_events."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def enqueue(self, job_type: str, payload: dict[str, Any]) -> str:
        tenant_raw = payload.get("tenant_id") or str(uuid.UUID(int=0))
        event = OutboxEvent(
            tenant_id=uuid.UUID(str(tenant_raw)),
            event_type=job_type,
            payload_json=payload,
            status="pending",
        )
        async with self._session_factory() as db:
            db.add(event)
            await db.commit()
            return str(event.id)

    async def claim_next_batch(
        self, *, worker_id: str, batch_size: int = 5
    ) -> list[dict[str, Any]]:
        """Atomically claim pending events using FOR UPDATE SKIP LOCKED."""
        sql = text(
            """
            WITH next_jobs AS (
                SELECT id
                FROM outbox_events
                WHERE status = 'pending'
                  AND available_at_utc <= now()
                ORDER BY available_at_utc ASC, created_at ASC
                FOR UPDATE SKIP LOCKED
                LIMIT :batch_size
            )
            UPDATE outbox_events o
            SET status = 'processing',
                attempts = o.attempts + 1,
                locked_at_utc = now(),
                locked_by = :worker_id
            FROM next_jobs
            WHERE o.id = next_jobs.id
            RETURNING o.id, o.tenant_id, o.event_type, o.payload_json, o.attempts, o.max_attempts
            """
        )
        async with self._session_factory() as db:
            rows = (
                await db.execute(sql, {"worker_id": worker_id, "batch_size": batch_size})
            ).mappings().all()
            await db.commit()
        return [
            {
                "id": str(r["id"]),
                "tenant_id": str(r["tenant_id"]),
                "event_type": r["event_type"],
                "payload": r["payload_json"]
                if isinstance(r["payload_json"], dict)
                else json.loads(r["payload_json"]),
                "attempts": int(r["attempts"]),
                "max_attempts": int(r["max_attempts"]),
            }
            for r in rows
        ]

    async def mark_completed(self, event_id: str) -> None:
        async with self._session_factory() as db:
            await db.execute(
                text(
                    "UPDATE outbox_events SET status = 'completed', completed_at_utc = now() "
                    "WHERE id = CAST(:id AS uuid)"
                ),
                {"id": event_id},
            )
            await db.commit()

    async def mark_failed(
        self, event_id: str, error_message: str, *, attempts: int, max_attempts: int
    ) -> None:
        is_dead = attempts >= max_attempts
        next_status = "dead_letter" if is_dead else "pending"
        backoff_sec = min(300, 5 * (2 ** max(0, attempts - 1)))
        next_available = datetime.now(UTC) + timedelta(seconds=backoff_sec)
        async with self._session_factory() as db:
            await db.execute(
                text(
                    "UPDATE outbox_events SET status = :status, last_error = :err, "
                    "available_at_utc = :avail, locked_at_utc = NULL, locked_by = NULL "
                    "WHERE id = CAST(:id AS uuid)"
                ),
                {
                    "id": event_id,
                    "status": next_status,
                    "err": error_message[:1000],
                    "avail": next_available,
                },
            )
            await db.commit()
