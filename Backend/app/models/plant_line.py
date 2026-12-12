"""Maruti FabriScan - Plant Line Model.
Specification: MSIL-FS-SRS-2026-V1.0 Section 7.2.
"""

from datetime import datetime
from typing import List, TYPE_CHECKING
from sqlalchemy import String, Boolean, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.utils.timestamps import now_utc

if TYPE_CHECKING:
    from app.models.batch import BatchRecord


class PlantLine(Base):
    __tablename__ = "plant_lines"

    line_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    plant_code: Mapped[str] = mapped_column(String(16), nullable=False)  # e.g., 'MANESAR_PLANT_1'
    station_name: Mapped[str] = mapped_column(String(64), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    runtime_status: Mapped[str] = mapped_column(
        String(32), default="LINE_INTERRUPT_WARNING", server_default="LINE_INTERRUPT_WARNING", nullable=False
    )
    safety_reason: Mapped[str] = mapped_column(
        String(64), default="STARTUP_UNCONFIRMED", server_default="STARTUP_UNCONFIRMED", nullable=False
    )
    safety_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, nullable=False)

    # Relationships
    batches: Mapped[List["BatchRecord"]] = relationship("BatchRecord", back_populates="line")
