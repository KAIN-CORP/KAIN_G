import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from tests.common import run
s, logs = run(120, 7)
assert len(s.signal_channel.log) > 0
print("PHASE6 OK: signals", len(s.signal_channel.log))