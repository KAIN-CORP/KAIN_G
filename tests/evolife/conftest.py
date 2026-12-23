"""Shared pytest helpers for PROJECT EVOLIFE tests."""
from __future__ import annotations

import sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.config import AppConfig, load_config
from backend.db.repository import EvolifeRepository
from backend.engine.simulation import SimulationEngine


@pytest.fixture
def temp_config(tmp_path: Path) -> AppConfig:
    cfg = load_config()
    cfg.security.allow_terminal_execution = True  # Explicit opt-in for execution tests.
    cfg.database.sqlite_path = str(tmp_path / "test_evolife.sqlite")
    cfg.simulation.initial_population = 120
    cfg.simulation.checkpoint_interval_ticks = 25
    return cfg


@pytest.fixture
def temp_sim(temp_config: AppConfig) -> SimulationEngine:
    repo = EvolifeRepository(temp_config.resolved_sqlite_path())
    sim = SimulationEngine(config=temp_config, repo=repo, auto_recover=False)
    yield sim
    sim.stop_thread()
    repo.close()
