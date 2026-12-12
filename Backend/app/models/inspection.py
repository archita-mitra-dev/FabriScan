"""Maruti FabriScan - Inspection Log Time-Series Model.
Specification: MSIL-FS-SRS-2026-V1.0 Section 7.2.
Compatible with TimescaleDB Hypertable partitioning on 'timestamp'.
"""

import uuid
from datetime import datetime
from typing import List, Optional, TYPE_CHECKING
from sqlalchemy import String, Integer, Numeric, Boolean, DateTime, ForeignKey, Text, CheckConstraint, Index, PrimaryKeyConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.utils.timestamps import now_utc

if TYPE_CHECKING:
    from app.models.batch import BatchRecord
    from app.models.defect import InspectionDefect


class InspectionLog(Base):
    __tablename__ = "inspection_logs"

    inspection_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        default=uuid.uuid4,
        nullable=False
    )
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    batch_id: Mapped[str] = mapped_column(String(64), ForeignKey("batch_records.batch_id"), nullable=False, index=True)
    station_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    panel_serial_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    conveyor_speed_mps: Mapped[float] = mapped_column(Numeric(6, 3), nullable=False)
    rejection_actuated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    rejection_decision: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    overall_severity: Mapped[str] = mapped_column(String(16), default="NONE", nullable=False, index=True)
    total_defects_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    image_blob_uri: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, nullable=False)

    __table_args__ = (
        # TimescaleDB requires unique constraints / PKs to include the partitioning column 'timestamp'
        PrimaryKeyConstraint("inspection_id", "timestamp", name="pk_inspection_logs"),
        CheckConstraint("conveyor_speed_mps >= 0", name="ck_inspection_conveyor_speed_non_negative"),
        CheckConstraint("total_defects_count >= 0", name="ck_inspection_total_defects_non_negative"),
        Index("ix_inspection_logs_batch_timestamp", "batch_id", "timestamp"),
        Index("ix_inspection_logs_station_timestamp", "station_id", "timestamp"),
        Index("ix_inspection_logs_severity_timestamp", "overall_severity", "timestamp"),
    )

    # Relationships
    batch: Mapped["BatchRecord"] = relationship("BatchRecord", back_populates="inspections")
    defects: Mapped[List["InspectionDefect"]] = relationship(
        "InspectionDefect",
        back_populates="inspection",
        cascade="all, delete-orphan",
        primaryjoin="InspectionLog.inspection_id == foreign(InspectionDefect.inspection_id)"
    )
