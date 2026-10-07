"""Maruti FabriScan - Reports & Vendor Debit Note API Endpoints.
Specification: MSIL-FS-SRS-2026-V1.0 Section 5.3: GET /api/v1/reports/non-conformance/{batch_id}.
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, Query, Response, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database.session import get_db
from app.services.report_service import ReportService
from app.models.rejection import VendorDebitNote
from app.schemas.report import DebitNoteResponse
from app.core.security import get_current_user, AuthenticatedUser
from app.core.constants import UserRole

router = APIRouter(prefix="/reports", tags=["Reports & Debit Notes"])


@router.get(
    "/non-conformance/{batch_id}",
    summary="Download Non-Conformance Report (NCR) / Debit Note PDF",
    description="Generates and streams official ISO/IATF 16949-compliant debit note PDF with defect statistics and SHA-256 digest."
)
async def download_ncr_report(
    batch_id: str,
    db: AsyncSession = Depends(get_db)
):
    """Streams binary PDF with Content-Disposition attachment header as mandated by SRS Section 5.3."""
    report_service = ReportService(db)
    pdf_bytes, filename = await report_service.generate_ncr_pdf(batch_id)

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"attachment; filename={filename}"
        }
    )


@router.get(
    "/debit-notes",
    response_model=List[DebitNoteResponse],
    summary="List all generated vendor debit notes"
)
async def list_debit_notes(
    supplier_code: Optional[str] = Query(None),
    current_user: Optional[AuthenticatedUser] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    stmt = select(VendorDebitNote).order_by(VendorDebitNote.created_at.desc())

    # Enforce supplier scope
    if current_user and current_user.role == UserRole.SUPPLIER_QA.value:
        if current_user.supplier_code:
            stmt = stmt.where(VendorDebitNote.supplier_code == current_user.supplier_code)
    elif supplier_code:
        stmt = stmt.where(VendorDebitNote.supplier_code == supplier_code)

    result = await db.execute(stmt)
    return [DebitNoteResponse.model_validate(dn) for dn in result.scalars().all()]
