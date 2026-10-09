"""Maruti FabriScan - AI Model Registry Metadata Model.
Tracks deployed ONNX models and thresholds without duplicating binary artifacts from AI/models/.
"""

from datetime import datetime
from typing import Optional
from sqlalchemy import String, Numeric, DateTime
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.utils.timestamps import now_utc


class ModelMetadataRecord(Base):
    __tablename__ = "model_registry"

    model_version: Mapped[str] = mapped_column(String(64), primary_key=True)  # e.g., 'FS-SEG-1.0.0'
    model_name: Mapped[str] = mapped_column(String(128), nullable=False)
    architecture: Mapped[str] = mapped_column(String(64), default="YOLOv8-Seg", nullable=False)
    quantization: Mapped[str] = mapped_column(String(32), default="INT8", nullable=False)
    checksum_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="ACTIVE", nullable=False)  # ACTIVE, INACTIVE, DEPRECATED
    confidence_threshold: Mapped[float] = mapped_column(Numeric(4, 2), default=0.40, nullable=False)
    iou_threshold: Mapped[float] = mapped_column(Numeric(4, 2), default=0.45, nullable=False)
    mask_threshold: Mapped[float] = mapped_column(Numeric(4, 2), default=0.50, nullable=False)
    activated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, nullable=False)
