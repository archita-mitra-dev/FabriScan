"""Maruti FabriScan - Cryptographic Audit Trail Service.
Specification: MSIL-FS-SRS-2026-V1.0 Section 6.3 (NFR-SEC-01) & IATF 16949 Section 8.5.2.
"""

from typing import Dict, Any, Optional
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import AuditEvent
from app.repositories.audit import AuditRepository
from app.utils.hashing import canonical_json, compute_chained_sha256, compute_sha256
from app.utils.timestamps import now_utc
from app.core.logging import logger


class AuditService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = AuditRepository(session)

    async def record_audit_event(
        self,
        event_type: str,
        action: str,
        resource_type: str,
        resource_id: Optional[str],
        payload: Dict[str, Any],
        user_id: Optional[UUID] = None,
        station_id: Optional[str] = None,
        batch_id: Optional[str] = None
    ) -> AuditEvent:
        """Appends an immutable, cryptographically hashed audit record with hash-chaining."""
        prev_hash = await self.repo.get_latest_hash()
        canonical_str = canonical_json(payload)
        chained_hash = compute_chained_sha256(payload, prev_hash)

        event = AuditEvent(
            timestamp=now_utc(),
            event_type=event_type,
            user_id=user_id,
            station_id=station_id,
            batch_id=batch_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            payload_canonical_json=canonical_str,
            sha256_hash=chained_hash,
            previous_hash=prev_hash
        )

        created = await self.repo.create(event)
        logger.info("Audit log recorded: type=%s, action=%s, hash=%s", event_type, action, chained_hash)
        return created
