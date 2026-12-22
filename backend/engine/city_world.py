"""Free City Open-World Layer: deterministic road grid, functional buildings, autonomous vehicles, and player avatar."""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple
import numpy as np

BUILDING_KINDS = ("bank", "cafe", "academy", "apartments", "market", "park")
VEHICLE_KINDS = ("patrol", "shuttle", "delivery")
PLAYER_MODES = ("observer", "avatar")

BUILDING_SPECS: Dict[str, Dict[str, Any]] = {
    "bank": {
        "names": ("Free City Reserve", "Apex Vault", "Civic Treasury"),
        "width": (9.0, 12.0),
        "depth": (8.0, 11.0),
        "height": (14.0, 20.0),
        "color_hex": "#fbbf24",
        "capacity": 24,
    },
    "cafe": {
        "names": ("Millie's Cafe", "Daybreak Espresso", "Neon Bean"),
        "width": (6.5, 8.5),
        "depth": (6.0, 8.0),
        "height": (5.5, 8.0),
        "color_hex": "#f97316",
        "capacity": 18,
    },
    "academy": {
        "names": ("EvoLife Academy", "Neural Institute", "Civic Lab"),
        "width": (10.0, 13.0),
        "depth": (9.0, 12.0),
        "height": (11.0, 16.0),
        "color_hex": "#38bdf8",
        "capacity": 40,
    },
    "apartments": {
        "names": ("Skyline Lofts", "Harbor Residences", "Horizon Towers"),
        "width": (9.0, 12.5),
        "depth": (8.5, 11.5),
        "height": (18.0, 28.0),
        "color_hex": "#6366f1",
        "capacity": 60,
    },
    "market": {
        "names": ("Neon Market", "Civic Bazaar", "Central Exchange"),
        "width": (9.5, 12.5),
        "depth": (8.0, 10.5),
        "height": (6.5, 9.5),
        "color_hex": "#10b981",
        "capacity": 35,
    },
    "park": {
        "names": ("Central Park", "Emerald Plaza", "Sunlit Commons"),
        "width": (10.0, 14.0),
        "depth": (10.0, 14.0),
        "height": (0.5, 1.0),
        "color_hex": "#22c55e",
        "capacity": 50,
    },
}

VEHICLE_SPECS: Dict[str, Dict[str, Any]] = {
    "patrol": {"speed": 2.4, "color_hex": "#3b82f6"},
    "shuttle": {"speed": 1.8, "color_hex": "#facc15"},
    "delivery": {"speed": 2.0, "color_hex": "#ec4899"},
}


@dataclass
class RoadSegment:
    """A straight road segment (avenue or street) in the city grid."""

    id: str
    name: str
    kind: str  # "avenue" | "street"
    x1: float
    y1: float
    x2: float
    y2: float
    width: float = 4.0
    lanes: int = 2

    def length(self) -> float:
        return math.hypot(self.x2 - self.x1, self.y2 - self.y1)

    def distance_to_point(self, x: float, y: float) -> float:
        dx = self.x2 - self.x1
        dy = self.y2 - self.y1
        len_sq = dx * dx + dy * dy
        if len_sq <= 1e-9:
            return math.hypot(x - self.x1, y - self.y1)
        t = ((x - self.x1) * dx + (y - self.y1) * dy) / len_sq
        t = max(0.0, min(1.0, t))
        proj_x = self.x1 + t * dx
        proj_y = self.y1 + t * dy
        return math.hypot(x - proj_x, y - proj_y)

    def contains_point(self, x: float, y: float) -> bool:
        return self.distance_to_point(x, y) <= (self.width * 0.5)

    def snapshot(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "kind": self.kind,
            "x1": round(self.x1, 2),
            "y1": round(self.y1, 2),
            "x2": round(self.x2, 2),
            "y2": round(self.y2, 2),
            "width": round(self.width, 2),
            "lanes": self.lanes,
        }


@dataclass
class Building:
    """A functional civic building placed along a city road."""

    id: str
    name: str
    kind: str  # "bank" | "cafe" | "academy" | "apartments" | "market" | "park"
    x: float
    y: float
    z: float
    width: float
    depth: float
    height: float
    color_hex: str
    capacity: int

    def contains_point(self, x: float, y: float, margin: float = 0.0) -> bool:
        return (
            abs(x - self.x) <= (self.width * 0.5 + margin)
            and abs(y - self.y) <= (self.depth * 0.5 + margin)
        )

    def snapshot(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "kind": self.kind,
            "x": round(self.x, 2),
            "y": round(self.y, 2),
            "z": round(self.z, 2),
            "width": round(self.width, 2),
            "depth": round(self.depth, 2),
            "height": round(self.height, 2),
            "color_hex": self.color_hex,
            "capacity": self.capacity,
        }


