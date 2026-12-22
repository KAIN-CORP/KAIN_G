"""Integration tests for FastAPI REST endpoints, WebSocket streaming, Creator Console, and Dev Agents."""
from __future__ import annotations

from fastapi.testclient import TestClient
from backend.api.app import create_app


def test_rest_and_websocket_integration(temp_sim, monkeypatch):
    monkeypatch.setattr("backend.api.app.save_config", lambda *_args, **_kwargs: None)
    app = create_app(sim=temp_sim, auto_start=False)
    with TestClient(app) as client:
        h = client.get("/api/health")
        assert h.status_code == 200
        assert h.json()["alive"] == 120

        step = client.post("/api/sim/step?steps=5")
        assert step.status_code == 200
        assert step.json()["summary"]["tick"] == 5

        orgs = client.get("/api/organisms?limit=10").json()
        assert orgs["total"] >= 100
        org_id = orgs["items"][0]["id"]

        detail = client.get(f"/api/organisms/{org_id}")
        assert detail.status_code == 200
        assert "genetics" in detail.json()

        # Creator Console
        con = client.post("/api/console/query", json={"query": "Show me the oldest organism."})
        assert con.status_code == 200
        assert len(con.json()["trace"]) >= 2

        con_fit = client.post("/api/console/query", json={"query": "Who is the fittest organism?"})
        assert con_fit.status_code == 200 and "Fittest living organism" in con_fit.json()["answer"]

        con_lin = client.post("/api/console/query", json={"query": "Show active lineages"})
        assert con_lin.status_code == 200 and "Top active lineages" in con_lin.json()["answer"]

        con_soc = client.post("/api/console/query", json={"query": "Inspect the social network"})
        assert con_soc.status_code == 200 and "Social network" in con_soc.json()["answer"]

        con_wx = client.post("/api/console/query", json={"query": "Trigger storm weather"})
        assert con_wx.status_code == 200 and "weather=storm" in con_wx.json()["answer"]

        # Grounded organism narration
        nar = client.post(f"/api/organisms/{org_id}/narrate")
        assert nar.status_code == 200
        assert nar.json()["organism_id"] == org_id
        assert nar.json()["mode"] in ("deterministic_fallback", "llm")

        # Custom TechLab challenge creation & verification
        chal = client.post("/api/lab/challenges", json={
            "task_type": "pattern_recognition",
            "title": "Custom Squares",
            "description": "Predict next two squares",
            "conditions": {"sequence": [1, 4, 9, 16, 25]},
            "difficulty": 2,
        })
        assert chal.status_code == 200
        tid = chal.json()["task_id"]
        att_ok = client.post("/api/lab/attempt", json={"task_id": tid, "proposed_solution": [36, 49]})
        assert att_ok.status_code == 200 and att_ok.json()["verification_result"] is True

        # Dev Agents isolated app builder + history
        dev = client.post("/api/dev/build-app", json={"prompt": "Build me a math utility", "app_name": "smoke_math"})
        assert dev.status_code == 200
        assert dev.json()["test_passed"] is True
        assert dev.json()["origin"] == "user_guided_dev_agent"

        hist = client.get("/api/dev/history")
        assert hist.status_code == 200 and len(hist.json()["items"]) >= 1

        # Simulation parameter tuning
        tune = client.post("/api/settings/simulation", json={"carrying_capacity": 1800, "mutation_rate": 0.16})
        assert tune.status_code == 200
        assert tune.json()["config"]["simulation"]["carrying_capacity"] == 1800

        # Free City world, Player Avatar move/interact, and NPC Talk
        city = client.get("/api/world/city")
        assert city.status_code == 200
        assert len(city.json()["roads"]) >= 6
        assert len(city.json()["buildings"]) >= 4

        mv = client.post("/api/player/move", json={"dx": 1.0, "dy": 0.5, "mode": "avatar"})
        assert mv.status_code == 200 and mv.json()["player_avatar"]["mode"] == "avatar"

        inter = client.post("/api/player/interact", json={"action": "talk", "message": "Hello Free City!"})
        assert inter.status_code == 200 and "player_avatar" in inter.json()

        talk = client.post(f"/api/organisms/{org_id}/talk", json={"message": "What are you working on?"})
        assert talk.status_code == 200 and len(talk.json()["reply"]) > 5

        # Permission-gated real-world bridge must reject unapproved outbound fetch
        bridge = client.post("/api/bridge/fetch", json={"url": "https://docs.python.org/3/", "user_approved": False})
        assert bridge.status_code == 403

        # WebSocket receives terrain + frame
        with client.websocket_connect("/ws/stream") as ws:
            msg1 = ws.receive_json()
            assert msg1["type"] == "terrain"
            msg2 = ws.receive_json()
            assert msg2["type"] == "frame"
            assert len(msg2["organisms"]) >= 100
