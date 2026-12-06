"""Authentication router assembling single-responsibility auth sub-routers."""

from fastapi import APIRouter

from docintel.presentation.api.v1.auth import (
    client_routes,
    onboarding_routes,
    password_routes,
    session_routes,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])
router.include_router(session_routes.router)
router.include_router(password_routes.router)
router.include_router(onboarding_routes.router)
router.include_router(client_routes.router)
