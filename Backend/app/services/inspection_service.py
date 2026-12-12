"""Maruti FabriScan - Inspection Event Ingestion Service.
Specification: MSIL-FS-SRS-2026-V1.0 Sections 4.3, 4.4, 5.3, 7.2.
"""

import uuid
from typing import Optional
from uuid import UUID
from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.inspection import InspectionLog
from app.models.evidence import InspectionEvidence
from app.models.defect import InspectionDefect
from app.models.rejection import VendorDebitNote
from app.models.plant_line import PlantLine
from app.services.evidence_service import decode_evidence, evidence_hash
from app.repositories.inspection import InspectionRepository
from app.repositories.batch import BatchRepository
from app.services.quality_service import QualityService
from app.services.audit_service import AuditService
from app.actuator.state_machine import actuator_coordinator
from app.schemas.inspection import (
    InspectionRecordRequest,
    InspectionRecordResponse,
    InspectionDetailResponse
)
from app.core.exceptions import (
    EntityNotFoundException,
    BatchNotActiveException,
    FabriScanException
)
from app.core.constants import BatchStatus, AuditEventType
from app.core.config import settings
from app.utils.hashing import compute_sha256
from app.utils.timestamps import to_utc, now_utc
from app.core.logging import logger


class InspectionService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.insp_repo = InspectionRepository(session)
        self.batch_repo = BatchRepository(session)
        self.audit_service = AuditService(session)

    async def record_inspection(
        self,
        req: InspectionRecordRequest,
        client_user_id: Optional[UUID] = None,
        allow_actuation: bool = True,
        allow_inactive_batch: bool = False,
    ) -> InspectionRecordResponse:
        """Processes and logs an optical inspection event within transaction boundaries."""
        # 1. Verify Batch exists and is ACTIVE
        batch = await self.batch_repo.get_by_id(req.batch_id)
        if not batch:
            raise EntityNotFoundException(f"Batch '{req.batch_id}' not found", "Batch", req.batch_id)

        if batch.status != BatchStatus.ACTIVE.value and not allow_inactive_batch:
            raise BatchNotActiveException(req.batch_id, batch.status)

        # 2. Idempotency verification: Check if inspection_id already recorded
        inspection_uuid = req.inspection_id or uuid.uuid4()
        existing = await self.insp_repo.get_by_id(inspection_uuid)
        if existing:
            logger.warning("Idempotent inspection request received for inspection_id: %s", inspection_uuid)
            ftr = QualityService.calculate_ftr(batch.total_inspected, batch.total_rejected)
            return InspectionRecordResponse(
                status="LOGGED",
                audit_uuid=inspection_uuid,
                batch_current_ftr=ftr,
                line_action="HOLD_REVERT_READY"
            )

        # Production inspections fail closed unless the authenticated edge client
        # has recently confirmed that the camera feed is healthy for this line.
        # Archive replays deliberately bypass this check because they never actuate.
        if allow_actuation and settings.APP_ENV == "production":
            line_state = await self.session.get(PlantLine, batch.line_id)
            last_heartbeat = line_state.safety_updated_at if line_state else None
            if last_heartbeat is not None and last_heartbeat.tzinfo is None:
                last_heartbeat = last_heartbeat.replace(tzinfo=timezone.utc)
            heartbeat_age = (
                (now_utc() - last_heartbeat).total_seconds()
                if last_heartbeat is not None else None
            )
            if (
                line_state is None
                or line_state.runtime_status != "RUNNING"
                or heartbeat_age is None
                or heartbeat_age > settings.LINE_SAFETY_LEASE_SECONDS
            ):
                reason = line_state.safety_reason if line_state else "LINE_NOT_REGISTERED"
                raise FabriScanException(
                    f"Inspection blocked: line {batch.line_id} safety state is not confirmed ({reason}).",
                    "LINE_SAFETY_INTERLOCKED",
                    409,
                    {"line_id": batch.line_id, "reason": reason, "heartbeat_age_seconds": heartbeat_age},
                )

        # Decode and validate supplied evidence before any physical rejection command.
        if bool(req.frame_jpeg_base64) != bool(req.mask_png_base64):
            raise FabriScanException("Frame and segmentation mask must be submitted together", "INVALID_EVIDENCE", 422)
        frame = decode_evidence(req.frame_jpeg_base64, b"\xff\xd8\xff") if req.frame_jpeg_base64 else None
        mask = decode_evidence(req.mask_png_base64, b"\x89PNG\r\n\x1a\n") if req.mask_png_base64 else None
        # 3. Decision Evaluation & Rejection Coordination (Critical Path)
        should_reject, overall_severity, line_action = QualityService.evaluate_panel_decision(
            req.defects_detected
        )
        is_rejected = req.rejection_actuated or should_reject

        rejection_result = None
        if is_rejected and allow_actuation:
            try:
                # Dispatch sub-20ms pneumatic rejection command
                rejection_result = await actuator_coordinator.execute_rejection(
                    line_id=batch.line_id,
                    duration_ms=settings.DEFAULT_REJECTION_DURATION_MS,
                    command_id=f"REJ-{inspection_uuid.hex[:12]}"
                )
            except Exception as e:
                logger.error("Failed to execute rejection for line %s: %s", batch.line_id, e)

        # 4. Canonical Hash Generation for IATF 16949 Compliance
        physical_actuation_confirmed = bool(
            rejection_result and rejection_result.get("physical_acknowledged") is True
        )
        event_dict = {
            "inspection_id": str(inspection_uuid),
            "batch_id": req.batch_id,
            "station_id": req.station_id,
            "panel_serial_id": req.panel_serial_id,
            "frame_sha256": evidence_hash(frame) if frame else None,
            "mask_sha256": evidence_hash(mask) if mask else None,
            "conveyor_speed_mps": req.conveyor_speed_mps,
            "timestamp": to_utc(req.frame_timestamp).isoformat(),
            "rejection_decision": is_rejected,
            "rejection_actuated": physical_actuation_confirmed,
            "actuation_status": (
                "NOT_REQUESTED" if not is_rejected else
                "DEFERRED_ARCHIVE" if not allow_actuation else
                "CONFIRMED" if physical_actuation_confirmed else
                "SIMULATED" if rejection_result and rejection_result.get("simulated") else
                "UNCONFIRMED"
            ),
            "defects_count": len(req.defects_detected),
            "defects": [
                {
                    "class": d.defect_class,
                    "confidence": d.confidence,
                    "area_mm2": d.surface_area_mm2,
                    "severity": d.severity,
                    "bbox": d.bbox_normalized
                }
                for d in req.defects_detected
            ]
        }
        event_sha256 = compute_sha256(event_dict)

        # 5. Persist Inspection and Defects
        inspection = InspectionLog(
            inspection_id=inspection_uuid,
            timestamp=to_utc(req.frame_timestamp),
            batch_id=req.batch_id,
            station_id=req.station_id,
            panel_serial_id=req.panel_serial_id,
            conveyor_speed_mps=req.conveyor_speed_mps,
            rejection_actuated=physical_actuation_confirmed,
            rejection_decision=is_rejected,
            overall_severity=overall_severity,
            total_defects_count=len(req.defects_detected),
            image_blob_uri=req.image_blob_uri,
            sha256_hash=event_sha256,
            created_at=now_utc()
        )

        defects_entities = []
        for d in req.defects_detected:
            defect = InspectionDefect(
                defect_id=uuid.uuid4(),
                inspection_id=inspection_uuid,
                inspection_timestamp=to_utc(req.frame_timestamp),
                defect_class=d.defect_class,
                confidence=d.confidence,
                surface_area_mm2=d.surface_area_mm2,
                severity=d.severity,
                bbox_x=d.bbox_normalized[0] if len(d.bbox_normalized) > 0 else None,
                bbox_y=d.bbox_normalized[1] if len(d.bbox_normalized) > 1 else None,
                bbox_w=d.bbox_normalized[2] if len(d.bbox_normalized) > 2 else None,
                bbox_h=d.bbox_normalized[3] if len(d.bbox_normalized) > 3 else None,
                created_at=now_utc()
            )
            defects_entities.append(defect)

        await self.insp_repo.create(inspection, defects_entities)
        if frame is not None and mask is not None:
            self.session.add(InspectionEvidence(
                inspection_id=inspection_uuid,
                frame_jpeg=frame,
                mask_png=mask,
                frame_sha256=evidence_hash(frame),
                mask_sha256=evidence_hash(mask)
            ))
            await self.session.flush()

        # 6. Concurrency-Safe Atomic Batch Counters Increment
        await self.batch_repo.atomic_increment_counters(
            batch_id=req.batch_id,
            inspected_delta=1,
            defects_delta=len(req.defects_detected),
            rejected_delta=1 if is_rejected else 0
        )

        # Refresh in-memory batch state to compute updated metrics
        await self.session.refresh(batch)
        updated_ftr = QualityService.calculate_ftr(batch.total_inspected, batch.total_rejected)
        updated_ppm = QualityService.calculate_ppm(batch.total_inspected, batch.total_rejected)

        # 7. Automated Supplier Debit Note / NCR Trigger (FR-VND-02: PPM > 50)
        if QualityService.is_ncr_triggered(updated_ppm):
            await self._trigger_automated_ncr_if_needed(batch, updated_ppm)

        # 8. Cryptographic Audit Logging
        audit_event = await self.audit_service.record_audit_event(
            event_type=AuditEventType.INSPECTION_RECORDED.value,
            action="LOG_INSPECTION",
            resource_type="inspection_log",
            resource_id=str(inspection_uuid),
            payload=event_dict,
            user_id=client_user_id,
            station_id=req.station_id,
            batch_id=req.batch_id
        )

        if physical_actuation_confirmed:
            await self.audit_service.record_audit_event(
                event_type=AuditEventType.REJECTION_ACTUATED.value,
                action="TRIP_PNEUMATIC_EJECTOR",
                resource_type="actuator_gateway",
                resource_id=batch.line_id,
                payload={
                    "inspection_id": str(inspection_uuid),
                    "batch_id": req.batch_id,
                    "line_id": batch.line_id,
                    "overall_severity": overall_severity,
                    "rejection_result": rejection_result
                },
                user_id=client_user_id,
                station_id=req.station_id,
                batch_id=req.batch_id
            )

        return InspectionRecordResponse(
            status="LOGGED",
            audit_uuid=audit_event.audit_id,
            batch_current_ftr=updated_ftr,
            line_action=line_action
        )

    async def _trigger_automated_ncr_if_needed(self, batch, current_ppm: float) -> None:
        """Checks and creates automated VendorDebitNote if batch exceeds 50 PPM threshold."""
        stmt = select(VendorDebitNote).where(VendorDebitNote.batch_id == batch.batch_id)
        existing_ncr = (await self.session.execute(stmt)).scalar_one_or_none()

        if not existing_ncr:
            debit_note_id = f"MSIL-NCR-{batch.batch_id}-{now_utc().strftime('%Y%m%d')}"
            # Calculated debit recovery amount (Base penalty + per defective item charge)
            penalty = settings.BASE_DEBIT_PENALTY_INR + (batch.total_rejected * settings.PER_DEFECT_PENALTY_INR)

            ncr_payload = {
                "debit_note_id": debit_note_id,
                "batch_id": batch.batch_id,
                "supplier_code": batch.supplier_code,
                "defect_rate_ppm": current_ppm,
                "threshold_ppm": settings.PPM_NCR_THRESHOLD,
                "total_inspected": batch.total_inspected,
                "total_rejected": batch.total_rejected,
                "penalty_amount": penalty
            }
            ncr_hash = compute_sha256(ncr_payload)

            debit_note = VendorDebitNote(
                debit_note_id=debit_note_id,
                batch_id=batch.batch_id,
                supplier_code=batch.supplier_code,
                defect_rate_ppm=current_ppm,
                threshold_ppm=settings.PPM_NCR_THRESHOLD,
                total_inspected=batch.total_inspected,
                total_rejected=batch.total_rejected,
                penalty_amount=penalty,
                status="GENERATED",
                sha256_hash=ncr_hash,
                created_at=now_utc()
            )
            self.session.add(debit_note)
            await self.session.flush()

            await self.audit_service.record_audit_event(
                event_type=AuditEventType.DEBIT_NOTE_GENERATED.value,
                action="GENERATE_VENDOR_NCR",
                resource_type="vendor_debit_note",
                resource_id=debit_note_id,
                payload=ncr_payload,
                batch_id=batch.batch_id
            )
            logger.warning("Automated NCR triggered for batch %s: PPM=%.2f exceeds threshold %.2f", batch.batch_id, current_ppm, settings.PPM_NCR_THRESHOLD)

    async def get_inspection(self, inspection_id: UUID) -> InspectionDetailResponse:
        insp = await self.insp_repo.get_by_id(inspection_id)
        if not insp:
            raise EntityNotFoundException(f"Inspection '{inspection_id}' not found", "Inspection", str(inspection_id))
        return InspectionDetailResponse.model_validate(insp)
