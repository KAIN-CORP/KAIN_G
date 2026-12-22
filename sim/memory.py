"""Persistent memory database per individual (SQLite)."""
import sqlite3
import json
import os
from pathlib import Path
from .config import DB_DIR

class MemoryDB:
    def __init__(self, creature_id):
        self.creature_id = creature_id
        self.path = DB_DIR / f"{creature_id}.sqlite"
        self.conn = sqlite3.connect(str(self.path), check_same_thread=False)
        self.conn.execute("""CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tick INTEGER,
            x INTEGER,
            y INTEGER,
            action TEXT,
            emotion TEXT,
            world TEXT,
            importance REAL DEFAULT 0.5,
            tags TEXT
        )""")
        self.conn.execute("""CREATE TABLE IF NOT EXISTS concepts (
            key TEXT PRIMARY KEY,
            value TEXT,
            updated_tick INTEGER
        )""")
        self.conn.commit()

    def log_event(self, tick, x, y, action, emotion, world_summary=None, importance=0.5, tags=None):
        self.conn.execute(
            "INSERT INTO events (tick,x,y,action,emotion,world,importance,tags) VALUES (?,?,?,?,?,?,?,?)",
            (tick, x, y, action, json.dumps(emotion), json.dumps(world_summary or {}), importance, json.dumps(tags or []))
        )
        # batched commit: committed in close()/_finalize for speed

    def retrieve(self, query_tags=None, limit=10, min_importance=0.0):
        # relevance-based: recent + important + tag match
        cur = self.conn.execute(
            "SELECT tick,x,y,action,emotion,importance,tags FROM events WHERE importance>=? ORDER BY tick DESC LIMIT 200",
            (min_importance,)
        )
        rows = cur.fetchall()
        scored = []
        qtags = set(query_tags or [])
        for r in rows:
            tags = set(json.loads(r[6]) if r[6] else [])
            score = r[5]  # importance
            # recency
            score += 0.3 * (r[0] / max(1, self._max_tick()))
            # tag overlap
            if qtags and (qtags & tags):
                score += 0.5
            scored.append((score, r))
        scored.sort(key=lambda s: -s[0])
        out = []
        for score, r in scored[:limit]:
            out.append({
                "tick": r[0], "x": r[1], "y": r[2], "action": r[3],
                "emotion": json.loads(r[4]), "importance": r[5], "tags": json.loads(r[6])
            })
        return out

    def _max_tick(self):
        cur = self.conn.execute("SELECT MAX(tick) FROM events")
        v = cur.fetchone()[0]
        return v or 1

    def count(self):
        return self.conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]

    def recent_actions_summary(self, n=20):
        cur = self.conn.execute("SELECT action FROM events ORDER BY tick DESC LIMIT ?", (n,))
        return [r[0] for r in cur.fetchall()]

    def set_concept(self, key, value, tick):
        self.conn.execute("INSERT OR REPLACE INTO concepts (key,value,updated_tick) VALUES (?,?,?)",
                          (key, json.dumps(value), tick))

    def get_concept(self, key):
        cur = self.conn.execute("SELECT value FROM concepts WHERE key=?", (key,))
        r = cur.fetchone()
        return json.loads(r[0]) if r else None

    def close(self):
        try:
            self.conn.commit()
        except Exception:
            pass
        self.conn.close()