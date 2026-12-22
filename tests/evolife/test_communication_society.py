"""Tests for structured communication, social edges, and group formation."""
from __future__ import annotations

from backend.engine.communication import CommunicationNetwork


def test_message_delivery_and_social_graph():
    comm = CommunicationNetwork()
    msg = comm.send_message(
        tick=10,
        sender_id="org_001",
        receiver_ids=["org_002", "org_003"],
        topic="resource_beacon",
        payload={"x": 20.0, "y": 30.0},
        convention_token="sig_r_01",
    )
    assert msg.sender_id == "org_001"
    assert comm.total_messages == 1
    assert len(comm.connections_for("org_001")) == 2

    grp_id = comm.record_cooperation(tick=12, org_a="org_001", org_b="org_002", task_kind="coop_biomass")
    snap = comm.network_snapshot()
    assert any(g["group_id"] == grp_id for g in snap["active_groups"])
    assert snap["active_edge_count"] == 2
