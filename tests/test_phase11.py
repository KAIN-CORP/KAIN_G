import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from sim.actions import RealWorldController
c = RealWorldController()
r = c.execute("smart_light_toggle", {"state":"on"}, trigger_source="adam")
assert r["ok"] is True
r2 = c.execute("arbitrary_code", {}, trigger_source="x")
assert r2["ok"] is False
print("PHASE11 OK")