"""Maruti FabriScan - Plant Lines API Endpoints.
"""

from typing import List
from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.session import get_db
from app.repositories.line import LineRepository
from app.models.plant_line import PlantLine
from app.schemas.line import PlantLineCreate, PlantLineResponse
from app.core.exceptions import EntityNotFoundException, FabriScanException
from app.core.security import require_supervisor, AuthenticatedUser

router = APIRouter(prefix="/lines", tags=["Production Lines"])


@router.get("", response_model=List[PlantLineResponse], summary="List all plant production lines")
async def list_lines(db: AsyncSession = Depends(get_db)):
    repo = LineRepository(db)
    lines = await repo.list_all()
    return [PlantLineResponse.model_validate(l) for l in lines]


@router.post("", response_model=PlantLineResponse, status_code=status.HTTP_201_CREATED, summary="Register new production line")
async def create_line(
    payload: PlantLineCreate,
    current_user: AuthenticatedUser = Depends(require_supervisor),
    db: AsyncSession = Depends(get_db)
):
    repo = LineRepository(db)
    existing = await repo.get_by_id(payload.line_id)
    if existing:
        raise FabriScanException(f"Line '{payload.line_id}' already exists", "LINE_EXISTS", 409)

    line = PlantLine(
        line_id=payload.line_id,
        plant_code=payload.plant_code,
        station_name=payload.station_name,
        is_active=payload.is_active
    )
    created = await repo.create(line)
    return PlantLineResponse.model_validate(created)


@router.get("/{line_id}", response_model=PlantLineResponse, summary="Get production line details")
async def get_line(line_id: str, db: AsyncSession = Depends(get_db)):
    repo = LineRepository(db)
    line = await repo.get_by_id(line_id)
    if not line:
        raise EntityNotFoundException(f"Line '{line_id}' not found", "Line", line_id)
    return PlantLineResponse.model_validate(line)
