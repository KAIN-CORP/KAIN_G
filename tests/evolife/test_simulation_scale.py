"""Tests for initial population of 1,000, deterministic seeds, and tick performance."""
from __future__ import annotations

from pathlib import Path
from backend.config import load_config
from backend.db.repository import EvolifeRepository
from backend.engine.simulation import SimulationEngine


def test_initial_population_1000_and_deterministic_seed(tmp_path: Path):
    cfg1 = load_config()
    cfg1.database.sqlite_path = str(tmp_path / "det1.sqlite")
    cfg1.simulation.initial_population = 1000
    sim1 = SimulationEngine(config=cfg1, repo=EvolifeRepository(cfg1.resolved_sqlite_path()), auto_recover=False)

    cfg2 = load_config()
    cfg2.database.sqlite_path = str(tmp_path / "det2.sqlite")
    cfg2.simulation.initial_population = 1000
    sim2 = SimulationEngine(config=cfg2, repo=EvolifeRepository(cfg2.resolved_sqlite_path()), auto_recover=False)

    assert len(sim1.organisms) == 1000
    assert len(sim2.organisms) == 1000

    sim1.step_ticks(5)
    sim2.step_ticks(5)

    pos1 = [(round(o.x, 4), round(o.y, 4), round(o.energy, 4)) for o in sim1.organisms[:25]]
    pos2 = [(round(o.x, 4), round(o.y, 4), round(o.energy, 4)) for o in sim2.organisms[:25]]
    assert pos1 == pos2
    snap = sim1.dashboard_snapshot()
    assert snap["spatial"]["occupied_cells"] > 0
    assert snap["spatial"]["avg_per_occupied_cell"] > 0.0

    sim1.repo.close()
    sim2.repo.close()


def test_intergenerational_learning_sync_on_reproduction(tmp_path: Path):
    cfg = load_config()
    cfg.database.sqlite_path = str(tmp_path / "repro_sync.sqlite")
    cfg.simulation.initial_population = 120
    cfg.simulation.checkpoint_interval_ticks = 99999
    cfg.genetics.reproduction_min_age = 5
    cfg.genetics.reproduction_energy_threshold = 0.45
    cfg.genetics.reproduction_cooldown = 5

    repo = EvolifeRepository(cfg.resolved_sqlite_path())
    sim = SimulationEngine(config=cfg, repo=repo, auto_recover=False)
    sim.step_ticks(45)
    sim.sync_all_organisms(include_learning=True)

    children = [o for o in sim.organisms if o.generation >= 1]
    assert len(children) > 0, "Expected at least one offspring within 45 ticks"
    assert any(len(c.learning.q_table) > 0 for c in children), "Expected offspring to inherit non-empty learned Q-table from buffers"
    repo.close()
