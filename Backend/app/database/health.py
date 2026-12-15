"""Maruti FabriScan - Database Health Check Utilities.
"""

from typing import Dict, Any
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.logging import logger


async def check_database_health(session: AsyncSession) -> Dict[str, Any]:
    """Executes a ping query and determines TimescaleDB availability."""
    try:
        result = await session.execute(text("SELECT 1;"))
        scalar = result.scalar()
        is_healthy = scalar == 1

        # TimescaleDB is optional; Render's managed PostgreSQL does not expose
        # its catalog. Check the standard extension catalog before querying it.
        timescale_active = False
        bind = session.get_bind()
        if bind.dialect.name == "postgresql":
            extension = await session.execute(text(
                "SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'timescaledb')"
            ))
            if extension.scalar():
                hypertable = await session.execute(text(
                    "SELECT EXISTS (SELECT 1 FROM _timescaledb_catalog.hypertable "
                    "WHERE table_name = 'inspection_logs')"
                ))
                timescale_active = bool(hypertable.scalar())

        return {
            "status": "healthy" if is_healthy else "unhealthy",
            "connected": is_healthy,
            "timescaledb_hypertable_active": timescale_active
        }
    except Exception as e:
        logger.error("Database health check failed: %s", e)
        return {
            "status": "unhealthy",
            "connected": False,
            "error": str(e)
        }
