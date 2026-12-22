import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from tests.common import run
s, logs = run(150, 6)
# voice humans have self_concept
voices = [c for c in s.creatures if c.tier=="voice" and c.alive]
assert voices
v = voices[0]
assert isinstance(v.self_concept, dict)
# narrative possibly set
print("PHASE5 OK: self_concept", v.self_concept)