"""Maruti FabriScan - Vendor Debit Note and Actuator Rejection Event Models.
Specification: MSIL-FS-SRS-2026-V1.0 Sections 4.4, 4.5, 7.1.
"""

import uuid
from datetime import datetime
from typing import Optional, TYPE_CHECKING
from sqlalchemy import String, Integer, Numeric, DateTime, ForeignKey, Text, BigInteger, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.utils.timestamps import now_utc

if TYPE_CHECKING:
    from app.models.batch import BatchRecord
    from app.models.supplier import Supplier


class VendorDebitNote(Base):
    __tablename__ = "vendor_debit_notes"

    debit_note_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    batch_id: Mapped[str] = mapped_column(String(64), ForeignKey("batch_records.batch_id"), nullable=False, index=True)
    supplier_code: Mapped[str] = mapped_column(String(32), ForeignKey("suppliers.supplier_code"), nullable=False, index=True)
    defect_rate_ppm: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    threshold_ppm: Mapped[float] = mapped_column(Numeric(12, 2), default=50.00, nullable=False)
    total_inspected: Mapped[int] = mapped_column(Integer, nullable=False)
    total_rejected: Mapped[int] = mapped_column(Integer, nullable=False)
    penalty_amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="GENERATED", nullable=False)
    pdf_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, nullable=False)

    # Relationships
    batch: Mapped["BatchRecord"] = relationship("BatchRecord", back_populates="debit_notes")
    supplier: Mapped["Supplier"] = relationship("Supplier", back_populates="debit_notes")


class RejectionEvent(Base):
    __tablename__ = "rejection_events"

    command_id: Mapped[str] = mapped_column(String(64), primary_key=True)  # e.g., 'REJ-20261008-000184'
    line_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    station_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    inspection_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    command: Mapped[str] = mapped_column(String(64), default="TRIGGER_PNEUMATIC_EJECTOR", nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer, default=250, nullable=False)
    timestamp_us: Mapped[int] = mapped_column(BigInteger, nullable=False)
    state: Mapped[str] = mapped_column(String(32), default="DISPATCHED", nullable=False)
    gateway_type: Mapped[str] = mapped_column(String(32), default="mock", nullable=False)
    acknowledged_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, nullable=False)
