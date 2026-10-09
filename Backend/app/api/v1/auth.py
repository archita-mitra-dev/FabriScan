"""Maruti FabriScan - Authentication API Endpoints.
"""

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.session import get_db
from app.services.authentication_service import AuthenticationService
from app.schemas.auth import LoginRequest, TokenResponse, UserResponse
from app.core.security import get_current_user, AuthenticatedUser

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/login",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Authenticate user and issue JWT bearer token"
)
async def login(
    payload: LoginRequest,
    db: AsyncSession = Depends(get_db)
):
    service = AuthenticationService(db)
    return await service.authenticate(payload)


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get authenticated principal details and role permissions"
)
async def get_me(
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    service = AuthenticationService(db)
    from uuid import UUID
    user = await service.repo.get_by_id(UUID(current_user.user_id))
    return UserResponse.model_validate(user)
