"""Maruti FabriScan - Inspection Event API Endpoints.
Specification: MSIL-FS-SRS-2026-V1.0 Section 5.3: POST /api/v1/inspections/record.
"""

from typing import Optional
from uuid import UUID
from datetime import datetime
from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.services.evidence_service import get_evidence

from app.database.session import get_db
from app.services.inspection_service import InspectionService
from app.services.audit_service import AuditService
from app.schemas.inspection import (
    InspectionRecordRequest,
    InspectionRecordResponse,
    InspectionDetailResponse,
    InspectionOverrideRequest
)
from app.utils.pagination import PaginatedResponse
from app.core.security import get_current_user, require_supervisor, AuthenticatedUser
from app.core.constants import AuditEventType

router = APIRouter(prefix="/inspections", tags=["Inspections"])


@router.post(
    "/record",
    response_model=InspectionRecordResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record edge optical inspection result",
    description="Primary edge ingestion API. Evaluates defect geometry, coordinates rejection, calculates rolling FTR, and persists audit logs."
)
async def record_inspection(
    payload: InspectionRecordRequest,
    db: AsyncSession = Depends(get_db)
):
    """Ingests inspection result from edge client. Conforms strictly to SRS Section 5.3."""
    service = InspectionService(db)
    return await service.record_inspection(payload)


@router.post(
    "/archive",
    response_model=InspectionRecordResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Idempotently archive a locally captured inspection",
    description="Replays a durable edge outbox item into the local archive without dispatching a rejection actuator command."
)
async def archive_inspection(payload: InspectionRecordRequest, db: AsyncSession = Depends(get_db)):
    service = InspectionService(db)
    return await service.record_inspection(payload, allow_actuation=False, allow_inactive_batch=True)


@router.get(
    "",
    response_model=PaginatedResponse[InspectionDetailResponse],
    summary="Query historical inspection records",
    description="Returns paginated inspection events with optional filtering by batch, station, severity, or date range."
)
async def list_inspections(
    batch_id: Optional[str] = Query(None, description="Filter by batch identifier"),
    station_id: Optional[str] = Query(None, description="Filter by station identifier"),
    defect_class: Optional[str] = Query(None, description="Filter by defect class"),
    severity: Optional[str] = Query(None, description="Filter by overall severity"),
    is_rejected: Optional[bool] = Query(None, description="Filter by rejection status"),
    start_time: Optional[datetime] = Query(None, description="Filter by start timestamp"),
    end_time: Optional[datetime] = Query(None, description="Filter by end timestamp"),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db)
):
    service = InspectionService(db)
    items, total = await service.insp_repo.list_inspections(
        batch_id=batch_id,
        station_id=station_id,
        defect_class=defect_class,
        severity=severity,
        is_rejected=is_rejected,
        start_time=start_time,
        end_time=end_time,
        limit=limit,
        offset=offset
    )
    return PaginatedResponse(
        items=[InspectionDetailResponse.model_validate(i) for i in items],
        total=total,
        limit=limit,
        offset=offset,
        has_more=(offset + len(items)) < total
    )


@router.get(
    "/{inspection_id}",
    response_model=InspectionDetailResponse,
    summary="Retrieve single inspection detail",
    description="Fetches full defect geometry, contours, bounding boxes, and SHA-256 audit digest."
)
async def get_inspection(
    inspection_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    service = InspectionService(db)
    return await service.get_inspection(inspection_id)


@router.get("/{inspection_id}/evidence/{kind}", summary="Retrieve recorded frame or segmentation mask")
async def inspection_evidence(
    inspection_id: UUID,
    kind: str,
    db: AsyncSession = Depends(get_db)
):
    if kind not in ("frame", "mask"):
        from app.core.exceptions import EntityNotFoundException
        raise EntityNotFoundException("Unknown evidence type", "Evidence", kind)
    service = InspectionService(db)
    await service.get_inspection(inspection_id)
    evidence = await get_evidence(db, inspection_id)
    content = evidence.frame_jpeg if kind == "frame" else evidence.mask_png
    digest = evidence.frame_sha256 if kind == "frame" else evidence.mask_sha256
    return Response(content=content, media_type="image/jpeg" if kind == "frame" else "image/png", headers={"X-Content-SHA256": digest, "Cache-Control": "private, no-store"})

@router.post(
    "/{inspection_id}/override",
    response_model=InspectionDetailResponse,
    summary="Supervisor manual override for false reject",
    description="Enables Shop Floor Supervisor to reverse false positive rejects under authenticated audit scrutiny (FR-ACT-03)."
)
async def supervisor_override(
    inspection_id: UUID,
    override_req: InspectionOverrideRequest,
    current_user: AuthenticatedUser = Depends(require_supervisor),
    db: AsyncSession = Depends(get_db)
):
    service = InspectionService(db)
    audit_service = AuditService(db)

    insp = await service.insp_repo.get_by_id(inspection_id)
    if not insp:
        from app.core.exceptions import EntityNotFoundException
        raise EntityNotFoundException("Inspection not found", "Inspection", str(inspection_id))

    old_rejected = insp.rejection_decision
    insp.rejection_decision = (override_req.override_decision == "REJECT")
    await db.flush()

    # Record tamper-evident supervisor override audit event
    await audit_service.record_audit_event(
        event_type=AuditEventType.MANUAL_OVERRIDE.value,
        action="SUPERVISOR_OVERRIDE_REJECTION",
        resource_type="inspection_log",
        resource_id=str(inspection_id),
        payload={
            "inspection_id": str(inspection_id),
            "batch_id": insp.batch_id,
            "old_rejection_state": old_rejected,
            "new_rejection_state": insp.rejection_decision,
            "supervisor_username": current_user.username,
            "reason": override_req.reason
        },
        user_id=UUID(current_user.user_id),
        batch_id=insp.batch_id
    )

    return InspectionDetailResponse.model_validate(insp)
