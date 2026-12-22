"""Live external service integration tests (PostgreSQL & OpenAI-compatible LLM).

These tests are explicitly skipped when credentials/services are not configured,
and never report unexecuted checks as passed.
"""
from __future__ import annotations

import os
import pytest

from backend.agents.console import CreatorConsole
from backend.agents.dev_agents import DevAgentOrchestrator
from backend.agents.voice import VoiceNarrator
from backend.db.postgres import PostgresEvolifeRepository
from backend.engine.genetics import Genome
from backend.engine.organism import Organism
from backend.engine.simulation import SimulationEngine
from backend.lab.terminal_sandbox import TerminalSandbox
from backend.config import load_config


@pytest.mark.skipif(
    not os.getenv("EVOLIFE_POSTGRES_DSN", "").strip(),
    reason="EVOLIFE_POSTGRES_DSN not configured; live PostgreSQL server test skipped.",
)
def test_live_postgresql_roundtrip(tmp_path):
    dsn = os.environ["EVOLIFE_POSTGRES_DSN"].strip()
    repo = PostgresEvolifeRepository(dsn=dsn)
    try:
        cfg = load_config()
        cfg.simulation.initial_population = 30
        sim = SimulationEngine(config=cfg, repo=repo, auto_recover=False)
        sim.step_ticks(5)
        cp_id = sim.save_checkpoint()
        assert cp_id >= 1
        loaded = repo.load_latest_checkpoint(cp_id)
        assert loaded is not None and loaded["world_state"]["tick"] == 5
        sim.stop_thread()
    finally:
        repo.close()


@pytest.mark.skipif(
    not os.getenv("OPENAI_API_KEY", "").strip(),
    reason="OPENAI_API_KEY not configured; live LLM API integration test skipped.",
)
def test_live_llm_voice_console_and_dev_agents(tmp_path):
    from backend.agents.llm_client import call_llm_chat
    probe = call_llm_chat("Reply OK.", "OK", max_tokens=5, timeout=6.0)
    if probe is None:
        pytest.skip("Configured LLM endpoint is unavailable or out of credits (e.g. HTTP 402).")

    org = Organism(Genome(), x=10.0, y=12.0, generation=1, organism_id="org_live_llm")
    org.observations = {"biome": "verdant_forest", "best_resource": "biomass"}
    narrator = VoiceNarrator()
    nar = narrator.narrate_organism(org, world_tick=5, season="spring", weather="clear")
    assert nar["mode"] == "llm"
    assert len(nar["narration"]) > 10

    cfg = load_config()
    cfg.database.sqlite_path = str(tmp_path / "llm_live.sqlite")
    cfg.simulation.initial_population = 30
    from backend.db.repository import EvolifeRepository
    repo = EvolifeRepository(cfg.resolved_sqlite_path())
    sim = SimulationEngine(config=cfg, repo=repo, auto_recover=False)
    sb = TerminalSandbox(workspace_dir=tmp_path / "ws")
    dev = DevAgentOrchestrator(sb, repo)
    con = CreatorConsole(sim, dev)

    ans = con.handle_query("Give a concise scientific summary of current ecosystem vitality.")
    assert ans["data"]["mode"] == "llm"

    built = dev.build_application("Create a simple arithmetic vector dot product helper", app_name="live_vec")
    assert built["test_passed"] is True
    sim.stop_thread()
    repo.close()
