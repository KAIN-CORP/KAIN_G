"""God channel: one-way miracles in, one-way prayers out, dashboard."""
import json
import random
from pathlib import Path
from .config import DATA_DIR

class GodChannel:
    def __init__(self):
        self.miracles_queue = []  # list of {tick, type, target, payload}
        self.prayers = []  # list of {tick, creature, signal, context}
        self.myths = []  # LLM-narrated myths in agents' voice
        self.events = {"births":0,"deaths":0,"discoveries":0}

    def trigger_miracle(self, miracle_type, tick, target=None, payload=None):
        self.miracles_queue.append({"tick": tick, "type": miracle_type, "target": target, "payload": payload or {}})

    def apply_miracles(self, creatures, world, tick):
        applied = []
        remaining = []
        for m in self.miracles_queue:
            if m["tick"] <= tick:
                self._apply_one(m, creatures, world)
                applied.append(m)
            else:
                remaining.append(m)
        self.miracles_queue = remaining
        return applied

    def _apply_one(self, m, creatures, world):
        t = m["type"]
        if t == "abundant_food":
            for row in world.tiles:
                for tile in row:
                    tile.resources["food"] = min(5.0, tile.resources.get("food",0)+2.0)
        elif t == "heal_all":
            for c in creatures:
                if c.alive:
                    c.needs.health = 1.0
        elif t == "storm":
            world.hazards.append({"tick": world.tick, "x": world.width//2, "y": world.height//2, "kind":"storm", "radius":10, "duration":30})
        elif t == "bless":
            target = m.get("target")
            for c in creatures:
                if c.id == target and c.alive:
                    c.needs.health = 1.0
                    c.needs.comfort = 1.0
        # log as unexplained phenomenon -> prayers target

    def log_prayer(self, creature, signal, context, tick):
        self.prayers.append({"tick": tick, "creature": creature.id, "signal": signal, "context": context})

    def add_myth(self, text, creature_id, tick):
        self.myths.append({"tick": tick, "creature": creature_id, "text": text})

    def record_birth(self):
        self.events["births"] += 1

    def record_death(self):
        self.events["deaths"] += 1

    def record_discovery(self):
        self.events["discoveries"] += 1

    def dashboard_state(self, creatures, world):
        alive = [c for c in creatures if c.alive]
        humans = [c for c in alive if c.species=="human"]
        return {
            "tick": world.tick,
            "day": world.day,
            "season": world.season,
            "population": len(alive),
            "humans": len(humans),
            "voices": len([c for c in humans if c.tier=="voice"]),
            "events": self.events,
            "prayers": self.prayers[-20:],
            "myths": self.myths[-10:],
            "miracles_pending": len(self.miracles_queue),
        }

    def save(self, path=None):
        path = path or (DATA_DIR / "god_state.json")
        with open(path, "w") as f:
            json.dump({"prayers": self.prayers[-200:], "myths": self.myths[-50:], "events": self.events}, f, indent=2, default=str)