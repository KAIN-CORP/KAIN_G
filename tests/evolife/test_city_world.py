"""Unit tests for Free City open-world layer (CityWorld, roads, buildings, vehicles, PlayerAvatar)."""
from __future__ import annotations

import math

from backend.engine.city_world import (
    BUILDING_KINDS,
    VEHICLE_KINDS,
    Building,
    CityWorld,
    PlayerAvatar,
    RoadSegment,
    Vehicle,
)


def test_city_world_deterministic_generation():
    c1 = CityWorld(seed=101, width=120.0, height=120.0)
    c2 = CityWorld(seed=101, width=120.0, height=120.0)
    c3 = CityWorld(seed=202, width=120.0, height=120.0)

    assert c1.city_snapshot() == c2.city_snapshot()
    assert c1.dynamic_city_snapshot() == c2.dynamic_city_snapshot()
    assert c1.city_snapshot() != c3.city_snapshot()


def test_road_grid_and_is_on_road():
    city = CityWorld(seed=42, width=120.0, height=120.0)
    assert len(city.roads) >= 6
    kinds = {r.kind for r in city.roads}
    assert "avenue" in kinds
    assert "street" in kinds

    for road in city.roads:
        assert isinstance(road, RoadSegment)
        mid_x = (road.x1 + road.x2) * 0.5
        mid_y = (road.y1 + road.y2) * 0.5
        assert city.is_on_road(mid_x, mid_y) is True

    # Corner outside road margins should not be on a road
    assert city.is_on_road(0.5, 0.5) is False


def test_buildings_all_kinds_and_nearest_building():
    city = CityWorld(seed=42, width=120.0, height=120.0)
    assert len(city.buildings) >= len(BUILDING_KINDS)

    present_kinds = {b.kind for b in city.buildings}
    for kind in BUILDING_KINDS:
        assert kind in present_kinds

    for b in city.buildings:
        assert isinstance(b, Building)
        assert b.id
        assert b.name
        assert b.width > 0 and b.depth > 0 and b.height > 0
        assert b.color_hex.startswith("#")
        assert b.capacity > 0
        # Building center should not sit on top of a road
        assert city.is_on_road(b.x, b.y) is False

    nearest_any = city.nearest_building(60.0, 60.0)
    assert nearest_any is not None
    for b in city.buildings:
        assert math.hypot(nearest_any.x - 60.0, nearest_any.y - 60.0) <= math.hypot(b.x - 60.0, b.y - 60.0) + 1e-9

    nearest_cafe = city.nearest_building(10.0, 10.0, kind="cafe")
    assert nearest_cafe is not None
    assert nearest_cafe.kind == "cafe"

    assert city.nearest_building(60.0, 60.0, kind="nonexistent_kind") is None


def test_vehicles_step_along_roads():
    city = CityWorld(seed=42, width=120.0, height=120.0)
    assert len(city.vehicles) >= len(VEHICLE_KINDS)
    assert {v.kind for v in city.vehicles} == set(VEHICLE_KINDS)

    initial_positions = [(v.x, v.y) for v in city.vehicles]
    for _ in range(40):
        city.step_vehicles(dt_scale=1.0)
        for v in city.vehicles:
            assert isinstance(v, Vehicle)
            assert city.is_on_road(v.x, v.y) is True

    moved = any(
        math.hypot(v.x - ix, v.y - iy) > 0.1
        for v, (ix, iy) in zip(city.vehicles, initial_positions)
    )
    assert moved is True


def test_player_avatar_move_bounds_and_collision():
    city = CityWorld(seed=42, width=120.0, height=120.0)
    avatar = city.player_avatar
    assert isinstance(avatar, PlayerAvatar)

    start_x, start_y = avatar.x, avatar.y
    nx, ny = avatar.move(1.0, 0.0, city)
    assert nx > start_x
    assert ny == start_y
    assert abs(avatar.heading - 0.0) < 1e-6

    # Clamp at world boundary
    for _ in range(100):
        avatar.move(1.0, 1.0, city)
    assert 0.5 <= avatar.x <= city.width - 0.5
    assert 0.5 <= avatar.y <= city.height - 0.5

    # Solid building collision prevents entering a solid building center
    solid = next(b for b in city.buildings if b.kind != "park")
    avatar.x = solid.x - (solid.width * 0.5 + 1.0)
    avatar.y = solid.y
    avatar.move(2.0, 0.0, city)
    assert not solid.contains_point(avatar.x, avatar.y)


def test_snapshots_structure():
    city = CityWorld(seed=7, width=100.0, height=100.0)
    static_snap = city.city_snapshot()
    assert "roads" in static_snap
    assert "buildings" in static_snap
    assert len(static_snap["roads"]) == len(city.roads)
    assert len(static_snap["buildings"]) == len(city.buildings)

    road_keys = {"id", "name", "kind", "x1", "y1", "x2", "y2", "width", "lanes"}
    assert road_keys.issubset(static_snap["roads"][0].keys())

    bldg_keys = {"id", "name", "kind", "x", "y", "z", "width", "depth", "height", "color_hex", "capacity"}
    assert bldg_keys.issubset(static_snap["buildings"][0].keys())

    dyn_snap = city.dynamic_city_snapshot()
    assert "vehicles" in dyn_snap
    assert "player_avatar" in dyn_snap
    assert len(dyn_snap["vehicles"]) == len(city.vehicles)

    veh_keys = {"id", "kind", "x", "y", "z", "heading", "speed", "color_hex", "road_id"}
    assert veh_keys.issubset(dyn_snap["vehicles"][0].keys())

    avatar_keys = {
        "x",
        "y",
        "z",
        "heading",
        "speed",
        "credits",
        "mode",
        "nearby_npc_ids",
        "last_interaction",
    }
    assert avatar_keys.issubset(dyn_snap["player_avatar"].keys())
