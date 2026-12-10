"""Maruti FabriScan - Plant Line Repository.
"""

from typing import List, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.plant_line import PlantLine


class LineRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_id(self, line_id: str) -> Optional[PlantLine]:
        stmt = select(PlantLine).where(PlantLine.line_id == line_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_all(self, active_only: bool = False) -> List[PlantLine]:
        stmt = select(PlantLine)
        if active_only:
            stmt = stmt.where(PlantLine.is_active == True)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def create(self, line: PlantLine) -> PlantLine:
        self.session.add(line)
        await self.session.flush()
        return line
