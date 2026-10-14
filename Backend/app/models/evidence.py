"Captured inspection frame and union segmentation mask, stored with immutable digests."""

import uuid
from datetime import datetime
from sqlalchemy import DateTime, LargeBinary, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base
from app.utils.timestamps import now_utc
class InspectionEvidence(Base):
    __tablename__ = "inspection_evidence"

    inspection_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    frame_jpeg: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    mask_png: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    frame_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    mask_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, nullable=False)
