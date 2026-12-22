import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from sim.timecomp import TimeCompression
tc = TimeCompression()
print(tc.tick_to_real_date(1000))
assert "Year" in tc.tick_to_real_date(1000)
print("PHASE9 OK")