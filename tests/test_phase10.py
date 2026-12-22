import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from tests.common import run
s, logs = run(120, 10)
# god channel prayers may exist; dashboard state
state = s.god.dashboard_state(s.creatures, s.world)
assert "population" in state
print("PHASE10 OK: prayers", len(s.god.prayers), "myths", len(s.god.myths))