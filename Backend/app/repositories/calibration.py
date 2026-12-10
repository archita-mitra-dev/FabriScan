"""Maruti FabriScan - Calibration Repository.
"""

from typing import List, Optional
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.calibration import CalibrationConfig


class CalibrationRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_active_by_camera(self, camera_id: str) -> Optional[CalibrationConfig]:
        stmt = (
            select(CalibrationConfig)
            .where(CalibrationConfig.camera_id == camera_id, CalibrationConfig.status == "ACTIVE")
            .order_by(CalibrationConfig.version.desc())
        )
        result = await self.session.execute(stmt)
        return result.scalars().first()

    async def list_all(self, camera_id: Optional[str] = None) -> List[CalibrationConfig]:
        stmt = select(CalibrationConfig)
        if camera_id:
            stmt = stmt.where(CalibrationConfig.camera_id == camera_id)
        stmt = stmt.order_by(CalibrationConfig.effective_from.desc())
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def supersede_previous(self, camera_id: str) -> None:
        stmt = (
            update(CalibrationConfig)
            .where(CalibrationConfig.camera_id == camera_id, CalibrationConfig.status == "ACTIVE")
            .values(status="SUPERSEDED")
        )
        await self.session.execute(stmt)

    async def create(self, calibration: CalibrationConfig) -> CalibrationConfig:
        self.session.add(calibration)
        await self.session.flush()
        return calibration
