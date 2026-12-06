"""Password recovery and update endpoints."""

import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from docintel.application.services.identity_service import (
    consume_action_token,
    create_action_token,
    record_audit_event,
    revoke_all_user_sessions,
)
from docintel.config.security import (
    TenantContext,
    get_tenant_context,
    hash_password,
    verify_password,
)
from docintel.config.security.rate_limit import forgot_password_rate_limiter
from docintel.domain.exceptions import DocIntelError, UnauthorizedError
from docintel.infrastructure.database.models import User
from docintel.infrastructure.database.session import get_db_session
from docintel.presentation.api.schemas import ApiResponse, ok
from docintel.presentation.api.v1.identity_schemas import (
    ChangePasswordRequest,
    ForgotPasswordRequest,
    MessageOut,
    ResetPasswordRequest,
)

router = APIRouter()


@router.post("/forgot-password", response_model=ApiResponse[MessageOut])
async def forgot_password(
    request: Request,
    body: ForgotPasswordRequest,
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[MessageOut]:
    """Initiate password reset without revealing whether the email exists."""
    trace_id = getattr(request.state, "correlation_id", "-")
    client_ip = request.client.host if request.client else "unknown"
    if not forgot_password_rate_limiter.allow(f"{client_ip}:{body.email.lower()}"):
        raise DocIntelError(
            code="RATE_LIMIT_EXCEEDED",
            message="Too many password reset requests. Please try again later.",
            status_code=429,
        )

    user = (
        await db.execute(select(User).where(func.lower(User.email) == body.email.strip().lower()))
    ).scalar_one_or_none()
    if user is not None and user.is_active:
        await create_action_token(
            db,
            user_id=user.id,
            token_type="password_reset",
            ttl_minutes=30,
        )
        await db.commit()

    return ok(
        MessageOut(
            message="If an account with that email exists, password reset instructions have been issued."
        ),
        trace_id,
    )


@router.post("/reset-password", response_model=ApiResponse[MessageOut])
async def reset_password(
    request: Request,
    body: ResetPasswordRequest,
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[MessageOut]:
    """Reset password using a valid one-time token and revoke active sessions."""
    trace_id = getattr(request.state, "correlation_id", "-")
    token_row = await consume_action_token(
        db, raw_token=body.token, token_type="password_reset"
    )
    user = (await db.execute(select(User).where(User.id == token_row.user_id))).scalar_one()
    user.password_hash = hash_password(body.new_password)
    user.failed_login_attempts = 0
    user.locked_until_utc = None
    await revoke_all_user_sessions(db, user.id)
    await db.commit()
    return ok(MessageOut(message="Password has been reset successfully."), trace_id)


@router.post("/change-password", response_model=ApiResponse[MessageOut])
async def change_password(
    request: Request,
    body: ChangePasswordRequest,
    context: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[MessageOut]:
    """Change password for the currently authenticated user."""
    trace_id = getattr(request.state, "correlation_id", "-")
    user = (
        await db.execute(select(User).where(func.lower(User.email) == context.subject.lower()))
    ).scalar_one_or_none()
    if user is None or not verify_password(body.current_password, user.password_hash):
        raise UnauthorizedError("Current password is incorrect.")

    user.password_hash = hash_password(body.new_password)
    await revoke_all_user_sessions(db, user.id)
    await record_audit_event(
        db,
        tenant_id=uuid.UUID(context.tenant_id),
        actor=context.subject,
        resource_type="user",
        resource_id=str(user.id),
        action="password_changed",
        correlation_id=trace_id,
    )
    await db.commit()
    return ok(MessageOut(message="Password changed successfully."), trace_id)
