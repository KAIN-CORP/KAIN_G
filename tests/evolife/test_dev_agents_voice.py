"""Tests for multi-domain DevAgentOrchestrator and grounded VoiceNarrator."""
from __future__ import annotations

from pathlib import Path
from backend.agents.dev_agents import DevAgentOrchestrator
from backend.agents.voice import VoiceNarrator
from backend.engine.genetics import Genome
from backend.engine.organism import Organism
from backend.config import SecurityParams
from backend.lab.terminal_sandbox import TerminalSandbox


def test_dev_agents_all_domains_pass_isolated_sandbox(tmp_path: Path):
    sb = TerminalSandbox(workspace_dir=tmp_path, security=SecurityParams(allow_terminal_execution=True))
    dev = DevAgentOrchestrator(sb)

    prompts = [
        ("Calculate prime numbers and solve 2x2 matrix equations", "sci_app"),
        ("Analyze telemetry CSV metrics with moving average and z-score", "stats_app"),
        ("Compute ecosystem biodiversity shannon index and population capacity", "eco_app"),
        ("Build a task priority scheduler and todo queue", "sched_app"),
        ("Create a simple inventory ledger helper", "gen_app"),
    ]
    for prompt, name in prompts:
        res = dev.build_application(prompt=prompt, app_name=name)
        assert res["origin"] == "user_guided_dev_agent"
        assert res["test_passed"] is True, f"Failed for {name}: {res['test_errors']}"
        assert "ALL_TESTS_PASSED" in res["test_output"]
        assert len(res["trace"]) == 5


def test_voice_narrator_deterministic_fallback_and_no_secret_leak(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    org = Organism(Genome(), x=15.0, y=22.0, generation=2, organism_id="org_voice_1")
    org.observations = {"biome": "verdant_forest", "best_resource": "biomass"}
    org.learning.update(10, "hungry|mid_e|rich|alone|safe", "gather", 0.32, "fed|mid_e|rich|alone|safe", 0.2, 15.0, 22.0, "gathered_biomass")

    narrator = VoiceNarrator()
    out = narrator.narrate_organism(org, world_tick=12, season="spring", weather="clear")
    assert out["mode"] == "deterministic_fallback"
    assert "org_voice_1" in out["narration"]
    assert "verdant_forest" in out["narration"]
    assert out["grounded_metrics"]["generation"] == 2
