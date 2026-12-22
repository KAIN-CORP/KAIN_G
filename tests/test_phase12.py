import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from sim.discovery import DiscoverySystem
from sim.genesis_creatures import CreatureDesigner, TrainingArena, can_unlock
ds = DiscoverySystem()
# simulate enough discoveries
for i in range(6):
    ds.discovered_global.add(f"d{i}")
assert can_unlock(ds)
print("PHASE12 OK: unlock", can_unlock(ds))