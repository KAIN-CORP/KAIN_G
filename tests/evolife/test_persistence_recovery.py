"""Tests for SQLite migrations, checkpointing, and full simulation recovery."""
from __future__ import annotations

from backend.config import AppConfig
from backend.db.repository import EvolifeRepository
from backend.engine.simulation import SimulationEngine


def test_checkpoint_and_restart_recovery(temp_config: AppConfig):
    repo1 = EvolifeRepository(temp_config.resolved_sqlite_path())
    sim1 = SimulationEngine(config=temp_config, repo=repo1, auto_recover=False)
    sim1.step_ticks(20)
    sim1.lab.submit_attempt("pat_rec_01", sim1.organisms[0].id, [56, 72], tick=sim1.world.tick)
    cp_id = sim1.save_checkpoint()
    expected_tick = sim1.world.tick
    expected_alive = sum(1 for o in sim1.organisms if o.status != "deceased")
    expected_first_id = sim1.organisms[0].id
    expected_mem_count = len(sim1.organisms[0].learning.memories)
    sim1.stop_thread()
    repo1.close()

    # Restart simulation from SQLite
    repo2 = EvolifeRepository(temp_config.resolved_sqlite_path())
    sim2 = SimulationEngine(config=temp_config, repo=repo2, auto_recover=True)
    assert repo2.schema_version >= 2
    assert len(repo2.list_checkpoints()) >= 1
    assert cp_id >= 1
    assert sim2.world.tick == expected_tick
    assert sum(1 for o in sim2.organisms if o.status != "deceased") == expected_alive
    assert sim2.organism_by_id[expected_first_id].learning.memories
    assert len(sim2.organism_by_id[expected_first_id].learning.memories) == expected_mem_count
    assert sim2.lab.discoveries[-1]["verification_result"] is True
    repo2.close()


def test_multi_run_isolation_and_hazard_recovery(temp_config: AppConfig):
    from backend.engine.world import ActiveHazard

    repo = EvolifeRepository(temp_config.resolved_sqlite_path())
    sim = SimulationEngine(config=temp_config, repo=repo, auto_recover=False)
    run1 = sim.run_id
    sim.world.hazards.append(
        ActiveHazard(id="hz_persist", kind="thermal_flare", x=25.0, y=30.0, radius=7.0, severity=0.02, start_tick=0, duration=50)
    )
    sim.step_ticks(10)
    cp1 = sim.save_checkpoint()

    # Reset into a brand new run_id and checkpoint it
    sim.reset(seed=99, initial_population=60)
    run2 = sim.run_id
    assert run2 != run1
    sim.step_ticks(5)
    cp2 = sim.save_checkpoint()
    assert cp2 > cp1

    # Restoring cp1 recovers run1, its tick, population, and active hazard cleanly
    assert sim.recover_from_latest_checkpoint(cp1) is True
    assert sim.run_id == run1
    assert sim.world.tick == 10
    assert any(h.id == "hz_persist" for h in sim.world.hazards)
    assert len(sim.organisms) >= 120
    repo.close()
