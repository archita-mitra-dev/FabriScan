"""Maruti FabriScan - Defect Input and Response Schemas.
Specification: MSIL-FS-SRS-2026-V1.0 Section 5.3.
"""

from typing import List, Optional
from uuid import UUID
from datetime import datetime
from pydantic import BaseModel, Field, field_validator, ConfigDict
from app.core.constants import DefectClass, SeverityLevel


class DefectDetectionInput(BaseModel):
    defect_class: str = Field(..., description="Defect classification from the 6 supported classes")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Inference confidence score [0.0, 1.0]")
    surface_area_mm2: float = Field(..., ge=0.0, description="Quantified physical defect area in mm²")
    severity: str = Field(..., description="Severity level: MINOR, MAJOR, CRITICAL")
    bbox_normalized: List[float] = Field(
        ...,
        min_length=4,
        max_length=4,
        description="Normalized bounding box coordinates [x, y, width, height] in [0.0, 1.0]"
    )

    @field_validator("defect_class")
    @classmethod
    def validate_defect_class(cls, v: str) -> str:
        valid_classes = {c.value for c in DefectClass}
        if v not in valid_classes:
            raise ValueError(f"Invalid defect class '{v}'. Must be one of: {sorted(valid_classes)}")
        return v

    @field_validator("severity")
    @classmethod
    def validate_severity(cls, v: str) -> str:
        valid_severities = {s.value for s in SeverityLevel}
        if v not in valid_severities:
            raise ValueError(f"Invalid severity '{v}'. Must be one of: {sorted(valid_severities)}")
        return v

    @field_validator("bbox_normalized")
    @classmethod
    def validate_bbox(cls, v: List[float]) -> List[float]:
        for coord in v:
            if coord < 0.0 or coord > 1.0:
                raise ValueError(f"Bounding box coordinates must be normalized within [0.0, 1.0], got {coord}")
        return v


class DefectDetectionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    defect_id: UUID
    defect_class: str
    confidence: float
    surface_area_mm2: float
    severity: str
    bbox_x: Optional[float] = None
    bbox_y: Optional[float] = None
    bbox_w: Optional[float] = None
    bbox_h: Optional[float] = None
    created_at: datetime
