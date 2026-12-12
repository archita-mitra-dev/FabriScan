"""Maruti FabriScan - Test Configuration and Fixtures.
Provides isolated in-memory test database, test HTTP clients, and operational persona JWT tokens.
"""

import pytest
import pytest_asyncio
from typing import AsyncGenerator
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

from app.models.base import Base
from app.models.plant_line import PlantLine
from app.models.supplier import Supplier
from app.models.batch import BatchRecord
from app.models.user import User
from app.models.calibration import CalibrationConfig
from app.database.session import get_db
from app.main import app
from app.core.security import hash_password, create_access_token
from app.core.constants import UserRole, BatchStatus, LineStatus
from app.utils.timestamps import now_utc
from app.actuator.state_machine import actuator_coordinator
from app.actuator.mock_gateway import MockActuatorGateway

# Isolated in-memory async SQLite test engine
TEST_DB_URL = "sqlite+aiosqlite:///:memory:"

test_engine = create_async_engine(
    TEST_DB_URL,
    connect_args={"check_same_thread": False}
)

TestSessionLocal = async_sessionmaker(
    bind=test_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False
)


@pytest_asyncio.fixture(scope="function")
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """Creates a fresh isolated database schema for each test function."""
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with TestSessionLocal() as session:
        # Override the actuator gateway with a fresh mock gateway
        actuator_coordinator.gateway = MockActuatorGateway()
        actuator_coordinator.reset_emergency_stop()

        yield session
        await session.rollback()

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture(scope="function")
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """Provides an authenticated/configured AsyncClient for FastAPI testing."""
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac

    app.dependency_overrides.clear()


@pytest_asyncio.fixture(scope="function")
async def seed_data(db_session: AsyncSession):
    """Seeds baseline plant line, supplier, batch, calibration, and test users."""
    # 1. Line
    line = PlantLine(
        line_id="LINE_04",
        plant_code="MANESAR_PLANT_1",
        station_name="PRESS_SHOP_STATION_04",
        is_active=True,
        # Inspection workflow tests start after a simulated safety-controller
        # heartbeat. Dedicated interlock tests reset this to unconfirmed.
        runtime_status=LineStatus.RUNNING.value,
        safety_reason="TEST_FIXTURE_HEARTBEAT",
        safety_updated_at=now_utc(),
    )
    db_session.add(line)

    # 2. Supplier
    supplier = Supplier(
        supplier_code="TATA_STEEL_BOKARO",
        supplier_name="Tata Steel Limited - Bokaro Works",
        contact_email="qa.bokaro@tatasteel.com",
        is_active=True
    )
    db_session.add(supplier)

    # 3. Active Batch
    batch = BatchRecord(
        batch_id="BATCH-STEEL-TATA-9941A",
        line_id="LINE_04",
        supplier_code="TATA_STEEL_BOKARO",
        material_grade="EDD_HIGH_TENSILE",
        status=BatchStatus.ACTIVE.value,
        start_time=now_utc(),
        total_inspected=0,
        total_defects=0,
        total_rejected=0
    )
    db_session.add(batch)

    # 4. Users
    admin_user = User(
        username="admin_test",
        email="admin_test@maruti.co.in",
        password_hash=hash_password("Admin@123"),
        full_name="Admin Test",
        role=UserRole.SYSTEM_ADMINISTRATOR.value,
        is_active=True
    )
    supervisor_user = User(
        username="supervisor_test",
        email="super_test@maruti.co.in",
        password_hash=hash_password("Super@123"),
        full_name="Supervisor Test",
        role=UserRole.PLANT_QA_SUPERVISOR.value,
        is_active=True
    )
    inspector_user = User(
        username="inspector_test",
        email="insp_test@maruti.co.in",
        password_hash=hash_password("Insp@123"),
        full_name="Inspector Test",
        role=UserRole.LINE_QC_INSPECTOR.value,
        is_active=True
    )
    supplier_user = User(
        username="tata_qa_test",
        email="tata_test@tatasteel.com",
        password_hash=hash_password("Tata@123"),
        full_name="Tata QA Test",
        role=UserRole.SUPPLIER_QA.value,
        supplier_code="TATA_STEEL_BOKARO",
        is_active=True
    )
    db_session.add_all([admin_user, supervisor_user, inspector_user, supplier_user])

    # 5. Calibration
    cal = CalibrationConfig(
        camera_id="CAM_01",
        station_id="STATION-MANESAR-PS04",
        pixels_per_mm=12.42,
        version=1,
        status="ACTIVE",
        change_reason="Factory baseline calibration",
        effective_from=now_utc()
    )
    db_session.add(cal)

    await db_session.flush()

    return {
        "line": line,
        "supplier": supplier,
        "batch": batch,
        "admin": admin_user,
        "supervisor": supervisor_user,
        "inspector": inspector_user,
        "supplier_user": supplier_user,
        "calibration": cal
    }


@pytest.fixture
def auth_headers(seed_data):
    """Provides authorization headers for each persona."""
    tokens = {}
    for role_key, user in [
        ("admin", seed_data["admin"]),
        ("supervisor", seed_data["supervisor"]),
        ("inspector", seed_data["inspector"]),
        ("supplier", seed_data["supplier_user"]),
    ]:
        token = create_access_token(
            user_id=str(user.user_id),
            username=user.username,
            role=user.role,
            supplier_code=user.supplier_code
        )
        tokens[role_key] = {"Authorization": f"Bearer {token}"}
    return tokens
