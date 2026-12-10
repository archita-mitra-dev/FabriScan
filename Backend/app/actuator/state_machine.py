"""Maruti FabriScan - Actuator Safety Interlock & State Machine.
Ensures command idempotency, safety validation, and deterministic transitions.
"""

import time
import uuid
from typing import Dict, Any, Optional
from collections import OrderedDict

from app.actuator.base import ActuatorGateway
from app.actuator.mock_gateway import MockActuatorGateway
from app.actuator.websocket_gateway import WebSocketActuatorGateway
from app.actuator.plc_gateway import PLCActuatorGateway
from app.core.constants import ActuatorState
from app.core.config import settings
from app.core.exceptions import ActuatorSafetyException
from app.core.logging import logger


class ActuatorStateMachine:
    """Manages rejection actuation lifecycle, safety rules, and duplicate command suppression."""

    def __init__(self, gateway: Optional[ActuatorGateway] = None):
        if gateway:
            self.gateway = gateway
        elif settings.ACTUATOR_MODE == "websocket":
            self.gateway = WebSocketActuatorGateway()
        elif settings.ACTUATOR_MODE == "plc":
            self.gateway = PLCActuatorGateway()
        else:
            self.gateway = MockActuatorGateway()

        self._state: ActuatorState = ActuatorState.READY
        # LRU cache for command deduplication: command_id -> timestamp
        self._processed_commands: OrderedDict[str, float] = OrderedDict()
        self._dedup_window_seconds: float = 10.0
        self._emergency_stop_active: bool = False

    @property
    def current_state(self) -> ActuatorState:
        return self._state

    def trigger_emergency_stop(self) -> None:
        """Sets industrial emergency stop interlock."""
        self._emergency_stop_active = True
        self._state = ActuatorState.ACTUATOR_FAULT
        logger.critical("EMERGENCY STOP TRIPPED ON INDUSTRIAL ACTUATOR SUBSYSTEM")

    def reset_emergency_stop(self) -> None:
        """Resets emergency stop interlock."""
        self._emergency_stop_active = False
        self._state = ActuatorState.READY
        logger.info("Emergency stop interlock reset. Actuator state is READY.")

    def _cleanup_old_commands(self) -> None:
        now = time.time()
        while self._processed_commands and (now - next(iter(self._processed_commands.values())) > self._dedup_window_seconds):
            self._processed_commands.popitem(last=False)

    async def execute_rejection(
        self,
        line_id: str,
        duration_ms: int = 250,
        command_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Executes a pneumatic ejection sequence through safety checks and the state machine."""
        cid = command_id or f"REJ-{int(time.time()*1000)}-{uuid.uuid4().hex[:6]}"

        # 1. State check & emergency stop
        if self._emergency_stop_active:
            self._state = ActuatorState.ACTUATOR_FAULT
            raise ActuatorSafetyException("Rejection aborted: Emergency stop is active", "EMERGENCY_STOP_ACTIVE")

        # 2. Command Idempotency Check
        self._cleanup_old_commands()
        if cid in self._processed_commands:
            logger.warning("Duplicate rejection command '%s' detected and suppressed (idempotency)", cid)
            return {
                "command_id": cid,
                "status": "DUPLICATE_SUPPRESSED",
                "state": ActuatorState.COMPLETED.value,
                "duration_ms": duration_ms
            }

        # 3. Parameter Validation Interlocks
        if duration_ms < settings.MIN_REJECTION_DURATION_MS or duration_ms > settings.MAX_REJECTION_DURATION_MS:
            raise ActuatorSafetyException(
                f"Solenoid duration {duration_ms}ms outside safe window [{settings.MIN_REJECTION_DURATION_MS}, {settings.MAX_REJECTION_DURATION_MS}]ms",
                "INVALID_ACTUATOR_DURATION"
            )

        # Transition: READY -> REJECTION_REQUESTED -> VALIDATING -> DISPATCHED
        self._state = ActuatorState.REJECTION_REQUESTED
        self._state = ActuatorState.VALIDATING

        try:
            self._state = ActuatorState.DISPATCHED
            # Critical path: dispatch trigger pulse
            result = await self.gateway.trigger_rejection(line_id=line_id, duration_ms=duration_ms, command_id=cid)

            # Store in deduplication cache
            self._processed_commands[cid] = time.time()

            if result.get("acknowledged", False):
                self._state = ActuatorState.ACKNOWLEDGED
                self._state = ActuatorState.COMPLETED
            else:
                self._state = ActuatorState.COMPLETED

            # Revert to READY for next workpiece
            final_state = self._state
            self._state = ActuatorState.READY

            result["state"] = final_state.value
            return result

        except Exception as e:
            self._state = ActuatorState.ACTUATOR_FAULT
            logger.error("Actuator execution failed: %s", e)
            raise ActuatorSafetyException(f"Hardware actuator error: {e}", "ACTUATOR_FAULT")


# Global actuator coordinator instance
actuator_coordinator = ActuatorStateMachine()
