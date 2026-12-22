import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from tests.common import run
s, logs = run(200, 9)
tiers = set(c.tier for c in s.creatures if c.alive)
assert "instinct" in tiers
print("PHASE8 OK: tiers", tiers)