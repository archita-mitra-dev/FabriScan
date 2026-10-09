"""Maruti FabriScan - WebSocket Rejection Relay Integration Tests.
Specification: MSIL-FS-SRS-2026-V1.0 Section 5.3: ws://:8000/ws/rejection-relay.
"""

import pytest
from starlette.testclient import TestClient
from app.main import app
from app.websocket.manager import ws_manager


def test_websocket_rejection_relay_ping_pong():
    """Verifies that the WebSocket rejection relay accepts connections and handles PING/PONG heartbeats."""
    client = TestClient(app)
    with client.websocket_connect("/ws/rejection-relay?line_id=LINE_04") as websocket:
        assert ws_manager.is_line_connected("LINE_04") is True

        # Send PING
        websocket.send_json({"type": "PING"})
        data = websocket.receive_json()
        assert data == {"type": "PONG"}

    # After exiting context, client disconnects
    assert ws_manager.is_line_connected("LINE_04") is False


def test_websocket_hardware_ack():
    """Verifies that an incoming ACK from the hardware client is processed."""
    client = TestClient(app)
    with client.websocket_connect("/ws/rejection-relay?line_id=LINE_04") as websocket:
        ack_msg = {
            "command_id": "REJ-20260927-000184",
            "status": "ACCEPTED",
            "timestamp_us": 1727475330124000
        }
        websocket.send_json(ack_msg)
        # Verify connection stays alive without crashing
        websocket.send_json({"type": "PING"})
        resp = websocket.receive_json()
        assert resp["type"] == "PONG"
