"""Maruti FabriScan - User Management API Endpoints (Admin Only).
"""

from typing import List
from uuid import UUID
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.session import get_db
from app.services.authentication_service import AuthenticationService
from app.schemas.auth import UserCreate, UserResponse
from app.utils.pagination import PaginatedResponse
from app.core.security import require_admin, AuthenticatedUser

router = APIRouter(prefix="/users", tags=["User Administration"])


@router.get(
    "",
    response_model=PaginatedResponse[UserResponse],
    summary="List registered users (Admin Only)"
)
async def list_users(
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    current_user: AuthenticatedUser = Depends(require_admin),
    db: AsyncSession = Depends(get_db)
):
    service = AuthenticationService(db)
    items, total = await service.repo.list_users(limit=limit, offset=offset)
    return PaginatedResponse(
        items=[UserResponse.model_validate(u) for u in items],
        total=total,
        limit=limit,
        offset=offset,
        has_more=(offset + len(items)) < total
    )


@router.post(
    "",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register user account (Admin Only)"
)
async def create_user(
    payload: UserCreate,
    current_user: AuthenticatedUser = Depends(require_admin),
    db: AsyncSession = Depends(get_db)
):
    service = AuthenticationService(db)
    user = await service.register_user(payload, creator_user_id=UUID(current_user.user_id))
    return UserResponse.model_validate(user)
