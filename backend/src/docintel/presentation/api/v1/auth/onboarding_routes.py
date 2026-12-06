"""User onboarding endpoints: email verification and invitation acceptance."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from docintel.application.services.identity_service import consume_action_token
from docintel.config.security import hash_password
from docintel.infrastructure.database.models import User
from docintel.infrastructure.database.session import get_db_session
from docintel.presentation.api.schemas import ApiResponse, ok
from docintel.presentation.api.v1.identity_schemas import (
    AcceptInvitationRequest,
    MessageOut,
    VerifyEmailRequest,
)

router = APIRouter()


@router.post("/verify-email", response_model=ApiResponse[MessageOut])
async def verify_email(
    request: Request,
    body: VerifyEmailRequest,
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[MessageOut]:
    """Verify a user's email address with a one-time token."""
    trace_id = getattr(request.state, "correlation_id", "-")
    token_row = await consume_action_token(
        db, raw_token=body.token, token_type="email_verify"
    )
    user = (await db.execute(select(User).where(User.id == token_row.user_id))).scalar_one()
    user.email_verified = True
    await db.commit()
    return ok(MessageOut(message="Email verified successfully."), trace_id)


@router.post("/accept-invitation", response_model=ApiResponse[MessageOut])
async def accept_invitation(
    request: Request,
    body: AcceptInvitationRequest,
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[MessageOut]:
    """Accept a user invitation, set password, and activate account."""
    trace_id = getattr(request.state, "correlation_id", "-")
    token_row = await consume_action_token(
        db, raw_token=body.token, token_type="invitation"
    )
    user = (await db.execute(select(User).where(User.id == token_row.user_id))).scalar_one()
    if body.first_name:
        user.first_name = body.first_name.strip()
    if body.last_name:
        user.last_name = body.last_name.strip()
    user.password_hash = hash_password(body.new_password)
    user.email_verified = True
    user.is_active = True
    await db.commit()
    return ok(MessageOut(message="Invitation accepted. You may now sign in."), trace_id)
