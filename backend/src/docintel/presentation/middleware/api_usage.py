"""Lightweight API usage telemetry middleware recording ApiUsageEvent rows."""

from __future__ import annotations

import logging
import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from docintel.config.security import decode_access_token
from docintel.config.settings import get_settings
from docintel.infrastructure.database.models.platform import ApiUsageEvent
from docintel.infrastructure.database.session import get_session_factory

_TRACKED_PREFIXES = ("/api/v1/integrations/", "/api/v1/rag/", "/api/v1/search/")
logger = logging.getLogger(__name__)


class ApiUsageMiddleware(BaseHTTPMiddleware):
    """Record tenant API consumption (latency, status, bytes) for tracked endpoints."""

    async def dispatch(self, request: Request, call_next) -> Response:  # type: ignore[override]
        path = request.url.path
        if not any(path.startswith(prefix) for prefix in _TRACKED_PREFIXES):
            return await call_next(request)

        started = time.perf_counter()
        bytes_in = int(request.headers.get("content-length") or 0)
        response = await call_next(request)
        latency_ms = max(0, int((time.perf_counter() - started) * 1000))
        bytes_out = int(response.headers.get("content-length") or 0)

        auth_header = request.headers.get("authorization") or ""
        if auth_header.lower().startswith("bearer "):
            token = auth_header.split(" ", 1)[1].strip()
            try:
                settings = get_settings()
                ctx = decode_access_token(token, settings)
                feature_code = (
                    "api_ingest"
                    if path.startswith("/api/v1/integrations/")
                    else "knowledge_base"
                )
                async with get_session_factory(settings)() as db:
                    db.add(
                        ApiUsageEvent(
                            tenant_id=uuid.UUID(ctx.tenant_id),
                            endpoint=path[:255],
                            method=request.method[:16],
                            feature_code=feature_code,
                            status_code=response.status_code,
                            latency_ms=latency_ms,
                            bytes_in=bytes_in,
                            bytes_out=bytes_out,
                        )
                    )
                    await db.commit()
            except Exception:
                logger.debug("Failed to record API usage telemetry", exc_info=True)
        return response
