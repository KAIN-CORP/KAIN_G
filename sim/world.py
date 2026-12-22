"""World: terrain, biomes, climate, weather, day/night, seasons, hazards, resources."""
import random
import math
from dataclasses import dataclass, field
from typing import Dict, List, Tuple, Optional
from .config import WORLD_WIDTH, WORLD_HEIGHT, SEED, TICKS_PER_DAY, DAYS_PER_SEASON, SEASONS

BIOMES = ["ocean", "beach", "plains", "forest", "desert", "tundra", "mountain", "swamp", "taiga"]

@dataclass
class Tile:
    x: int
    y: int
    elevation: float = 0.0
    biome: str = "plains"
    water: float = 0.0  # 0..1 water presence
    temperature: float = 0.5
    moisture: float = 0.5
    vegetation: float = 0.0  # plant biomass
    resources: Dict[str, float] = field(default_factory=dict)  # food, wood, stone, water
    hazard: Optional[str] = None

class World:
    def __init__(self, width=WORLD_WIDTH, height=WORLD_HEIGHT, seed=SEED):
        self.width = width
        self.height = height
        self.seed = seed
        self.rng = random.Random(seed)
        self.tiles: List[List[Tile]] = []
        self.tick = 0
        self.day = 0
        self.season_index = 0
        self.weather = "clear"
        self.hazards: List[dict] = []
        self._gen_terrain()
        self._gen_resources()

    def _gen_terrain(self):
        # Simple Perlin-ish elevation via layered sine + noise
        for y in range(self.height):
            row = []
            for x in range(self.width):
                e = 0.0
                for (fx, fy, amp) in [(0.05,0.05,0.6),(0.1,0.1,0.3),(0.2,0.2,0.1)]:
                    e += amp * (math.sin(x*fx*2*math.pi)*math.cos(y*fy*2*math.pi))
                e = (e + 1)/2
                # moisture
                m = self.rng.random()*0.4 + 0.3
                # temperature by latitude
                lat = abs(y - self.height/2) / (self.height/2)
                t = 1.0 - lat*0.8
                tile = Tile(x=x, y=y, elevation=e, moisture=m, temperature=t)
                tile.biome = self._biome(e, m, t)
                tile.water = 1.0 if tile.biome == "ocean" else (0.6 if tile.biome=="swamp" else 0.0)
                tile.vegetation = self._init_veg(tile.biome)
                row.append(tile)
            self.tiles.append(row)

    def _biome(self, e, m, t):
        if e < 0.25:
            return "ocean"
        if e < 0.30:
            return "beach"
        if e > 0.85:
            return "mountain"
        if t < 0.25:
            return "tundra"
        if m < 0.25:
            return "desert"
        if m > 0.7 and t > 0.4:
            return "swamp"
        if m > 0.5 and t > 0.35:
            return "forest"
        if t > 0.5:
            return "plains"
        return "taiga"

    def _init_veg(self, biome):
        base = {"ocean":0.0,"beach":0.05,"plains":0.4,"forest":0.9,"desert":0.05,
                "tundra":0.1,"mountain":0.05,"swamp":0.6,"taiga":0.5}
        return base.get(biome, 0.3)

    def _gen_resources(self):
        for y in range(self.height):
            for x in range(self.width):
                t = self.tile(x,y)
                t.resources = {"food": t.vegetation*2.0, "wood": (1.0 if t.biome in ("forest","taiga") else 0.0),
                               "stone": (1.0 if t.biome in ("mountain","beach") else 0.2),
                               "water": (5.0 if t.biome in ("ocean","swamp","river") else (2.0 if t.biome in ("forest","plains") else 0.5))}

    def tile(self, x, y):
        x = max(0, min(self.width-1, int(x)))
        y = max(0, min(self.height-1, int(y)))
        return self.tiles[y][x]

    def in_bounds(self, x, y):
        return 0 <= x < self.width and 0 <= y < self.height

    def neighbors(self, x, y, r=1):
        out = []
        for dy in range(-r, r+1):
            for dx in range(-r, r+1):
                if dx==0 and dy==0: continue
                if self.in_bounds(x+dx, y+dy):
                    out.append(self.tile(x+dx, y+dy))
        return out

    # --- time ---
    def advance_tick(self):
        self.tick += 1
        if self.tick % TICKS_PER_DAY == 0:
            self.day += 1
            if self.day % DAYS_PER_SEASON == 0:
                self.season_index = (self.season_index + 1) % len(SEASONS)
        # weather
        self._update_weather()
        # resource regrowth
        self._regrow()
        # hazards
        self._hazards_tick()

    @property
    def season(self):
        return SEASONS[self.season_index]

    @property
    def time_of_day(self):
        return (self.tick % TICKS_PER_DAY) / TICKS_PER_DAY  # 0..1

    @property
    def is_night(self):
        tod = self.time_of_day
        return tod < 0.25 or tod > 0.75

    def _update_weather(self):
        r = self.rng.random()
        if r < 0.02:
            self.weather = random.choice(["rain", "storm", "snow", "fog", "clear", "clear", "clear"])
        # season influence
        if self.season == "winter" and self.weather in ("rain",):
            self.weather = "snow"

    def _regrow(self):
        for row in self.tiles:
            for t in row:
                if t.biome not in ("ocean","mountain","desert"):
                    t.vegetation = min(1.0, t.vegetation + 0.004)
                    t.resources["food"] = min(5.0, t.resources.get("food",0)+0.02)
                    t.resources["water"] = min(5.0, t.resources.get("water",0)+0.005)

    def _hazards_tick(self):
        # rare hazard events
        if self.rng.random() < 0.001:
            hx = self.rng.randrange(self.width)
            hy = self.rng.randrange(self.height)
            kind = random.choice(["fire", "flood", "drought", "storm"])
            self.hazards.append({"tick": self.tick, "x": hx, "y": hy, "kind": kind, "radius": 3, "duration": 20})
        # expire
        active = []
        for h in self.hazards:
            if self.tick - h["tick"] < h["duration"]:
                active.append(h)
                # apply effect
                for dy in range(-h["radius"], h["radius"]+1):
                    for dx in range(-h["radius"], h["radius"]+1):
                        if self.in_bounds(h["x"]+dx, h["y"]+dy):
                            tile = self.tile(h["x"]+dx, h["y"]+dy)
                            if h["kind"] == "fire":
                                tile.vegetation = max(0, tile.vegetation-0.1)
                                tile.resources["food"] = max(0, tile.resources.get("food",0)-0.5)
                            elif h["kind"] == "flood":
                                tile.water = min(1.0, tile.water+0.2)
                            elif h["kind"] == "drought":
                                tile.resources["water"] = max(0, tile.resources.get("water",0)-0.3)
        self.hazards = active

    def climate_at(self, x, y):
        t = self.tile(x,y)
        return {"temp": t.temperature, "moisture": t.moisture, "biome": t.biome}

    def summary(self):
        return {"tick": self.tick, "day": self.day, "season": self.season,
                "weather": self.weather, "night": self.is_night, "hazards": len(self.hazards)}