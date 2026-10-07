"""Maruti FabriScan - Batch Schemas.
"""

from typing import Optional
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class BatchCreateRequest(BaseModel):
    batch_id: str = Field(..., min_length=3, max_length=64, description="Unique batch ID, e.g. 'BATCH-STEEL-TATA-9941A'")
    line_id: str = Field(..., description="Target production line ID, e.g. 'LINE_04'")
    supplier_code: str = Field(..., description="Supplying vendor code, e.g. 'TATA_STEEL_BOKARO'")
    material_grade: str = Field(..., description="Sheet metal specification, e.g. 'EDD_HIGH_TENSILE'")


class BatchResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    batch_id: str
    line_id: str
    supplier_code: str
    material_grade: str
    status: str
    start_time: datetime
    end_time: Optional[datetime] = None
    total_inspected: int
    total_defects: int
    total_rejected: int
    ftr_percent: float
    ppm: float
    created_at: datetime


class BatchMetricsResponse(BaseModel):
    batch_id: str
    supplier_code: str
    line_id: str
    status: str
    total_inspected: int
    total_defects: int
    total_rejected: int
    ftr_percent: float
    ppm: float
    is_non_conforming: bool  # True if PPM > 50.0
    debit_note_id: Optional[str] = None
