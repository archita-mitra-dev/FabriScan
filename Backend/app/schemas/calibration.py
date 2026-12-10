"""Maruti FabriScan - Optical Spatial Calibration Schemas.
"""

from typing import Optional
from uuid import UUID
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class CalibrationUpdateRequest(BaseModel):
    camera_id: str = Field(..., max_length=64, description="Camera optical sensor ID, e.g. 'CAM_01'")
    station_id: str = Field(..., max_length=64, description="Station ID, e.g. 'STATION-MANESAR-PS04'")
    pixels_per_mm: float = Field(..., gt=0.0, description="Spatial calibration ratio K (pixels per millimeter)")
    change_reason: str = Field(..., min_length=5, description="Audited explanation for recalibration")


class CalibrationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    calibration_id: UUID
    camera_id: str
    station_id: str
    pixels_per_mm: float
    version: int
    status: str
    change_reason: Optional[str] = None
    effective_from: datetime
    created_at: datetime
