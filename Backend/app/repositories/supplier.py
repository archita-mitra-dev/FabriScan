"""Maruti FabriScan - Supplier Repository.
"""

from typing import List, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.supplier import Supplier


class SupplierRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_code(self, supplier_code: str) -> Optional[Supplier]:
        stmt = select(Supplier).where(Supplier.supplier_code == supplier_code)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_all(self, active_only: bool = False) -> List[Supplier]:
        stmt = select(Supplier)
        if active_only:
            stmt = stmt.where(Supplier.is_active == True)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def create(self, supplier: Supplier) -> Supplier:
        self.session.add(supplier)
        await self.session.flush()
        return supplier
