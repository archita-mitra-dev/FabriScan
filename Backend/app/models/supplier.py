"""Maruti FabriScan - Supplier Model.
"""

from datetime import datetime
from typing import List, Optional, TYPE_CHECKING
from sqlalchemy import String, Boolean, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.utils.timestamps import now_utc

if TYPE_CHECKING:
    from app.models.batch import BatchRecord
    from app.models.rejection import VendorDebitNote


class Supplier(Base):
    __tablename__ = "suppliers"

    supplier_code: Mapped[str] = mapped_column(String(32), primary_key=True)  # e.g., 'TATA_STEEL_BOKARO'
    supplier_name: Mapped[str] = mapped_column(String(128), nullable=False)
    contact_email: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, nullable=False)

    # Relationships
    batches: Mapped[List["BatchRecord"]] = relationship("BatchRecord", back_populates="supplier")
    debit_notes: Mapped[List["VendorDebitNote"]] = relationship("VendorDebitNote", back_populates="supplier")
