"""FastAPI application bootstrap for DocIntel™."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from docintel.config.logging import configure_logging
from docintel.config.settings import Settings, get_settings
from docintel.domain.exceptions import DocIntelError
from docintel.infrastructure.database import dispose_engine
from docintel.presentation.api.health import router as health_router
from docintel.presentation.middleware.api_usage import ApiUsageMiddleware
from docintel.presentation.api.schemas import fail
from docintel.presentation.api.v1.router import api_v1_router
from docintel.presentation.middleware import CorrelationIdMiddleware
from docintel.presentation.middleware.api_usage import ApiUsageMiddleware

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    yield
    await dispose_engine()


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the DocIntel™ FastAPI application."""
    cfg = settings or get_settings()
    configure_logging(cfg.log_level)

    app = FastAPI(
        title="DocIntel™ API",
        description="Intelligent Document Processing and Understanding Platform",
        version=cfg.app_version,
        lifespan=lifespan,
    )

    app.add_middleware(CorrelationIdMiddleware)
    app.add_middleware(ApiUsageMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Correlation-ID"],
    )

    @app.exception_handler(DocIntelError)
    async def handle_domain_error(request: Request, exc: DocIntelError) -> JSONResponse:
        trace_id = getattr(request.state, "correlation_id", "-")
        return JSONResponse(
            status_code=exc.status_code,
            content=fail(exc.code, exc.message, trace_id).model_dump(),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, _exc: RequestValidationError
    ) -> JSONResponse:
        trace_id = getattr(request.state, "correlation_id", "-")
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=fail("VALIDATION_FAILED", "Request validation failed.", trace_id).model_dump(),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        trace_id = getattr(request.state, "correlation_id", "-")
        logger.exception("Unhandled application error: %s", type(exc).__name__)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=fail("INTERNAL_ERROR", "An unexpected internal error occurred.", trace_id).model_dump(),
        )

    app.include_router(health_router)
    app.include_router(api_v1_router, prefix=cfg.api_v1_prefix)
    return app


app = create_app()
