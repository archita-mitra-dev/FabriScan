"""Maruti FabriScan - Optical Calibration API Endpoints.
Specification: MSIL-FS-SRS-2026-V1.0 Section 6.3 (NFR-SEC-02).
"""

from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.session import get_db
from app.services.calibration_service import CalibrationService
from app.schemas.calibration import CalibrationUpdateRequest, CalibrationResponse
from app.core.exceptions import EntityNotFoundException
from app.core.security import require_supervisor, AuthenticatedUser

router = APIRouter(prefix="/calibration", tags=["Optical Calibration"])


@router.get(
    "/{camera_id}",
    response_model=CalibrationResponse,
    summary="Get active spatial calibration ratio K for camera"
)
async def get_active_calibration(
    camera_id: str,
    db: AsyncSession = Depends(get_db)
):
    service = CalibrationService(db)
    active = await service.get_active_calibration(camera_id)
    if not active:
        raise EntityNotFoundException(f"Active calibration for camera '{camera_id}' not found", "Calibration", camera_id)
    return CalibrationResponse.model_validate(active)


@router.put(
    "/{camera_id}",
    response_model=CalibrationResponse,
    summary="Recalibrate camera spatial ratio K (Supervisor Only)",
    description="Updates pixels_per_mm ratio with authenticated audit trail. Modifying requires Supervisor credentials (NFR-SEC-02)."
)
async def update_calibration(
    camera_id: str,
    payload: CalibrationUpdateRequest,
    current_user: AuthenticatedUser = Depends(require_supervisor),
    db: AsyncSession = Depends(get_db)
):
    service = CalibrationService(db)
    # Ensure camera_id in URL matches payload
    payload.camera_id = camera_id
    updated = await service.update_calibration(payload, supervisor_user_id=UUID(current_user.user_id))
    return CalibrationResponse.model_validate(updated)


@router.get(
    "",
    response_model=List[CalibrationResponse],
    summary="List calibration version history"
)
async def list_calibration_history(
    camera_id: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db)
):
    service = CalibrationService(db)
    items = await service.list_all(camera_id)
    return [CalibrationResponse.model_validate(c) for c in items]
