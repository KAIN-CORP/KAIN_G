"""Discovery: combinable objects, trial-based discovery, shared memory/writing."""
import random
import json
from pathlib import Path
from .config import DATA_DIR

# Base objects/materials
MATERIALS = ["stone", "wood", "fiber", "clay", "metal_ore", "food"]
# Recipes: combination -> discovery
RECIPES = {
    frozenset(["stone","stone"]): "sharp_stone",
    frozenset(["wood","fiber"]): "binding",
    frozenset(["sharp_stone","wood"]): "spear",
    frozenset(["clay","fire"]): "pottery",
    frozenset(["wood","wood"]): "fire_drill",
    frozenset(["fiber","fiber"]): "rope",
    frozenset(["sharp_stone","fiber"]): "knife",
    frozenset(["stone","clay"]): "grindstone",
    frozenset(["metal_ore","fire"]): "smelting",
    frozenset(["rope","wood"]): "bow",
    frozenset(["sharp_stone","wood","fiber"]): "axe",
}
# seed milestones stripped to principles: tool use, fire, pottery, metallurgy, writing
MILESTONE_PRINCIPLES = ["tool_use","fire_control","pottery","metallurgy","writing","agriculture","wheel"]

class DiscoverySystem:
    def __init__(self):
        self.discovered_global = set()  # discoveries made by anyone
        self.writing_objects = {}  # location -> set of discoveries (shared memory)
        self.trial_log = []

    def try_combine(self, creature, items, tick, rng=None):
        rng = rng or random.Random()
        rng.random()
        fs = frozenset(items)
        # direct recipe
        if fs in RECIPES:
            disc = RECIPES[fs]
            if disc not in creature.discoveries:
                creature.discoveries.add(disc)
                self.discovered_global.add(disc)
                self.trial_log.append({"tick": tick, "creature": creature.id, "items": list(items), "discovery": disc})
                return disc
        # trial-based: small chance discovery for any combo
        if rng.random() < 0.02:
            disc = "novel_" + "_".join(sorted(items))
            creature.discoveries.add(disc)
            self.discovered_global.add(disc)
            self.trial_log.append({"tick": tick, "creature": creature.id, "items": list(items), "discovery": disc})
            return disc
        self.trial_log.append({"tick": tick, "creature": creature.id, "items": list(items), "discovery": None})
        return None

    def place_writing(self, x, y, discoveries, tick):
        key = (x,y)
        self.writing_objects.setdefault(key, set()).update(discoveries)
        # persist to file
        path = DATA_DIR / "writing_objects.json"
        data = {}
        if path.exists():
            try:
                data = json.loads(path.read_text())
            except Exception:
                data = {}
        data[f"{x},{y}"] = sorted(self.writing_objects[key])
        path.write_text(json.dumps(data, indent=2))

    def read_writing(self, creature, x, y):
        key = (x,y)
        discs = self.writing_objects.get(key, set())
        # also load from file
        path = DATA_DIR / "writing_objects.json"
        if path.exists():
            try:
                data = json.loads(path.read_text())
                discs = discs | set(data.get(f"{x},{y}", []))
            except Exception:
                pass
        for d in discs:
            creature.discoveries.add(d)
        return discs

    def inherit_discoveries(self, parent, child):
        # descendants inherit parent discoveries
        child.discoveries = set(parent.discoveries)

    def progress_score(self):
        return len(self.discovered_global)

    def unlock_genesis_threshold(self):
        return self.progress_score() >= 5