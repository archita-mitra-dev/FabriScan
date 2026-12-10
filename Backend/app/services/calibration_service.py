"""Maruti FabriScan - Optical Spatial Calibration Service.
Specification: MSIL-FS-SRS-2026-V1.0 Section 6.3 (NFR-SEC-02).
"""

from typing import List, Optional
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.calibration import CalibrationConfig
from app.repositories.calibration import CalibrationRepository
from app.services.audit_service import AuditService
from app.schemas.calibration import CalibrationUpdateRequest
from app.core.constants import AuditEventType
from app.core.exceptions import InvalidCalibrationException
from app.utils.timestamps import now_utc


class CalibrationService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = CalibrationRepository(session)
        self.audit_service = AuditService(session)

    async def get_active_calibration(self, camera_id: str) -> Optional[CalibrationConfig]:
        return await self.repo.get_active_by_camera(camera_id)

    async def list_all(self, camera_id: Optional[str] = None) -> List[CalibrationConfig]:
        return await self.repo.list_all(camera_id)

    async def update_calibration(
        self,
        req: CalibrationUpdateRequest,
        supervisor_user_id: UUID
    ) -> CalibrationConfig:
        """Modifies physical defect calibration ratio K (pixels/mm) under Supervisor authorization."""
        if req.pixels_per_mm <= 0:
            raise InvalidCalibrationException("Calibration ratio K (pixels_per_mm) must be strictly greater than 0")

        # Get existing active calibration if any
        current = await self.repo.get_active_by_camera(req.camera_id)
        new_version = (current.version + 1) if current else 1

        # Supersede active
        await self.repo.supersede_previous(req.camera_id)

        # Create new version
        new_cal = CalibrationConfig(
            camera_id=req.camera_id,
            station_id=req.station_id,
            pixels_per_mm=req.pixels_per_mm,
            version=new_version,
            status="ACTIVE",
            created_by_user_id=supervisor_user_id,
            change_reason=req.change_reason,
            effective_from=now_utc(),
            created_at=now_utc()
        )
        created = await self.repo.create(new_cal)

        # Record audit event
        await self.audit_service.record_audit_event(
            event_type=AuditEventType.CALIBRATION_CHANGED.value,
            action="UPDATE_CAMERA_CALIBRATION",
            resource_type="calibration_config",
            resource_id=str(created.calibration_id),
            payload={
                "camera_id": req.camera_id,
                "station_id": req.station_id,
                "old_pixels_per_mm": float(current.pixels_per_mm) if current else None,
                "new_pixels_per_mm": req.pixels_per_mm,
                "version": new_version,
                "change_reason": req.change_reason
            },
            user_id=supervisor_user_id,
            station_id=req.station_id
        )

        return created
