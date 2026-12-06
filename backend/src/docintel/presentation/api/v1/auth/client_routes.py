"""Machine-to-machine (M2M) client credentials token endpoint."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from docintel.application.services.identity_service import authenticate_source_client
from docintel.config.settings import Settings, get_settings
from docintel.infrastructure.database.session import get_db_session
from docintel.presentation.api.schemas import ApiResponse, ok
from docintel.presentation.api.v1.identity_schemas import ClientTokenOut, ClientTokenRequest

router = APIRouter()


@router.post("/client-token", response_model=ApiResponse[ClientTokenOut])
async def issue_client_token(
    request: Request,
    body: ClientTokenRequest,
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[ClientTokenOut]:
    """Authenticate a registered source application via client_id and client_secret."""
    trace_id = getattr(request.state, "correlation_id", "-")
    client_ip = request.client.host if request.client else None
    token, app_row, scopes = await authenticate_source_client(
        db,
        client_id=body.client_id,
        client_secret=body.client_secret,
        settings=settings,
        correlation_id=trace_id,
        ip_address=client_ip,
    )
    return ok(
        ClientTokenOut(
            access_token=token,
            tenant_id=app_row.tenant_id,
            source_application_id=app_row.id,
            scopes=scopes,
        ),
        trace_id,
    )