@dataclass
class Vehicle:
    """An autonomous vehicle traveling along city road segments."""

    id: str
    kind: str  # "patrol" | "shuttle" | "delivery"
    x: float
    y: float
    z: float = 0.0
    heading: float = 0.0
    speed: float = 2.0
    color_hex: str = "#38bdf8"
    road_id: str = ""
    target_x: float = 0.0
    target_y: float = 0.0

    def snapshot(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "kind": self.kind,
            "x": round(self.x, 3),
            "y": round(self.y, 3),
            "z": round(self.z, 3),
            "heading": round(self.heading, 4),
            "speed": round(self.speed, 3),
            "color_hex": self.color_hex,
            "road_id": self.road_id,
        }


@dataclass
class PlayerAvatar:
    """Playable open-world avatar for exploring Free City and interacting with NPCs."""

    x: float = 60.0
    y: float = 60.0
    z: float = 0.0
    heading: float = 0.0
    speed: float = 2.5
    credits: float = 100.0
    mode: str = "observer"  # "observer" | "avatar"
    nearby_npc_ids: List[str] = field(default_factory=list)
    last_interaction: Optional[str] = None

    def move(self, dx: float, dy: float, world: Optional["CityWorld"] = None) -> Tuple[float, float]:
        """Move avatar by (dx, dy) * speed with world bounds and solid building collision."""
        if abs(dx) <= 1e-9 and abs(dy) <= 1e-9:
            return (self.x, self.y)

        self.heading = math.atan2(dy, dx)
        step_x = float(dx) * self.speed
        step_y = float(dy) * self.speed
        nx = self.x + step_x
        ny = self.y + step_y

        if world is not None:
            pad = 0.5
            max_x = max(pad, float(world.width) - pad)
            max_y = max(pad, float(world.height) - pad)
            nx = max(pad, min(max_x, nx))
            ny = max(pad, min(max_y, ny))

            if hasattr(world, "is_blocked") and world.is_blocked(nx, ny):
                # Try axis-aligned sliding if diagonal movement hits a building
                if not world.is_blocked(nx, self.y):
                    ny = self.y
                elif not world.is_blocked(self.x, ny):
                    nx = self.x
                else:
                    return (self.x, self.y)

        self.x = nx
        self.y = ny
        return (self.x, self.y)

    def snapshot(self) -> Dict[str, Any]:
        return {
            "x": round(self.x, 3),
            "y": round(self.y, 3),
            "z": round(self.z, 3),
            "heading": round(self.heading, 4),
            "speed": round(self.speed, 3),
            "credits": round(self.credits, 2),
            "mode": self.mode,
            "nearby_npc_ids": list(self.nearby_npc_ids),
            "last_interaction": self.last_interaction,
        }


