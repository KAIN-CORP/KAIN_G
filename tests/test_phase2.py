import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from tests.common import run
s, logs = run(60, 3)
humans = [c for c in s.creatures if c.species=="human" and c.alive]
assert len(humans) >= 2
h = humans[0]
assert hasattr(h.needs, "hunger") and hasattr(h.needs, "curiosity")
print("PHASE2 OK: humans", len(humans))