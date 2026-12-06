"""Liveness and readiness endpoints."""

from fastapi import APIRouter, Depends, Request, Response, status
from pydantic import BaseModel

from docintel.presentation.api.schemas import ApiResponse, ok
from docintel.config.settings import Settings, get_settings
from docintel.infrastructure.database.session import check_database_health

router = APIRouter(tags=["Health"])


class HealthPayload(BaseModel):
    status: str
    service: str
    version: str
    environment: str
    checks: dict[str, str]


@router.get("/health/live", response_model=ApiResponse[HealthPayload])
async def liveness(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> ApiResponse[HealthPayload]:
    """Basic process liveness probe."""
    trace_id = getattr(request.state, "correlation_id", "-")
    return ok(
        HealthPayload(
            status="alive",
            service=settings.app_name,
            version=settings.app_version,
            environment=settings.app_env,
            checks={"api": "ok"},
        ),
        trace_id,
    )


@router.get("/health/ready", response_model=ApiResponse[HealthPayload])
async def readiness(
    request: Request,
    response: Response,
    settings: Settings = Depends(get_settings),
) -> ApiResponse[HealthPayload]:
    """Readiness probe verifying PostgreSQL connectivity."""
    trace_id = getattr(request.state, "correlation_id", "-")
    db_ok, db_error = await check_database_health(settings)
    if not db_ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return ok(
        HealthPayload(
            status="ready" if db_ok else "degraded",
            service=settings.app_name,
            version=settings.app_version,
            environment=settings.app_env,
            checks={
                "api": "ok",
                "database": "ok" if db_ok else f"unavailable ({db_error or 'error'})",
            },
        ),
        trace_id,
    )
