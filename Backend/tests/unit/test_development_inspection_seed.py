import pytest
from sqlalchemy import func, select

from app.core.lifecycle import seed_development_inspection_data
from app.models.batch import BatchRecord
from app.models.calibration import CalibrationConfig
from app.models.plant_line import PlantLine
from app.models.supplier import Supplier


@pytest.mark.asyncio
async def test_development_inspection_seed_is_idempotent(db_session):
    await seed_development_inspection_data(db_session)
    await db_session.commit()
    await seed_development_inspection_data(db_session)
    await db_session.commit()

    assert await db_session.scalar(select(func.count()).select_from(PlantLine)) == 1
    assert await db_session.scalar(select(func.count()).select_from(Supplier)) == 1
    assert await db_session.scalar(select(func.count()).select_from(BatchRecord)) == 1
    assert await db_session.scalar(select(func.count()).select_from(CalibrationConfig)) == 1

    batch = await db_session.get(BatchRecord, "BATCH-2026-10-A")
    assert batch is not None
    assert batch.status == "ACTIVE"
