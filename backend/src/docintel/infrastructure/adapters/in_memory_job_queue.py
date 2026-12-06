"""In-memory implementation of IBackgroundJobQueue for local development and tests."""

import uuid
from typing import Any

from docintel.domain.interfaces.background_job_queue import IBackgroundJobQueue


class InMemoryBackgroundJobQueue(IBackgroundJobQueue):
    """Lightweight in-memory job queue adapter."""

    def __init__(self) -> None:
        self.jobs: list[dict[str, Any]] = []

    async def enqueue(self, job_type: str, payload: dict[str, Any]) -> str:
        job_id = str(uuid.uuid4())
        self.jobs.append({"job_id": job_id, "job_type": job_type, "payload": payload})
        return job_id
