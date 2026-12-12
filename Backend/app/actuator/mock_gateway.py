"""Maruti FabriScan - Mock Industrial Actuator Gateway.
Used for deterministic development, testing, and air-gapped simulation without physical PLC hardware.
"""

import time
import uuid
import asyncio
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone

from app.actuator.base import ActuatorGateway
from app.core.logging import logger


class MockActuatorGateway(ActuatorGateway):
    """In-memory mock industrial actuator simulating pneumatic reject solenoid signals."""

    def __init__(self, simulate_latency_ms: float = 2.0, simulate_failure: bool = False):
        self.simulate_latency_ms = simulate_latency_ms
        self.simulate_failure = simulate_failure
        self._connected = True
        self.command_history: List[Dict[str, Any]] = []

    async def connect(self) -> bool:
        self._connected = True
        logger.info("MockActuatorGateway connected")
        return True

    async def disconnect(self) -> None:
        self._connected = False
        logger.info("MockActuatorGateway disconnected")

    def is_connected(self) -> bool:
        return self._connected

    async def trigger_rejection(
        self,
        line_id: str,
        duration_ms: int = 250,
        command_id: Optional[str] = None
    ) -> Dict[str, Any]:
        if not self._connected:
            raise RuntimeError("Actuator gateway is disconnected")

        if self.simulate_latency_ms > 0:
            await asyncio.sleep(self.simulate_latency_ms / 1000.0)

        cid = command_id or f"MOCK-REJ-{uuid.uuid4().hex[:12]}"
        timestamp_us = int(time.time() * 1_000_000)

        if self.simulate_failure:
            record = {
                "command_id": cid,
                "command": "TRIGGER_PNEUMATIC_EJECTOR",
                "line_id": line_id,
                "duration_ms": duration_ms,
                "timestamp_us": timestamp_us,
                "status": "FAILED",
                "error": "Simulated hardware actuator fault",
                "acknowledged": False,
                "physical_acknowledged": False,
                "simulated": True
            }
            self.command_history.append(record)
            logger.error("Mock actuator rejection FAILED for line %s", line_id)
            return record

        record = {
            "command_id": cid,
            "command": "TRIGGER_PNEUMATIC_EJECTOR",
            "line_id": line_id,
            "duration_ms": duration_ms,
            "timestamp_us": timestamp_us,
            "status": "ACKNOWLEDGED",
            "acknowledged": True,
            "physical_acknowledged": False,
            "simulated": True
        }
        self.command_history.append(record)
        logger.info("Mock actuator rejection dispatched: line=%s, duration=%dms, cid=%s", line_id, duration_ms, cid)
        return record

    async def health_check(self) -> Dict[str, Any]:
        return {
            "status": "healthy" if self._connected else "disconnected",
            "gateway_type": "mock",
            "connected": self._connected,
            "total_commands_executed": len(self.command_history),
            "simulate_failure": self.simulate_failure
        }

    def clear_history(self) -> None:
        self.command_history.clear()
