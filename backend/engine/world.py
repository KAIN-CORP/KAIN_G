"""3D Ecosystem World: terrain, biomes, multi-resources, energy vents, obstacles, habitats, day/night & weather."""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple
import numpy as np

from backend.config import EnvironmentParams
from backend.engine.city_world import CityWorld

RESOURCE_TYPES = ("biomass", "mineral", "energy_crystal", "water")
WEATHERS = ("clear", "rain", "storm", "drought", "heatwave", "cold_snap")
SEASONS = ("spring", "summer", "autumn", "winter")
SELECTION_PRESSURES = (
    "standard",
    "resource_scarcity",
    "harsh_climate",
    "high_cooperation_yield",
    "exploration_bounty",
)


@dataclass
class EnergySource:
    id: str
    kind: str  # "geothermal_vent" | "solar_nexus"
    x: float
    y: float
    z: float
    radius: float
    output: float


@dataclass
class Obstacle:
    id: str
    kind: str  # "monolith" | "boulder" | "crater_rim"
    x: float
    y: float
    z: float
    radius: float
    height: float


@dataclass
class Habitat:
    id: str
    name: str
    biome: str
    x: float
    y: float
    radius: float
    fertility_bonus: float
    shelter_bonus: float


@dataclass
class ActiveHazard:
    id: str
    kind: str  # "thermal_flare" | "toxic_bloom" | "storm_cell" | "frost_front"
    x: float
    y: float
    radius: float
    severity: float
    start_tick: int
    duration: int


