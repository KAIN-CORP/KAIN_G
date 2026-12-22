"""Spatial hash grid for O(1) neighborhood lookups at large population scales."""
from __future__ import annotations

from collections import defaultdict
from typing import Dict, List, Tuple, TYPE_CHECKING

if TYPE_CHECKING:
    from .organism import Organism


class SpatialHashGrid:
    """Fixed-cell 2D spatial partitioning over continuous world coordinates."""

    def __init__(self, width: float, height: float, cell_size: float = 5.0):
        self.width = width
        self.height = height
        self.cell_size = max(1.0, float(cell_size))
        self.cols = max(1, int(width // self.cell_size) + 1)
        self.rows = max(1, int(height // self.cell_size) + 1)
        self.cells: Dict[Tuple[int, int], List["Organism"]] = defaultdict(list)

    def clear(self) -> None:
        self.cells.clear()

    def _cell_coords(self, x: float, y: float) -> Tuple[int, int]:
        cx = max(0, min(self.cols - 1, int(x // self.cell_size)))
        cy = max(0, min(self.rows - 1, int(y // self.cell_size)))
        return cx, cy

    def insert(self, org: "Organism") -> None:
        self.cells[self._cell_coords(org.x, org.y)].append(org)

    def rebuild(self, organisms: List["Organism"]) -> None:
        self.cells.clear()
        for org in organisms:
            if org.status != "deceased":
                self.cells[self._cell_coords(org.x, org.y)].append(org)

    def query_radius(
        self,
        x: float,
        y: float,
        radius: float,
        exclude_id: str | None = None,
        limit: int | None = None,
    ) -> List["Organism"]:
        cx, cy = self._cell_coords(x, y)
        cell_span = int(radius // self.cell_size) + 1
        r2 = radius * radius
        results: List["Organism"] = []

        x_min = max(0, cx - cell_span)
        x_max = min(self.cols - 1, cx + cell_span)
        y_min = max(0, cy - cell_span)
        y_max = min(self.rows - 1, cy + cell_span)

        for gx in range(x_min, x_max + 1):
            for gy in range(y_min, y_max + 1):
                bucket = self.cells.get((gx, gy))
                if not bucket:
                    continue
                for org in bucket:
                    if org.status == "deceased" or org.id == exclude_id:
                        continue
                    dx = org.x - x
                    dy = org.y - y
                    if dx * dx + dy * dy <= r2:
                        results.append(org)
                        if limit is not None and len(results) >= limit:
                            return results
        return results

    def stats(self) -> Dict[str, float]:
        occupied = len(self.cells)
        total_items = sum(len(v) for v in self.cells.values())
        return {
            "occupied_cells": occupied,
            "total_cells": self.cols * self.rows,
            "avg_per_occupied_cell": round(total_items / max(1, occupied), 2),
        }
