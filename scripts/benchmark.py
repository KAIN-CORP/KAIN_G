"""Performance benchmarks for PROJECT EVOLIFE across population sizes N=250..5000."""
from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.config import load_config
from backend.db.repository import EvolifeRepository
from backend.engine.simulation import SimulationEngine


def run_benchmark(pop_sizes=(250, 1000, 2500, 5000), ticks=40) -> None:
    print("PROJECT EVOLIFE — Numba SoA Batch Population Scaling Benchmark")
    with tempfile.TemporaryDirectory() as tmp:
        # Warm up Numba JIT compilation once
        warm_cfg = load_config()
        warm_cfg.database.sqlite_path = str(Path(tmp) / "warm.sqlite")
        warm_cfg.simulation.initial_population = 32
        warm_cfg.simulation.checkpoint_interval_ticks = 999999
        w_repo = EvolifeRepository(warm_cfg.resolved_sqlite_path())
        w_sim = SimulationEngine(config=warm_cfg, repo=w_repo, auto_recover=False)
        w_sim.step_ticks(2)
        w_repo.close()

        print(f"{'Pop Size':>10} | {'Init (ms)':>10} | {'Avg Tick (ms)':>14} | {'Steady TPS':>12} | {'Alive After':>11}")
        print("-" * 68)
        for n in pop_sizes:
            cfg = load_config()
            cfg.database.sqlite_path = str(Path(tmp) / f"bench_{n}.sqlite")
            cfg.simulation.initial_population = n
            cfg.simulation.max_population = max(6000, n * 2)
            cfg.simulation.checkpoint_interval_ticks = 999999

            t0 = time.perf_counter()
            repo = EvolifeRepository(cfg.resolved_sqlite_path())
            sim = SimulationEngine(config=cfg, repo=repo, auto_recover=False)
            init_ms = (time.perf_counter() - t0) * 1000.0

            t1 = time.perf_counter()
            sim.step_ticks(ticks)
            total_ms = (time.perf_counter() - t1) * 1000.0
            avg_tick = total_ms / ticks
            max_tps = 1000.0 / max(0.01, avg_tick)
            alive = sum(1 for o in sim.organisms if o.status != "deceased")
            print(f"{n:>10} | {init_ms:>10.1f} | {avg_tick:>14.2f} | {max_tps:>12.1f} | {alive:>11}")
            repo.close()


if __name__ == "__main__":
    run_benchmark()
