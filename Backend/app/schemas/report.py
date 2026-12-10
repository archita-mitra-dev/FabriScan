"""Maruti FabriScan - Quality & Debit Note Report Schemas.
Specification: MSIL-FS-SRS-2026-V1.0 Sections 4.5, 5.3.
"""

from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel, ConfigDict


class DebitNoteResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    debit_note_id: str
    batch_id: str
    supplier_code: str
    defect_rate_ppm: float
    threshold_ppm: float
    total_inspected: int
    total_rejected: int
    penalty_amount: float
    status: str
    sha256_hash: str
    pdf_path: Optional[str] = None
    created_at: datetime


class NCRSummaryItem(BaseModel):
    defect_class: str
    severity: str
    count: int
    total_surface_area_mm2: float
