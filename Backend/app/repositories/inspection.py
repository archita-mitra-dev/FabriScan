"""Maruti FabriScan - Inspection & Defect Repository.
"""

from typing import List, Optional, Tuple
from uuid import UUID
from datetime import datetime
from sqlalchemy import select, func, and_
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.inspection import InspectionLog
from app.models.defect import InspectionDefect


class InspectionRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_id(self, inspection_id: UUID) -> Optional[InspectionLog]:
        stmt = (
            select(InspectionLog)
            .where(InspectionLog.inspection_id == inspection_id)
            .options(selectinload(InspectionLog.defects))
        )
        result = await self.session.execute(stmt)
        return result.scalars().first()

    async def create(self, inspection: InspectionLog, defects: List[InspectionDefect]) -> InspectionLog:
        self.session.add(inspection)
        for defect in defects:
            self.session.add(defect)
        await self.session.flush()
        return inspection

    async def list_inspections(
        self,
        batch_id: Optional[str] = None,
        station_id: Optional[str] = None,
        defect_class: Optional[str] = None,
        severity: Optional[str] = None,
        is_rejected: Optional[bool] = None,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        limit: int = 50,
        offset: int = 0
    ) -> Tuple[List[InspectionLog], int]:
        stmt = select(InspectionLog).options(selectinload(InspectionLog.defects))
        count_stmt = select(func.count(InspectionLog.inspection_id))

        conditions = []
        if batch_id:
            conditions.append(InspectionLog.batch_id == batch_id)
        if station_id:
            conditions.append(InspectionLog.station_id == station_id)
        if is_rejected is not None:
            conditions.append(InspectionLog.rejection_actuated == is_rejected)
        if severity:
            conditions.append(InspectionLog.overall_severity == severity)
        if start_time:
            conditions.append(InspectionLog.timestamp >= start_time)
        if end_time:
            conditions.append(InspectionLog.timestamp <= end_time)

        if defect_class:
            # Join with defects
            stmt = stmt.join(InspectionDefect, InspectionLog.inspection_id == InspectionDefect.inspection_id)
            count_stmt = count_stmt.join(InspectionDefect, InspectionLog.inspection_id == InspectionDefect.inspection_id)
            conditions.append(InspectionDefect.defect_class == defect_class)

        if conditions:
            stmt = stmt.where(and_(*conditions))
            count_stmt = count_stmt.where(and_(*conditions))

        total = (await self.session.execute(count_stmt)).scalar() or 0

        stmt = stmt.order_by(InspectionLog.timestamp.desc()).limit(limit).offset(offset)
        result = await self.session.execute(stmt)
        return list(result.scalars().all()), total
