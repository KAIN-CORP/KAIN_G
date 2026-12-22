import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from tests.common import run
s, logs = run(200, 8)
assert len(logs["discoveries"]) > 0
assert os.path.exists("data/writing_objects.json")
print("PHASE7 OK: discoveries", len(logs["discoveries"]))