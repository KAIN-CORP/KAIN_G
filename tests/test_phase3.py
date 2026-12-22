import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from tests.common import run
s, logs = run(250, 4)
assert len(logs["births"]) > 0
# genetic drift generations
import json
d = json.load(open("logs/run_log.json"))
assert len(d["genetic_drift"]) >= 1
print("PHASE3 OK: births", len(logs["births"]), "drift", d["genetic_drift"])