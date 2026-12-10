"""Maruti FabriScan - Material Batch Master Model.
Specification: MSIL-FS-SRS-2026-V1.0 Section 7.2.
"""

from datetime import datetime
from typing import List, Optional, TYPE_CHECKING
from sqlalchemy import String, Integer, DateTime, ForeignKey, CheckConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.utils.timestamps import now_utc

if TYPE_CHECKING:
    from app.models.plant_line import PlantLine
    from app.models.supplier import Supplier
    from app.models.inspection import InspectionLog
    from app.models.rejection import VendorDebitNote


class BatchRecord(Base):
    __tablename__ = "batch_records"

    batch_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    line_id: Mapped[str] = mapped_column(String(32), ForeignKey("plant_lines.line_id"), nullable=False, index=True)
    supplier_code: Mapped[str] = mapped_column(String(32), ForeignKey("suppliers.supplier_code"), nullable=False, index=True)
    material_grade: Mapped[str] = mapped_column(String(32), nullable=False)  # e.g., 'EDD_HIGH_TENSILE'
    status: Mapped[str] = mapped_column(String(16), default="ACTIVE", nullable=False)
    start_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, nullable=False)
    end_time: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Persisted transaction-safe counters
    total_inspected: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_defects: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_rejected: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, nullable=False)

    __table_args__ = (
        CheckConstraint("total_inspected >= 0", name="ck_batch_total_inspected_positive"),
        CheckConstraint("total_defects >= 0", name="ck_batch_total_defects_positive"),
        CheckConstraint("total_rejected >= 0", name="ck_batch_total_rejected_positive"),
        CheckConstraint("total_rejected <= total_inspected", name="ck_batch_rejected_lte_inspected"),
    )

    # Relationships
    line: Mapped["PlantLine"] = relationship("PlantLine", back_populates="batches")
    supplier: Mapped["Supplier"] = relationship("Supplier", back_populates="batches")
    inspections: Mapped[List["InspectionLog"]] = relationship("InspectionLog", back_populates="batch")
    debit_notes: Mapped[List["VendorDebitNote"]] = relationship("VendorDebitNote", back_populates="batch")
