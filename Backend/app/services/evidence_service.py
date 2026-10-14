"Validated, content-addressed inspection evidence and scoped retrieval."""

import base64
import binascii
import hashlib
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.exceptions import FabriScanException, EntityNotFoundException
from app.models.evidence import InspectionEvidence
MAX_EVIDENCE_BYTES = 2_000_000

def decode_evidence(value: str, signature: bytes) -> bytes:
    try:
        data = base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise FabriScanException("Evidence must be valid base64", "INVALID_EVIDENCE", 422) from exc
    if not data.startswith(signature) or len(data) > MAX_EVIDENCE_BYTES:
        raise FabriScanException("Invalid or oversized inspection evidence", "INVALID_EVIDENCE", 422)
    return data
async def get_evidence(session: AsyncSession, inspection_id: UUID) -> InspectionEvidence:
    evidence = await session.get(InspectionEvidence, inspection_id)
    if evidence is None:
        raise EntityNotFoundException("Inspection evidence not found", "Evidence", str(inspection_id))
    return evidence

def evidence_hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()
