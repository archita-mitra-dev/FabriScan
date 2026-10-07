"""Maruti FabriScan - Cryptographic Audit Repository.
"""

from typing import List, Optional, Tuple
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.audit import AuditEvent


class AuditRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_latest_hash(self) -> Optional[str]:
        """Fetches the latest audit hash in the chain."""
        stmt = select(AuditEvent.sha256_hash).order_by(AuditEvent.timestamp.desc()).limit(1)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def create(self, event: AuditEvent) -> AuditEvent:
        """Appends an immutable audit event."""
        self.session.add(event)
        await self.session.flush()
        return event

    async def list_events(
        self,
        event_type: Optional[str] = None,
        batch_id: Optional[str] = None,
        limit: int = 50,
        offset: int = 0
    ) -> Tuple[List[AuditEvent], int]:
        stmt = select(AuditEvent)
        count_stmt = select(func.count(AuditEvent.audit_id))

        if event_type:
            stmt = stmt.where(AuditEvent.event_type == event_type)
            count_stmt = count_stmt.where(AuditEvent.event_type == event_type)
        if batch_id:
            stmt = stmt.where(AuditEvent.batch_id == batch_id)
            count_stmt = count_stmt.where(AuditEvent.batch_id == batch_id)

        total = (await self.session.execute(count_stmt)).scalar() or 0
        stmt = stmt.order_by(AuditEvent.timestamp.desc()).limit(limit).offset(offset)
        result = await self.session.execute(stmt)
        return list(result.scalars().all()), total
