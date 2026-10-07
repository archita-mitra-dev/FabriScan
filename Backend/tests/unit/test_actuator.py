"""Maruti FabriScan - Unit Tests for Industrial Actuator Subsystem.
Specification: MSIL-FS-SRS-2026-V1.0 Sections 4.4 (FR-ACT-01), 5.2.
"""

import pytest
from app.actuator.mock_gateway import MockActuatorGateway
from app.actuator.state_machine import ActuatorStateMachine
from app.core.exceptions import ActuatorSafetyException
from app.core.constants import ActuatorState


@pytest.mark.asyncio
async def test_mock_gateway_execution():
    """MockActuatorGateway executes commands, records history, and returns valid ACKs."""
    gw = MockActuatorGateway(simulate_latency_ms=0)
    await gw.connect()

    result = await gw.trigger_rejection(line_id="LINE_04", duration_ms=250, command_id="CMD-01")
    assert result["status"] == "ACKNOWLEDGED"
    assert result["acknowledged"] is True
    assert result["duration_ms"] == 250
    assert len(gw.command_history) == 1

    health = await gw.health_check()
    assert health["status"] == "healthy"
    assert health["total_commands_executed"] == 1


@pytest.mark.asyncio
async def test_mock_gateway_simulated_failure():
    """Verifies that actuator failure mode accurately simulates hardware faults."""
    gw = MockActuatorGateway(simulate_failure=True)
    result = await gw.trigger_rejection(line_id="LINE_04", duration_ms=250)
    assert result["status"] == "FAILED"
    assert result["acknowledged"] is False


@pytest.mark.asyncio
async def test_state_machine_happy_path():
    """Verifies state machine transitions to READY upon successful execution."""
    gw = MockActuatorGateway(simulate_latency_ms=0)
    sm = ActuatorStateMachine(gateway=gw)

    assert sm.current_state == ActuatorState.READY
    result = await sm.execute_rejection(line_id="LINE_04", duration_ms=250, command_id="CMD-STATE-1")
    assert result["status"] == "ACKNOWLEDGED"
    # Returns to READY state for next workpiece
    assert sm.current_state == ActuatorState.READY


@pytest.mark.asyncio
async def test_state_machine_command_idempotency():
    """Retransmitted duplicate commands must be suppressed to prevent double-firing pneumatic cylinders."""
    gw = MockActuatorGateway(simulate_latency_ms=0)
    sm = ActuatorStateMachine(gateway=gw)

    res1 = await sm.execute_rejection(line_id="LINE_04", duration_ms=250, command_id="CMD-DUP-1")
    assert res1["status"] == "ACKNOWLEDGED"

    # Second call with identical command_id
    res2 = await sm.execute_rejection(line_id="LINE_04", duration_ms=250, command_id="CMD-DUP-1")
    assert res2["status"] == "DUPLICATE_SUPPRESSED"
    # Only 1 hardware trigger was sent
    assert len(gw.command_history) == 1


@pytest.mark.asyncio
async def test_state_machine_emergency_stop():
    """Emergency stop interlock must abort any pneumatic actuation."""
    gw = MockActuatorGateway()
    sm = ActuatorStateMachine(gateway=gw)

    sm.trigger_emergency_stop()
    assert sm.current_state == ActuatorState.ACTUATOR_FAULT

    with pytest.raises(ActuatorSafetyException) as exc_info:
        await sm.execute_rejection(line_id="LINE_04", duration_ms=250)
    assert "Emergency stop" in str(exc_info.value)

    # Reset
    sm.reset_emergency_stop()
    assert sm.current_state == ActuatorState.READY
    res = await sm.execute_rejection(line_id="LINE_04", duration_ms=250, command_id="CMD-POST-RESET")
    assert res["status"] == "ACKNOWLEDGED"


@pytest.mark.asyncio
async def test_state_machine_duration_bounds():
    """Unsafe solenoid durations (<50ms or >1000ms) must be rejected."""
    gw = MockActuatorGateway()
    sm = ActuatorStateMachine(gateway=gw)

    with pytest.raises(ActuatorSafetyException):
        await sm.execute_rejection(line_id="LINE_04", duration_ms=10)

    with pytest.raises(ActuatorSafetyException):
        await sm.execute_rejection(line_id="LINE_04", duration_ms=5000)
