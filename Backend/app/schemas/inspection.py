"""Maruti FabriScan - Inspection Schemas.
Specification: MSIL-FS-SRS-2026-V1.0 Section 5.3.
"""

from typing import List, Optional
from uuid import UUID
from datetime import datetime
from pydantic import BaseModel, Field, field_validator, ConfigDict
from app.schemas.defect import DefectDetectionInput, DefectDetectionResponse
from app.utils.timestamps import to_utc


class InspectionRecordRequest(BaseModel):
    station_id: str = Field(..., description="Unique workstation identifier, e.g. 'STATION-MANESAR-PS04'")
    batch_id: str = Field(..., description="Active production batch identifier, e.g. 'BATCH-STEEL-TATA-9941A'")
    conveyor_speed_mps: float = Field(..., ge=0.0, description="Measured conveyor velocity in meters per second")
    defects_detected: List[DefectDetectionInput] = Field(
        default_factory=list,
        description="List of segmented defect instances"
    )
    rejection_actuated: bool = Field(..., description="Whether hardware pneumatic ejection was tripped")
    frame_timestamp: datetime = Field(..., description="High-resolution ISO acquisition timestamp")
    inspection_id: Optional[UUID] = Field(None, description="Optional client-side UUID for idempotency deduplication")
    panel_serial_id: Optional[str] = Field(None, min_length=1, max_length=128)
    frame_jpeg_base64: Optional[str] = Field(None, max_length=3_000_000, description="Captured JPEG, base64 encoded")
    mask_png_base64: Optional[str] = Field(None, max_length=3_000_000, description="Union binary segmentation mask PNG, base64 encoded")
    image_blob_uri: Optional[str] = Field(None, description="Legacy evidence URI reference")

    @field_validator("frame_timestamp", mode="before")
    @classmethod
    def ensure_utc_timestamp(cls, v: datetime) -> datetime:
        if isinstance(v, str):
            from datetime import datetime
            v = datetime.fromisoformat(v.replace("Z", "+00:00"))
        return to_utc(v)


class InspectionRecordResponse(BaseModel):
    status: str = Field("LOGGED", description="Log ingestion state")
    audit_uuid: UUID = Field(..., description="Cryptographic SHA-256 audit reference UUID")
    batch_current_ftr: float = Field(..., description="Calculated authoritative First Time Right yield percentage")
    line_action: str = Field(..., description="Prescribed production line control state")


class InspectionDetailResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    inspection_id: UUID
    timestamp: datetime
    batch_id: str
    station_id: str
    panel_serial_id: Optional[str] = None
    conveyor_speed_mps: float
    rejection_actuated: bool
    rejection_decision: bool = False
    overall_severity: str
    total_defects_count: int
    image_blob_uri: Optional[str] = None
    sha256_hash: str
    created_at: datetime
    defects: List[DefectDetectionResponse] = []


class InspectionOverrideRequest(BaseModel):
    reason: str = Field(..., min_length=5, description="Audited operational reason for supervisor override")
    override_decision: str = Field("PASS", description="Override decision: PASS or REJECT")


class InspectionFilterParams(BaseModel):
    batch_id: Optional[str] = None
    station_id: Optional[str] = None
    defect_class: Optional[str] = None
    severity: Optional[str] = None
    is_rejected: Optional[bool] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
