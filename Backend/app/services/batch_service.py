"""Maruti FabriScan - Material Batch Management Service.
Specification: MSIL-FS-SRS-2026-V1.0 Section 7.1, 7.2.
"""

from typing import List, Optional, Tuple
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.batch import BatchRecord
from app.models.rejection import VendorDebitNote
from app.repositories.batch import BatchRepository
from app.repositories.line import LineRepository
from app.repositories.supplier import SupplierRepository
from app.services.quality_service import QualityService
from app.services.audit_service import AuditService
from app.schemas.batch import BatchCreateRequest, BatchMetricsResponse
from app.core.exceptions import EntityNotFoundException, FabriScanException
from app.core.constants import BatchStatus, AuditEventType
from app.utils.timestamps import now_utc


class BatchService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.batch_repo = BatchRepository(session)
        self.line_repo = LineRepository(session)
        self.supplier_repo = SupplierRepository(session)
        self.audit_service = AuditService(session)

    async def create_batch(self, req: BatchCreateRequest, user_id: Optional[UUID] = None) -> BatchRecord:
        # Verify line exists
        line = await self.line_repo.get_by_id(req.line_id)
        if not line:
            raise EntityNotFoundException(f"Line '{req.line_id}' does not exist", "Line", req.line_id)

        # Verify supplier exists
        supplier = await self.supplier_repo.get_by_code(req.supplier_code)
        if not supplier:
            raise EntityNotFoundException(f"Supplier '{req.supplier_code}' does not exist", "Supplier", req.supplier_code)

        # Check existing batch
        existing = await self.batch_repo.get_by_id(req.batch_id)
        if existing:
            raise FabriScanException(f"Batch '{req.batch_id}' already exists", "BATCH_ALREADY_EXISTS", 409)

        batch = BatchRecord(
            batch_id=req.batch_id,
            line_id=req.line_id,
            supplier_code=req.supplier_code,
            material_grade=req.material_grade,
            status=BatchStatus.ACTIVE.value,
            start_time=now_utc(),
            total_inspected=0,
            total_defects=0,
            total_rejected=0
        )
        created = await self.batch_repo.create(batch)

        # Record audit event
        await self.audit_service.record_audit_event(
            event_type=AuditEventType.BATCH_STATE_CHANGED.value,
            action="CREATE_BATCH",
            resource_type="batch_record",
            resource_id=batch.batch_id,
            payload={
                "batch_id": batch.batch_id,
                "line_id": batch.line_id,
                "supplier_code": batch.supplier_code,
                "material_grade": batch.material_grade,
                "status": batch.status
            },
            user_id=user_id,
            batch_id=batch.batch_id
        )

        return created

    async def get_batch(self, batch_id: str) -> BatchRecord:
        batch = await self.batch_repo.get_by_id(batch_id)
        if not batch:
            raise EntityNotFoundException(f"Batch '{batch_id}' not found", "Batch", batch_id)
        return batch

    async def list_batches(
        self,
        supplier_code: Optional[str] = None,
        line_id: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 50,
        offset: int = 0
    ) -> Tuple[List[BatchRecord], int]:
        return await self.batch_repo.list_batches(
            supplier_code=supplier_code,
            line_id=line_id,
            status=status,
            limit=limit,
            offset=offset
        )

    async def close_batch(self, batch_id: str, user_id: Optional[UUID] = None) -> BatchRecord:
        batch = await self.get_batch(batch_id)
        batch.status = BatchStatus.CLOSED.value
        batch.end_time = now_utc()
        await self.session.flush()

        await self.audit_service.record_audit_event(
            event_type=AuditEventType.BATCH_STATE_CHANGED.value,
            action="CLOSE_BATCH",
            resource_type="batch_record",
            resource_id=batch.batch_id,
            payload={
                "batch_id": batch.batch_id,
                "status": batch.status,
                "total_inspected": batch.total_inspected,
                "total_defects": batch.total_defects,
                "total_rejected": batch.total_rejected
            },
            user_id=user_id,
            batch_id=batch.batch_id
        )
        return batch

    async def get_metrics(self, batch_id: str) -> BatchMetricsResponse:
        batch = await self.get_batch(batch_id)
        ftr = QualityService.calculate_ftr(batch.total_inspected, batch.total_rejected)
        ppm = QualityService.calculate_ppm(batch.total_inspected, batch.total_rejected)
        is_ncr = QualityService.is_ncr_triggered(ppm)

        # Look up debit note if generated
        dn_stmt = select(VendorDebitNote.debit_note_id).where(VendorDebitNote.batch_id == batch_id)
        dn_id = (await self.session.execute(dn_stmt)).scalar_one_or_none()

        return BatchMetricsResponse(
            batch_id=batch.batch_id,
            supplier_code=batch.supplier_code,
            line_id=batch.line_id,
            status=batch.status,
            total_inspected=batch.total_inspected,
            total_defects=batch.total_defects,
            total_rejected=batch.total_rejected,
            ftr_percent=ftr,
            ppm=ppm,
            is_non_conforming=is_ncr,
            debit_note_id=dn_id
        )
