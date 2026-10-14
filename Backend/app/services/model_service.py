"""Maruti FabriScan - Model Metadata Registry Service.
Coordinates with Archita's AI/models/ registry without duplicating model binaries.
Specification: MSIL-FS-SRS-2026-V1.0 Sections 4.2, 8.1.
"""

import json
from pathlib import Path
from typing import List, Optional, Dict, Any
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.model_registry import ModelMetadataRecord
from app.services.audit_service import AuditService
from app.core.config import settings
from app.core.constants import AuditEventType
from app.core.exceptions import EntityNotFoundException
from app.utils.timestamps import now_utc
from app.core.logging import logger


class ModelService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.audit_service = AuditService(session)

    @staticmethod
    def get_model_root() -> Path:
        model_root = Path(settings.MODEL_REGISTRY_PATH)
        if not model_root.is_absolute():
            model_root = (Path(__file__).parent.parent.parent / model_root).resolve()
        return model_root.resolve()

    async def sync_ai_models_from_disk(self) -> List[ModelMetadataRecord]:
        """Reads metadata from AI/models/ without modifying or copying binary files."""
        model_root = self.get_model_root()

        registry_file = model_root / "registry.json"
        if not registry_file.exists():
            logger.warning("AI model registry file not found at %s", registry_file)
            return []

        try:
            reg_data = json.loads(registry_file.read_text(encoding="utf-8"))
            active_version = reg_data.get("active")
            models_dict = reg_data.get("models", {})

            synced_records = []
            for version_key, info in models_dict.items():
                # Check package metadata
                pkg_dir = model_root / info.get("packagePath", version_key).split("/")[-1]
                meta_file = pkg_dir / "metadata.json"

                checksum = ""
                chk_file = pkg_dir / "checksum.sha256"
                if chk_file.exists():
                    checksum = chk_file.read_text().strip().split()[0]

                conf_thresh = 0.40
                iou_thresh = 0.45
                mask_thresh = 0.50

                if meta_file.exists():
                    meta = json.loads(meta_file.read_text(encoding="utf-8"))
                    checksum = checksum or meta.get("checksum_sha256", "")
                    conf_thresh = meta.get("confidence_threshold", conf_thresh)
                    iou_thresh = meta.get("iou_threshold", iou_thresh)
                    mask_thresh = meta.get("mask_threshold", mask_thresh)

                # Upsert into database
                stmt = select(ModelMetadataRecord).where(ModelMetadataRecord.model_version == version_key)
                existing = (await self.session.execute(stmt)).scalar_one_or_none()

                status = "ACTIVE" if version_key == active_version else "INACTIVE"

                if not existing:
                    record = ModelMetadataRecord(
                        model_version=version_key,
                        model_name=f"FabriScan {info.get('architecture', 'YOLOv8-Seg')} ({info.get('quantization', 'INT8')})",
                        architecture=info.get("architecture", "YOLOv8-Seg"),
                        quantization=info.get("quantization", "INT8"),
                        checksum_sha256=checksum,
                        status=status,
                        confidence_threshold=conf_thresh,
                        iou_threshold=iou_thresh,
                        mask_threshold=mask_thresh,
                        activated_at=now_utc(),
                        created_at=now_utc()
                    )
                    self.session.add(record)
                    synced_records.append(record)
                else:
                    existing.status = status
                    existing.checksum_sha256 = checksum or existing.checksum_sha256
                    synced_records.append(existing)

            await self.session.flush()
            return synced_records

        except Exception as e:
            logger.error("Failed to sync AI model registry: %s", e)
            return []

    async def list_models(self) -> List[ModelMetadataRecord]:
        # Sync on read to ensure fresh state
        await self.sync_ai_models_from_disk()
        stmt = select(ModelMetadataRecord).order_by(ModelMetadataRecord.created_at.desc())
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
