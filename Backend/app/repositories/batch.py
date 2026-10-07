"""Maruti FabriScan - Batch Repository.
"""

from typing import List, Optional, Tuple
from sqlalchemy import select, update, func
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.batch import BatchRecord


class BatchRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_id(self, batch_id: str) -> Optional[BatchRecord]:
        stmt = select(BatchRecord).where(BatchRecord.batch_id == batch_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_batches(
        self,
        supplier_code: Optional[str] = None,
        line_id: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 50,
        offset: int = 0
    ) -> Tuple[List[BatchRecord], int]:
        stmt = select(BatchRecord)
        count_stmt = select(func.count(BatchRecord.batch_id))

        if supplier_code:
            stmt = stmt.where(BatchRecord.supplier_code == supplier_code)
            count_stmt = count_stmt.where(BatchRecord.supplier_code == supplier_code)
        if line_id:
            stmt = stmt.where(BatchRecord.line_id == line_id)
            count_stmt = count_stmt.where(BatchRecord.line_id == line_id)
        if status:
            stmt = stmt.where(BatchRecord.status == status)
            count_stmt = count_stmt.where(BatchRecord.status == status)

        total = (await self.session.execute(count_stmt)).scalar() or 0

        stmt = stmt.order_by(BatchRecord.start_time.desc()).limit(limit).offset(offset)
        result = await self.session.execute(stmt)
        return list(result.scalars().all()), total

    async def create(self, batch: BatchRecord) -> BatchRecord:
        self.session.add(batch)
        await self.session.flush()
        return batch

    async def atomic_increment_counters(
        self,
        batch_id: str,
        inspected_delta: int = 1,
        defects_delta: int = 0,
        rejected_delta: int = 0
    ) -> None:
        """Executes atomic database-level increment to maintain concurrency safety without process memory drift."""
        stmt = (
            update(BatchRecord)
            .where(BatchRecord.batch_id == batch_id)
            .values(
                total_inspected=BatchRecord.total_inspected + inspected_delta,
                total_defects=BatchRecord.total_defects + defects_delta,
                total_rejected=BatchRecord.total_rejected + rejected_delta,
            )
        )
        await self.session.execute(stmt)
        await self.session.flush()
