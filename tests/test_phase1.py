import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from sim.world import World
w = World(seed=2)
w.advance_tick()
assert hasattr(w, "weather") and hasattr(w, "season")
# day/night changes over ticks
night_seen = False
for _ in range(30):
    w.advance_tick()
    if w.is_night: night_seen = True
assert night_seen
# hazards list attribute
assert isinstance(w.hazards, list)
print("PHASE1 OK: season", w.season, "weather", w.weather)