class CityWorld:
    """Deterministic Free City open-world layout with roads, buildings, vehicles, and player avatar."""

    def __init__(
        self,
        seed: int = 42,
        width: float = 120.0,
        height: float = 120.0,
    ) -> None:
        self.seed = int(seed)
        self.width = float(width)
        self.height = float(height)
        self.rng = np.random.default_rng(self.seed)

        self.roads: List[RoadSegment] = []
        self._road_by_id: Dict[str, RoadSegment] = {}
        self._x_lines: List[float] = []
        self._y_lines: List[float] = []

        self.buildings: List[Building] = []
        self.vehicles: List[Vehicle] = []

        self._generate_roads()
        self._generate_buildings()
        self._generate_vehicles()

        # Spawn player at the central road intersection
        cx = self._x_lines[len(self._x_lines) // 2] if self._x_lines else self.width * 0.5
        cy = self._y_lines[len(self._y_lines) // 2] if self._y_lines else self.height * 0.5
        self.player_avatar = PlayerAvatar(x=cx, y=cy, z=0.0)

    def _generate_roads(self) -> None:
        margin_x = max(6.0, self.width * 0.08)
        margin_y = max(6.0, self.height * 0.08)
        if margin_x * 2.0 >= self.width:
            margin_x = self.width * 0.1
        if margin_y * 2.0 >= self.height:
            margin_y = self.height * 0.1

        n_cols = max(3, min(7, int(round(self.width / 25.0))))
        n_rows = max(3, min(7, int(round(self.height / 25.0))))

        self._x_lines = [float(v) for v in np.linspace(margin_x, self.width - margin_x, n_cols)]
        self._y_lines = [float(v) for v in np.linspace(margin_y, self.height - margin_y, n_rows)]

        mid_col = n_cols // 2
        mid_row = n_rows // 2

        road_idx = 0
        # Horizontal roads (East-West)
        for r, y in enumerate(self._y_lines):
            is_ave = r == mid_row
            kind = "avenue" if is_ave else "street"
            name = "Central Ave" if is_ave else f"{r + 1}th St"
            if r == 0:
                name = "South Blvd"
            elif r == n_rows - 1:
                name = "North Blvd"
            seg = RoadSegment(
                id=f"road_{road_idx:03d}",
                name=name,
                kind=kind,
                x1=self._x_lines[0],
                y1=y,
                x2=self._x_lines[-1],
                y2=y,
                width=5.0 if is_ave else 3.6,
                lanes=4 if is_ave else 2,
            )
            self.roads.append(seg)
            self._road_by_id[seg.id] = seg
            road_idx += 1

        # Vertical roads (North-South)
        for c, x in enumerate(self._x_lines):
            is_ave = c == mid_col
            kind = "avenue" if is_ave else "street"
            name = "Free City Ave" if is_ave else f"Block {c + 1} Rd"
            if c == 0:
                name = "West Pkwy"
            elif c == n_cols - 1:
                name = "East Pkwy"
            seg = RoadSegment(
                id=f"road_{road_idx:03d}",
                name=name,
                kind=kind,
                x1=x,
                y1=self._y_lines[0],
                x2=x,
                y2=self._y_lines[-1],
                width=5.0 if is_ave else 3.6,
                lanes=4 if is_ave else 2,
            )
            self.roads.append(seg)
            self._road_by_id[seg.id] = seg
            road_idx += 1

    def _generate_buildings(self) -> None:
        blocks: List[Tuple[float, float, float, float]] = []
        for r in range(len(self._y_lines) - 1):
            for c in range(len(self._x_lines) - 1):
                blocks.append((
                    self._x_lines[c],
                    self._x_lines[c + 1],
                    self._y_lines[r],
                    self._y_lines[r + 1],
                ))

        # Guarantee all 6 building kinds appear, then fill remaining blocks deterministically
        kinds_order: List[str] = list(BUILDING_KINDS)
        while len(kinds_order) < len(blocks):
            kinds_order.append(str(self.rng.choice(BUILDING_KINDS)))
        self.rng.shuffle(kinds_order)

        road_clearance = 3.2
        b_idx = 0
        for block, kind in zip(blocks, kinds_order):
            x0, x1, y0, y1 = block
            avail_w = (x1 - x0) - 2.0 * road_clearance
            avail_d = (y1 - y0) - 2.0 * road_clearance
            if avail_w < 3.0 or avail_d < 3.0:
                continue

            spec = BUILDING_SPECS[kind]
            bw = min(avail_w, float(self.rng.uniform(*spec["width"])))
            bd = min(avail_d, float(self.rng.uniform(*spec["depth"])))
            bh = float(self.rng.uniform(*spec["height"]))

            # Place near a block edge along the road while staying clear of road surfaces
            max_off_x = max(0.0, (avail_w - bw) * 0.5)
            max_off_y = max(0.0, (avail_d - bd) * 0.5)
            cx = (x0 + x1) * 0.5 + float(self.rng.uniform(-max_off_x, max_off_x))
            cy = (y0 + y1) * 0.5 + float(self.rng.uniform(-max_off_y, max_off_y))

            names = spec["names"]
            base_name = names[b_idx % len(names)]
            name = base_name if b_idx < len(names) else f"{base_name} #{b_idx + 1}"

            self.buildings.append(
                Building(
                    id=f"bldg_{b_idx:03d}",
                    name=name,
                    kind=kind,
                    x=cx,
                    y=cy,
                    z=0.0,
                    width=bw,
                    depth=bd,
                    height=bh,
                    color_hex=spec["color_hex"],
                    capacity=int(spec["capacity"]),
                )
            )
            b_idx += 1

    def _generate_vehicles(self) -> None:
        if not self.roads:
            return
        num_vehicles = max(6, min(12, len(self.roads)))
        for idx in range(num_vehicles):
            kind = VEHICLE_KINDS[idx % len(VEHICLE_KINDS)]
            spec = VEHICLE_SPECS[kind]
            seg = self.roads[idx % len(self.roads)]

            t = float(self.rng.uniform(0.1, 0.9))
            vx = seg.x1 + t * (seg.x2 - seg.x1)
            vy = seg.y1 + t * (seg.y2 - seg.y1)
            forward = bool(self.rng.integers(0, 2) == 1)
            tx, ty = (seg.x2, seg.y2) if forward else (seg.x1, seg.y1)
            heading = math.atan2(ty - vy, tx - vx)

            self.vehicles.append(
                Vehicle(
                    id=f"veh_{idx:03d}",
                    kind=kind,
                    x=vx,
                    y=vy,
                    z=0.0,
                    heading=heading,
                    speed=float(spec["speed"]) * float(self.rng.uniform(0.85, 1.15)),
                    color_hex=spec["color_hex"],
                    road_id=seg.id,
                    target_x=tx,
                    target_y=ty,
                )
            )

    def is_on_road(self, x: float, y: float) -> bool:
        """Return True if (x, y) lies within any road segment's width."""
        return any(seg.contains_point(x, y) for seg in self.roads)

    def is_blocked(self, x: float, y: float) -> bool:
        """Return True if (x, y) is inside a solid (non-park) building footprint."""
        for b in self.buildings:
            if b.kind != "park" and b.contains_point(x, y, margin=0.35):
                return True
        return False

    def building_at(self, x: float, y: float, margin: float = 0.0) -> Optional[Building]:
        """Return the building containing (x, y) within optional margin, if any."""
        for b in self.buildings:
            if b.contains_point(x, y, margin=margin):
                return b
        return None

    def nearest_building(self, x: float, y: float, kind: Optional[str] = None) -> Optional[Building]:
        """Return the nearest building to (x, y), optionally filtered by kind."""
        candidates = [b for b in self.buildings if kind is None or b.kind == kind]
        if not candidates:
            return None
        return min(candidates, key=lambda b: math.hypot(b.x - x, b.y - y))

    def nearest_road(self, x: float, y: float) -> Optional[RoadSegment]:
        """Return the nearest road segment to (x, y)."""
        if not self.roads:
            return None
        return min(self.roads, key=lambda r: r.distance_to_point(x, y))

    def _pick_next_segment(self, vehicle: Vehicle, current_seg: RoadSegment) -> None:
        """Pick an intersecting road segment or reverse along the current one."""
        intersecting = [
            seg
            for seg in self.roads
            if seg.id != current_seg.id and seg.distance_to_point(vehicle.x, vehicle.y) <= 0.25
        ]
        if intersecting and float(self.rng.random()) < 0.6:
            next_seg = intersecting[int(self.rng.integers(0, len(intersecting)))]
            d1 = math.hypot(next_seg.x1 - vehicle.x, next_seg.y1 - vehicle.y)
            d2 = math.hypot(next_seg.x2 - vehicle.x, next_seg.y2 - vehicle.y)
            if d1 >= d2:
                vehicle.target_x, vehicle.target_y = next_seg.x1, next_seg.y1
            else:
                vehicle.target_x, vehicle.target_y = next_seg.x2, next_seg.y2
            vehicle.road_id = next_seg.id
        else:
            # Reverse on current segment
            d1 = math.hypot(current_seg.x1 - vehicle.x, current_seg.y1 - vehicle.y)
            d2 = math.hypot(current_seg.x2 - vehicle.x, current_seg.y2 - vehicle.y)
            if d1 >= d2:
                vehicle.target_x, vehicle.target_y = current_seg.x1, current_seg.y1
            else:
                vehicle.target_x, vehicle.target_y = current_seg.x2, current_seg.y2

    def step_vehicles(self, dt_scale: float = 1.0) -> None:
        """Advance all autonomous vehicles along road segments."""
        if dt_scale <= 0.0:
            return

        for v in self.vehicles:
            seg = self._road_by_id.get(v.road_id)
            if seg is None:
                continue

            dx = v.target_x - v.x
            dy = v.target_y - v.y
            dist = math.hypot(dx, dy)
            step = v.speed * float(dt_scale)

            if dist <= 1e-6 or step >= dist:
                v.x = v.target_x
                v.y = v.target_y
                self._pick_next_segment(v, seg)
                ndx = v.target_x - v.x
                ndy = v.target_y - v.y
                if abs(ndx) > 1e-6 or abs(ndy) > 1e-6:
                    v.heading = math.atan2(ndy, ndx)
            else:
                v.x += (dx / dist) * step
                v.y += (dy / dist) * step
                v.heading = math.atan2(dy, dx)

    def move_player(self, dx: float, dy: float) -> Tuple[float, float]:
        """Convenience helper to move the city's player avatar."""
        return self.player_avatar.move(dx, dy, self)

    def city_snapshot(self) -> Dict[str, Any]:
        """Static city layout (roads & buildings) for 3D initialization."""
        return {
            "seed": self.seed,
            "width": self.width,
            "height": self.height,
            "roads": [r.snapshot() for r in self.roads],
            "buildings": [b.snapshot() for b in self.buildings],
        }

    def dynamic_city_snapshot(self) -> Dict[str, Any]:
        """Dynamic city entities (vehicles & player avatar) per tick."""
        return {
            "vehicles": [v.snapshot() for v in self.vehicles],
            "player_avatar": self.player_avatar.snapshot(),
        }
