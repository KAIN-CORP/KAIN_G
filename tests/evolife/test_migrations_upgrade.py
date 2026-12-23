"""Tests for SQLite v2->v4 upgrade compatibility, custom lab challenge persistence, dev history persistence, and checkpoint retention."""
from __future__ import annotations

import shutil
from pathlib import Path
import pytest

from backend.agents.dev_agents import DevAgentOrchestrator
from backend.config import ROOT_DIR, load_config
from backend.db.repository import EvolifeRepository
from backend.engine.simulation import SimulationEngine
from backend.lab.terminal_sandbox import TerminalSandbox


def test_real_v2_database_upgrade_to_v4_preserves_data(tmp_path: Path):
    src_db = ROOT_DIR / "data" / "evolife.sqlite"
    if not src_db.exists():
        pytest.skip("No pre-existing data/evolife.sqlite present")

    copy_db = tmp_path / "copied_v2.sqlite"
    shutil.copy2(src_db, copy_db)

    repo = EvolifeRepository(copy_db)
    assert repo.schema_version == 4
    cps = repo.list_checkpoints(limit=100)
    assert len(cps) >= 1

    cfg = load_config()
    cfg.database.sqlite_path = str(copy_db)
    sim = SimulationEngine(config=cfg, repo=repo, auto_recover=True)
    assert sim.world.tick >= 0
    assert len(sim.organisms) >= 1
    sim.stop_thread()
    repo.close()


def test_custom_lab_challenges_dev_history_and_checkpoint_retention(tmp_path: Path):
    db_path = tmp_path / "persist_v4.sqlite"
    ws_dir = tmp_path / "lab_ws"

    cfg = load_config()
    cfg.security.allow_terminal_execution = True  # Explicit opt-in for execution tests.
    cfg.database.sqlite_path = str(db_path)
    cfg.simulation.initial_population = 60
    cfg.simulation.checkpoint_interval_ticks = 500
    cfg.simulation.max_checkpoints_retained = 3

    repo1 = EvolifeRepository(db_path)
    sim1 = SimulationEngine(config=cfg, repo=repo1, auto_recover=False)
    chal = sim1.lab.add_challenge(
        task_type="pattern_recognition",
        title="Persisted Sequence",
        description="Next two terms in [2, 4, 8, 16, 32]",
        conditions={"sequence": [2, 4, 8, 16, 32], "expected": [64, 128]},
        difficulty=2,
        origin="user_guided",
        created_tick=sim1.world.tick,
    )
    chal_id = chal["task_id"]

    sb1 = TerminalSandbox(workspace_dir=ws_dir, security=cfg.security)
    dev1 = DevAgentOrchestrator(sb1, repo1)
    built = dev1.build_application("Build a math utility", app_name="persisted_math")
    assert built["test_passed"] is True

    # Create 6 checkpoints across ticks; retention=3 should retain latest 3 without losing latest valid recovery
    for _ in range(6):
        sim1.step_ticks(2)
        sim1.save_checkpoint()

    cps = repo1.list_checkpoints(limit=20)
    assert len(cps) == 3
    expected_tick = sim1.world.tick
    sim1.stop_thread()
    repo1.close()

    # Restart completely fresh instances against the same DB
    repo2 = EvolifeRepository(db_path)
    sim2 = SimulationEngine(config=cfg, repo=repo2, auto_recover=True)
    assert sim2.world.tick == expected_tick
    assert any(t["task_id"] == chal_id for t in sim2.lab.tasks)

    sb2 = TerminalSandbox(workspace_dir=ws_dir, security=cfg.security)
    dev2 = DevAgentOrchestrator(sb2, repo2)
    assert len(dev2.work_history) == 1
    assert dev2.work_history[0]["app_name"] == "persisted_math"
    assert dev2.work_history[0]["test_passed"] is True

    sim2.stop_thread()
    repo2.close()
