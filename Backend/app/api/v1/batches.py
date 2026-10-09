"""Maruti FabriScan - Material Batch API Endpoints.
Specification: MSIL-FS-SRS-2026-V1.0 Section 7.1, 7.2.
"""

from typing import Optional
from uuid import UUID
from fastapi import APIRouter, Depends, Query, status, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.session import get_db
from app.services.batch_service import BatchService
from app.schemas.batch import (
    BatchCreateRequest,
    BatchResponse,
    BatchMetricsResponse
)
from app.utils.pagination import PaginatedResponse
from app.core.security import get_current_user, require_inspector_or_above, AuthenticatedUser
from app.core.constants import UserRole
from app.services.quality_service import QualityService

router = APIRouter(prefix="/batches", tags=["Batches"])


@router.post(
    "",
    response_model=BatchResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create and start new material production batch"
)
async def create_batch(
    payload: BatchCreateRequest,
    current_user: AuthenticatedUser = Depends(require_inspector_or_above),
    db: AsyncSession = Depends(get_db)
):
    service = BatchService(db)
    batch = await service.create_batch(payload, user_id=UUID(current_user.user_id))
    ftr = QualityService.calculate_ftr(batch.total_inspected, batch.total_rejected)
    ppm = QualityService.calculate_ppm(batch.total_inspected, batch.total_rejected)
    return BatchResponse(
        batch_id=batch.batch_id,
        line_id=batch.line_id,
        supplier_code=batch.supplier_code,
        material_grade=batch.material_grade,
        status=batch.status,
        start_time=batch.start_time,
        end_time=batch.end_time,
        total_inspected=batch.total_inspected,
        total_defects=batch.total_defects,
        total_rejected=batch.total_rejected,
        ftr_percent=ftr,
        ppm=ppm,
        created_at=batch.created_at
    )


@router.get(
    "",
    response_model=PaginatedResponse[BatchResponse],
    summary="List production batches with optional supplier and line filtering"
)
async def list_batches(
    line_id: Optional[str] = Query(None),
    supplier_code: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    current_user: Optional[AuthenticatedUser] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    # Enforce supplier scope if role is SUPPLIER_QA
    effective_supplier = supplier_code
    if current_user and current_user.role == UserRole.SUPPLIER_QA.value:
        effective_supplier = current_user.supplier_code

    service = BatchService(db)
    items, total = await service.list_batches(
        supplier_code=effective_supplier,
        line_id=line_id,
        status=status,
        limit=limit,
        offset=offset
    )

    result_items = []
    for b in items:
        ftr = QualityService.calculate_ftr(b.total_inspected, b.total_rejected)
        ppm = QualityService.calculate_ppm(b.total_inspected, b.total_rejected)
        result_items.append(BatchResponse(
            batch_id=b.batch_id,
            line_id=b.line_id,
            supplier_code=b.supplier_code,
            material_grade=b.material_grade,
            status=b.status,
            start_time=b.start_time,
            end_time=b.end_time,
            total_inspected=b.total_inspected,
            total_defects=b.total_defects,
            total_rejected=b.total_rejected,
            ftr_percent=ftr,
            ppm=ppm,
            created_at=b.created_at
        ))

    return PaginatedResponse(
        items=result_items,
        total=total,
        limit=limit,
        offset=offset,
        has_more=(offset + len(items)) < total
    )


@router.get(
    "/{batch_id}",
    response_model=BatchResponse,
    summary="Get single batch master record"
)
async def get_batch(
    batch_id: str,
    current_user: Optional[AuthenticatedUser] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    service = BatchService(db)
    b = await service.get_batch(batch_id)

    # Scoping check for supplier QA
    if current_user and current_user.role == UserRole.SUPPLIER_QA.value:
        if current_user.supplier_code and b.supplier_code != current_user.supplier_code:
            raise HTTPException(status_code=403, detail="Access to other vendor batches is unauthorized")

    ftr = QualityService.calculate_ftr(b.total_inspected, b.total_rejected)
    ppm = QualityService.calculate_ppm(b.total_inspected, b.total_rejected)
    return BatchResponse(
        batch_id=b.batch_id,
        line_id=b.line_id,
        supplier_code=b.supplier_code,
        material_grade=b.material_grade,
        status=b.status,
        start_time=b.start_time,
        end_time=b.end_time,
        total_inspected=b.total_inspected,
        total_defects=b.total_defects,
        total_rejected=b.total_rejected,
        ftr_percent=ftr,
        ppm=ppm,
        created_at=b.created_at
    )


@router.post(
    "/{batch_id}/close",
    response_model=BatchResponse,
    summary="Conclude and close active production batch"
)
async def close_batch(
    batch_id: str,
    current_user: AuthenticatedUser = Depends(require_inspector_or_above),
    db: AsyncSession = Depends(get_db)
):
    service = BatchService(db)
    b = await service.close_batch(batch_id, user_id=UUID(current_user.user_id))
    ftr = QualityService.calculate_ftr(b.total_inspected, b.total_rejected)
    ppm = QualityService.calculate_ppm(b.total_inspected, b.total_rejected)
    return BatchResponse(
        batch_id=b.batch_id,
        line_id=b.line_id,
        supplier_code=b.supplier_code,
        material_grade=b.material_grade,
        status=b.status,
        start_time=b.start_time,
        end_time=b.end_time,
        total_inspected=b.total_inspected,
        total_defects=b.total_defects,
        total_rejected=b.total_rejected,
        ftr_percent=ftr,
        ppm=ppm,
        created_at=b.created_at
    )


@router.get(
    "/{batch_id}/metrics",
    response_model=BatchMetricsResponse,
    summary="Retrieve rolling FTR, running PPM, and non-conformance status"
)
async def get_batch_metrics(
    batch_id: str,
    db: AsyncSession = Depends(get_db)
):
    service = BatchService(db)
    return await service.get_metrics(batch_id)
