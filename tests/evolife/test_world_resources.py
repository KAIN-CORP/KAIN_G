"""Tests for 3D world terrain, resources, day/night, weather, and obstacles."""
from __future__ import annotations

from backend.engine.world import RESOURCE_TYPES, World


def test_world_generation_and_resources():
    w = World(width=120.0, height=120.0, grid_res=48, seed=42)
    assert len(w.energy_sources) > 0
    assert len(w.obstacles) > 0
    assert len(w.habitats) > 0
    for r in RESOURCE_TYPES:
        assert float(w.resources[r].sum()) > 0.0


def test_resource_harvest_and_regrowth():
    w = World(seed=42)
    before = w.local_resources(60.0, 60.0)["biomass"]
    taken = w.harvest_resource(60.0, 60.0, "biomass", 0.5)
    assert taken > 0.0
    after = w.local_resources(60.0, 60.0)["biomass"]
    assert after < before
    for _ in range(30):
        w.advance_tick()
    regrown = w.local_resources(60.0, 60.0)["biomass"]
    assert regrown > after


def test_day_night_and_season_progression():
    w = World(seed=42, ticks_per_day=24, days_per_season=2)
    night_seen = False
    day_seen = False
    for _ in range(50):
        w.advance_tick()
        if w.is_night:
            night_seen = True
        else:
            day_seen = True
    assert night_seen and day_seen
    assert w.day == 2
    assert w.season == "summer"