class World:
    """Vectorized continuous/grid hybrid 3D ecosystem."""

    def __init__(
        self,
        width: float = 120.0,
        height: float = 120.0,
        grid_res: int = 48,
        seed: int = 42,
        ticks_per_day: int = 120,
        days_per_season: int = 20,
        env_params: Optional[EnvironmentParams] = None,
    ):
        self.width = float(width)
        self.height = float(height)
        self.grid_res = int(grid_res)
        self.seed = int(seed)
        self.ticks_per_day = int(ticks_per_day)
        self.days_per_season = int(days_per_season)
        self.env_params = env_params or EnvironmentParams()

        self.rng = np.random.default_rng(self.seed)
        self.tick = 0
        self.day = 0
        self.season_index = 0
        self.weather = "clear"
        self.selection_pressure = "standard"

        self.cell_w = self.width / self.grid_res
        self.cell_h = self.height / self.grid_res

        # Grid arrays shape (grid_res, grid_res) indexed [gy, gx]
        self.elevation = np.zeros((self.grid_res, self.grid_res), dtype=np.float32)
        self.moisture = np.zeros((self.grid_res, self.grid_res), dtype=np.float32)
        self.temperature = np.zeros((self.grid_res, self.grid_res), dtype=np.float32)
        self.biome_grid: List[List[str]] = []

        self.resources: Dict[str, np.ndarray] = {
            r: np.zeros((self.grid_res, self.grid_res), dtype=np.float32) for r in RESOURCE_TYPES
        }
        self.max_resources: Dict[str, np.ndarray] = {
            r: np.zeros((self.grid_res, self.grid_res), dtype=np.float32) for r in RESOURCE_TYPES
        }

        self.energy_sources: List[EnergySource] = []
        self.obstacles: List[Obstacle] = []
        self.habitats: List[Habitat] = []
        self.hazards: List[ActiveHazard] = []

        self._generate_terrain()
        self._generate_features()
        self._generate_resources()

        self.city = CityWorld(seed=self.seed, width=self.width, height=self.height)
        for b in self.city.buildings:
            b.z = self.elevation_at(b.x, b.y)
        for v in self.city.vehicles:
            v.z = self.elevation_at(v.x, v.y)
        self.city.player_avatar.z = self.elevation_at(self.city.player_avatar.x, self.city.player_avatar.y)

    def _generate_terrain(self) -> None:
        ys, xs = np.mgrid[0:self.grid_res, 0:self.grid_res]
        nx = xs / float(self.grid_res)
        ny = ys / float(self.grid_res)

        p1 = float(self.rng.uniform(0, 2 * math.pi))
        p2 = float(self.rng.uniform(0, 2 * math.pi))
        p3 = float(self.rng.uniform(0, 2 * math.pi))

        elev = (
            0.50
            + 0.25 * np.sin(nx * 2 * math.pi * 1.5 + p1) * np.cos(ny * 2 * math.pi * 1.5 + p2)
            + 0.15 * np.sin(nx * 2 * math.pi * 3.5 + ny * 2 * math.pi * 2.0 + p3)
            + 0.08 * self.rng.normal(0.0, 0.4, size=(self.grid_res, self.grid_res))
        )
        # Keep gentle basin/ridge contrast
        elev = np.clip(elev, 0.02, 0.98).astype(np.float32)
        self.elevation = elev

        moist = (
            0.52
            + 0.28 * np.cos(nx * 2 * math.pi * 1.8 + p2)
            - 0.22 * (elev - 0.5)
            + self.rng.uniform(-0.08, 0.08, size=(self.grid_res, self.grid_res))
        )
        self.moisture = np.clip(moist, 0.05, 0.98).astype(np.float32)

        lat = np.abs(ny - 0.5) * 2.0
        temp = 0.85 - 0.52 * lat - 0.25 * np.maximum(0.0, elev - 0.55)
        self.temperature = np.clip(temp, 0.05, 0.98).astype(np.float32)

        self.biome_grid = []
        for gy in range(self.grid_res):
            row: List[str] = []
            for gx in range(self.grid_res):
                e = float(self.elevation[gy, gx])
                m = float(self.moisture[gy, gx])
                t = float(self.temperature[gy, gx])
                row.append(self._classify_biome(e, m, t))
            self.biome_grid.append(row)

    @staticmethod
    def _classify_biome(e: float, m: float, t: float) -> str:
        if e < 0.22:
            return "shallow_basin"
        if e > 0.78:
            return "alpine_ridge"
        if t < 0.26:
            return "cryo_tundra"
        if m < 0.28:
            return "arid_dune"
        if m > 0.68 and t > 0.42:
            return "wetland"
        if m > 0.50:
            return "verdant_forest"
        return "savanna_plains"

    def _generate_features(self) -> None:
        # Energy vents & solar nexuses
        for i in range(self.env_params.energy_vent_count):
            x = float(self.rng.uniform(8.0, self.width - 8.0))
            y = float(self.rng.uniform(8.0, self.height - 8.0))
            z = self.elevation_at(x, y)
            kind = "geothermal_vent" if i % 2 == 0 else "solar_nexus"
            self.energy_sources.append(
                EnergySource(
                    id=f"energy_{i:02d}",
                    kind=kind,
                    x=x,
                    y=y,
                    z=z,
                    radius=float(self.rng.uniform(4.5, 7.5)),
                    output=float(self.rng.uniform(0.025, 0.045)),
                )
            )

        # Obstacles
        for i in range(self.env_params.obstacle_count):
            x = float(self.rng.uniform(4.0, self.width - 4.0))
            y = float(self.rng.uniform(4.0, self.height - 4.0))
            z = self.elevation_at(x, y)
            kind = ("monolith", "boulder", "crater_rim")[i % 3]
            self.obstacles.append(
                Obstacle(
                    id=f"obs_{i:03d}",
                    kind=kind,
                    x=x,
                    y=y,
                    z=z,
                    radius=float(self.rng.uniform(1.1, 2.6)),
                    height=float(self.rng.uniform(1.8, 5.5)),
                )
            )

        # Habitats (shelter & fertility niches)
        habitat_names = [
            "Aurora Grove",
            "Basalt Sanctuary",
            "Thermal Oasis",
            "Verdant Hollow",
            "Crystal Basin",
            "Echo Ridge",
            "Mist Valley",
            "Solar Terrace",
        ]
        for i in range(self.env_params.habitat_count):
            x = float(self.rng.uniform(10.0, self.width - 10.0))
            y = float(self.rng.uniform(10.0, self.height - 10.0))
            biome = self.biome_at(x, y)
            self.habitats.append(
                Habitat(
                    id=f"hab_{i:02d}",
                    name=habitat_names[i % len(habitat_names)],
                    biome=biome,
                    x=x,
                    y=y,
                    radius=float(self.rng.uniform(7.0, 12.0)),
                    fertility_bonus=float(self.rng.uniform(1.15, 1.5)),
                    shelter_bonus=float(self.rng.uniform(0.25, 0.55)),
                )
            )

    def _generate_resources(self) -> None:
        for gy in range(self.grid_res):
            for gx in range(self.grid_res):
                b = self.biome_grid[gy][gx]
                bio = 1.6 if b == "verdant_forest" else (1.3 if b in ("wetland", "savanna_plains") else 0.45)
                minr = 1.4 if b in ("alpine_ridge", "arid_dune") else 0.55
                crys = 0.9 if b in ("alpine_ridge", "cryo_tundra") else 0.35
                wat = 2.0 if b in ("shallow_basin", "wetland") else (1.1 if b == "verdant_forest" else 0.4)

                # Habitat fertility multiplier
                wx = (gx + 0.5) * self.cell_w
                wy = (gy + 0.5) * self.cell_h
                for h in self.habitats:
                    if math.hypot(wx - h.x, wy - h.y) <= h.radius:
                        bio *= h.fertility_bonus
                        wat *= 1.15

                self.max_resources["biomass"][gy, gx] = bio
                self.max_resources["mineral"][gy, gx] = minr
                self.max_resources["energy_crystal"][gy, gx] = crys
                self.max_resources["water"][gy, gx] = wat

                for k in RESOURCE_TYPES:
                    self.resources[k][gy, gx] = self.max_resources[k][gy, gx] * float(self.rng.uniform(0.65, 1.0))

    def to_grid(self, x: float, y: float) -> Tuple[int, int]:
        gx = max(0, min(self.grid_res - 1, int(x / self.cell_w)))
        gy = max(0, min(self.grid_res - 1, int(y / self.cell_h)))
        return gx, gy

    def elevation_at(self, x: float, y: float) -> float:
        gx, gy = self.to_grid(x, y)
        return float(self.elevation[gy, gx]) * 12.0  # 3D world height scale

    def biome_at(self, x: float, y: float) -> str:
        gx, gy = self.to_grid(x, y)
        return self.biome_grid[gy][gx]

    def temperature_at(self, x: float, y: float) -> float:
        gx, gy = self.to_grid(x, y)
        base = float(self.temperature[gy, gx])
        # Day/night and seasonal modulation
        sun = self.sunlight_intensity
        season_mod = {"spring": 0.0, "summer": 0.14, "autumn": -0.02, "winter": -0.18}[self.season]
        weather_mod = {
            "clear": 0.0,
            "rain": -0.06,
            "storm": -0.10,
            "drought": 0.12,
            "heatwave": 0.22,
            "cold_snap": -0.24,
        }.get(self.weather, 0.0)
        return max(0.0, min(1.0, base + (sun - 0.5) * 0.14 + season_mod + weather_mod))

    def local_resources(self, x: float, y: float) -> Dict[str, float]:
        gx, gy = self.to_grid(x, y)
        return {r: float(self.resources[r][gy, gx]) for r in RESOURCE_TYPES}

    def harvest_resource(self, x: float, y: float, resource_type: str, amount: float) -> float:
        gx, gy = self.to_grid(x, y)
        arr = self.resources[resource_type]
        avail = float(arr[gy, gx])
        taken = min(avail, max(0.0, amount))
        arr[gy, gx] = avail - taken
        return taken

    def energy_flux_at(self, x: float, y: float) -> float:
        flux = 0.0
        sun = self.sunlight_intensity
        for src in self.energy_sources:
            dist = math.hypot(x - src.x, y - src.y)
            if dist <= src.radius:
                falloff = 1.0 - (dist / src.radius)
                mult = sun if src.kind == "solar_nexus" else 1.0
                flux += src.output * falloff * mult
        return flux

    def shelter_at(self, x: float, y: float) -> float:
        best = 0.0
        for h in self.habitats:
            if math.hypot(x - h.x, y - h.y) <= h.radius:
                best = max(best, h.shelter_bonus)
        return best

    def hazard_damage_at(self, x: float, y: float) -> float:
        dmg = 0.0
        for hz in self.hazards:
            dist = math.hypot(x - hz.x, y - hz.y)
            if dist <= hz.radius:
                dmg += hz.severity * (1.0 - dist / hz.radius)
        if self.selection_pressure == "harsh_climate":
            t = self.temperature_at(x, y)
            if t < 0.2 or t > 0.85:
                dmg += 0.015
        return dmg

    def resolve_obstacles(self, x: float, y: float) -> Tuple[float, float, bool]:
        """Clamp to world bounds and push outside obstacle radii."""
        hit = False
        nx = max(1.0, min(self.width - 1.0, x))
        ny = max(1.0, min(self.height - 1.0, y))
        if nx != x or ny != y:
            hit = True
        for obs in self.obstacles:
            dx = nx - obs.x
            dy = ny - obs.y
            d2 = dx * dx + dy * dy
            r = obs.radius + 0.35
            if d2 < r * r:
                hit = True
                d = math.sqrt(d2) if d2 > 1e-6 else 0.01
                nx = obs.x + (dx / d) * r
                ny = obs.y + (dy / d) * r
        nx = max(1.0, min(self.width - 1.0, nx))
        ny = max(1.0, min(self.height - 1.0, ny))
        return nx, ny, hit

    @property
    def season(self) -> str:
        return SEASONS[self.season_index]

    @property
    def time_of_day(self) -> float:
        return (self.tick % self.ticks_per_day) / float(self.ticks_per_day)

    @property
    def sunlight_intensity(self) -> float:
        # Smooth sinusoidal day/night curve: 0 at midnight, 1 at noon
        phase = self.time_of_day * 2.0 * math.pi
        raw = 0.5 - 0.5 * math.cos(phase)
        if self.weather == "storm":
            raw *= 0.6
        elif self.weather == "rain":
            raw *= 0.8
        return float(max(0.05, min(1.0, raw)))

    @property
    def is_night(self) -> bool:
        tod = self.time_of_day
        return tod < 0.23 or tod > 0.77

    def advance_tick(self) -> None:
        self.tick += 1
        if self.tick % self.ticks_per_day == 0:
            self.day += 1
            if self.day % self.days_per_season == 0:
                self.season_index = (self.season_index + 1) % len(SEASONS)

        self._update_weather()
        self._regrow_resources()
        self._update_hazards()
        self.city.step_vehicles()
        for v in self.city.vehicles:
            v.z = self.elevation_at(v.x, v.y)

    def _update_weather(self) -> None:
        if float(self.rng.random()) < self.env_params.weather_change_probability:
            weights = {
                "spring": [0.45, 0.25, 0.12, 0.05, 0.05, 0.08],
                "summer": [0.45, 0.10, 0.10, 0.18, 0.15, 0.02],
                "autumn": [0.35, 0.28, 0.18, 0.07, 0.02, 0.10],
                "winter": [0.30, 0.10, 0.18, 0.05, 0.00, 0.37],
            }[self.season]
            self.weather = str(self.rng.choice(WEATHERS, p=np.array(weights) / sum(weights)))

    def _regrow_resources(self) -> None:
        base_rate = self.env_params.resource_regrowth_rate
        season_mult = {"spring": 1.35, "summer": 1.1, "autumn": 0.85, "winter": 0.45}[self.season]
        weather_mult = {
            "clear": 1.0,
            "rain": 1.35,
            "storm": 0.9,
            "drought": 0.35,
            "heatwave": 0.5,
            "cold_snap": 0.4,
        }.get(self.weather, 1.0)
        pressure_mult = 0.45 if self.selection_pressure == "resource_scarcity" else 1.0
        rate = base_rate * season_mult * weather_mult * pressure_mult

        for r in RESOURCE_TYPES:
            factor = rate * (0.25 if r in ("mineral", "energy_crystal") else 1.0)
            self.resources[r] = np.minimum(
                self.max_resources[r],
                self.resources[r] + factor * (self.max_resources[r] - self.resources[r] + 0.05),
            )

    def _update_hazards(self) -> None:
        self.hazards = [h for h in self.hazards if (self.tick - h.start_tick) < h.duration]
        prob = self.env_params.hazard_probability * (2.0 if self.selection_pressure == "harsh_climate" else 1.0)
        if float(self.rng.random()) < prob and len(self.hazards) < 6:
            kind = str(self.rng.choice(["thermal_flare", "toxic_bloom", "storm_cell", "frost_front"]))
            self.hazards.append(
                ActiveHazard(
                    id=f"hz_{self.tick}_{len(self.hazards)}",
                    kind=kind,
                    x=float(self.rng.uniform(10.0, self.width - 10.0)),
                    y=float(self.rng.uniform(10.0, self.height - 10.0)),
                    radius=float(self.rng.uniform(5.0, 10.0)),
                    severity=float(self.rng.uniform(0.015, 0.045)),
                    start_tick=self.tick,
                    duration=int(self.rng.integers(25, 70)),
                )
            )

    def terrain_snapshot(self) -> Dict[str, Any]:
        """Compact terrain & static features for 3D WebGL initialization."""
        return {
            "width": self.width,
            "height": self.height,
            "grid_res": self.grid_res,
            "elevation": np.round(self.elevation, 3).tolist(),
            "biomes": self.biome_grid,
            "energy_sources": [
                {
                    "id": s.id,
                    "kind": s.kind,
                    "x": round(s.x, 2),
                    "y": round(s.y, 2),
                    "z": round(s.z, 2),
                    "radius": round(s.radius, 2),
                }
                for s in self.energy_sources
            ],
            "obstacles": [
                {
                    "id": o.id,
                    "kind": o.kind,
                    "x": round(o.x, 2),
                    "y": round(o.y, 2),
                    "z": round(o.z, 2),
                    "radius": round(o.radius, 2),
                    "height": round(o.height, 2),
                }
                for o in self.obstacles
            ],
            "habitats": [
                {
                    "id": h.id,
                    "name": h.name,
                    "biome": h.biome,
                    "x": round(h.x, 2),
                    "y": round(h.y, 2),
                    "radius": round(h.radius, 2),
                }
                for h in self.habitats
            ],
            "city": self.city.city_snapshot(),
        }

    def dynamic_snapshot(self) -> Dict[str, Any]:
        """Dynamic world state per frame."""
        resource_totals = {r: round(float(self.resources[r].sum()), 1) for r in RESOURCE_TYPES}
        # Downsample resource density map (16x16) for lightweight 3D resource crystal rendering
        step = max(1, self.grid_res // 16)
        biomass_nodes = []
        crystal_nodes = []
        for gy in range(0, self.grid_res, step):
            for gx in range(0, self.grid_res, step):
                wx = round((gx + 0.5) * self.cell_w, 2)
                wy = round((gy + 0.5) * self.cell_h, 2)
                wz = round(float(self.elevation[gy, gx]) * 12.0, 2)
                b_val = float(self.resources["biomass"][gy, gx])
                c_val = float(self.resources["energy_crystal"][gy, gx])
                if b_val > 0.35:
                    biomass_nodes.append([wx, wy, wz, round(b_val, 2)])
                if c_val > 0.25:
                    crystal_nodes.append([wx, wy, wz, round(c_val, 2)])

        return {
            "tick": self.tick,
            "day": self.day,
            "season": self.season,
            "time_of_day": round(self.time_of_day, 3),
            "sunlight": round(self.sunlight_intensity, 3),
            "is_night": self.is_night,
            "weather": self.weather,
            "selection_pressure": self.selection_pressure,
            "resource_totals": resource_totals,
            "hazards": [
                {
                    "id": hz.id,
                    "kind": hz.kind,
                    "x": round(hz.x, 2),
                    "y": round(hz.y, 2),
                    "radius": round(hz.radius, 2),
                    "severity": round(hz.severity, 3),
                }
                for hz in self.hazards
            ],
            "biomass_nodes": biomass_nodes,
            "crystal_nodes": crystal_nodes,
            "city": self.city.dynamic_city_snapshot(),
        }
