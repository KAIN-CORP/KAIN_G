import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from tests.common import run
s, logs = run(120, 5)
# memory dbs exist
assert os.path.exists("data/memory/adam.sqlite")
import sqlite3
conn = sqlite3.connect("data/memory/adam.sqlite")
assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] > 0
# retrieval
from sim.memory import MemoryDB
m = MemoryDB("adam")
assert len(m.retrieve(limit=5)) > 0
m.close()
print("PHASE4 OK: memory events")