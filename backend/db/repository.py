"""SQLite persistence repository for checkpoints, organisms, genealogy, social graph, discoveries, and audit logs."""
from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.db.base import BaseEvolifeRepository
from backend.db.migrations import apply_migrations


class EvolifeRepository(BaseEvolifeRepository):
    """Thread-safe SQLite WAL repository with full checkpoint/recovery support."""

    backend_name = "sqlite"

    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._closed = False
        self.conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL;")
        self.conn.execute("PRAGMA synchronous=NORMAL;")
        self.schema_version = apply_migrations(self.conn)

    def close(self) -> None:
        with self._lock:
            if self._closed:
                return
            self._closed = True
            self.conn.commit()
            self.conn.close()

    def log_audit(self, actor: str, action: str, allowed: bool, details: Dict[str, Any]) -> None:
        with self._lock:
            self.conn.execute(
                "INSERT INTO audit_logs (timestamp, actor, action, allowed, details_json) VALUES (?, ?, ?, ?, ?)",
                (datetime.now(timezone.utc).isoformat(), actor, action, 1 if allowed else 0, json.dumps(details)),
            )
            self.conn.commit()

    def get_audit_logs(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self.conn.execute(
                "SELECT id, timestamp, actor, action, allowed, details_json FROM audit_logs ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [
            {
                "id": r["id"],
                "timestamp": r["timestamp"],
                "actor": r["actor"],
                "action": r["action"],
                "allowed": bool(r["allowed"]),
                "details": json.loads(r["details_json"]),
            }
            for r in rows
        ]

    def save_user_config(self, key: str, value: Any) -> None:
        with self._lock:
            self.conn.execute(
                "INSERT OR REPLACE INTO user_configs (key, value_json, updated_at) VALUES (?, ?, ?)",
                (key, json.dumps(value), datetime.now(timezone.utc).isoformat()),
            )
            self.conn.commit()

    def save_checkpoint(
        self,
        run_id: str,
        world_state: Dict[str, Any],
        sim_meta: Dict[str, Any],
        organisms_rows: List[Dict[str, Any]],
        genealogy_events: List[Dict[str, Any]],
        social_edges: List[Dict[str, Any]],
        messages: List[Dict[str, Any]],
        discoveries: List[Dict[str, Any]],
        generation_stats: Dict[int, Dict[str, Any]],
        tick_metrics: List[Dict[str, Any]],
        lab_tasks: Optional[List[Dict[str, Any]]] = None,
    ) -> int:
        now = datetime.now(timezone.utc).isoformat()
        with self._lock:
            cur = self.conn.cursor()
            cur.execute(
                """
                INSERT INTO checkpoints (
                    run_id, tick, day, season, weather, seed,
                    alive_count, max_generation, created_at, world_state_json, sim_meta_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    world_state["tick"],
                    world_state["day"],
                    world_state["season"],
                    world_state["weather"],
                    world_state["seed"],
                    sim_meta["alive_count"],
                    sim_meta["max_generation"],
                    now,
                    json.dumps(world_state),
                    json.dumps(sim_meta),
                ),
            )
            checkpoint_id = int(cur.lastrowid)

            # Upsert organisms cleanly (replace snapshot for active run recovery)
            cur.execute("DELETE FROM organisms WHERE run_id = ?", (run_id,))
            cur.executemany(
                """
                INSERT INTO organisms (
                    id, run_id, generation, parent_ids_json, birth_timestamp, birth_tick,
                    age, status, lineage_id, x, y, z, heading, energy, health, hunger,
                    genetics_json, learning_json, metrics_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        o["id"],
                        run_id,
                        o["generation"],
                        json.dumps(o["parent_ids"]),
                        o["birth_timestamp"],
                        o["birth_tick"],
                        o["age"],
                        o["status"],
                        o["lineage_id"],
                        o["x"],
                        o["y"],
                        o["z"],
                        o["heading"],
                        o["energy"],
                        o["health"],
                        o["hunger"],
                        json.dumps(o["genetics"]),
                        json.dumps(o["learning"]),
                        json.dumps(o["metrics"]),
                    )
                    for o in organisms_rows
                ],
            )

            # Genealogy
            cur.execute("DELETE FROM genealogy WHERE run_id = ?", (run_id,))
            cur.executemany(
                """
                INSERT INTO genealogy (run_id, tick, child_id, parent_ids_json, generation, lineage_id, mutations_json)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        run_id,
                        g["tick"],
                        g["child_id"],
                        json.dumps(g["parent_ids"]),
                        g["generation"],
                        g["lineage_id"],
                        json.dumps(g["mutations"]),
                    )
                    for g in genealogy_events
                ],
            )

            # Social links
            cur.execute("DELETE FROM social_links WHERE run_id = ?", (run_id,))
            cur.executemany(
                """
                INSERT INTO social_links (edge_key, run_id, source_id, target_id, weight, updated_tick)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        f"{e['source']}::{e['target']}",
                        run_id,
                        e["source"],
                        e["target"],
                        e["weight"],
                        world_state["tick"],
                    )
                    for e in social_edges
                ],
            )

            # Messages
            cur.executemany(
                """
                INSERT OR IGNORE INTO messages (id, run_id, tick, sender_id, receiver_ids_json, topic, payload_json, convention_token)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        m["id"],
                        run_id,
                        m["tick"],
                        m["sender_id"],
                        json.dumps(m["receiver_ids"]),
                        m["topic"],
                        json.dumps(m["payload"]),
                        m["convention_token"],
                    )
                    for m in messages
                ],
            )

            # Discoveries
            cur.executemany(
                """
                INSERT OR REPLACE INTO discoveries (
                    discovery_id, run_id, task_id, discoverer_id, discoverer_group_json,
                    timestamp, tick, conditions_json, solution_json, verification_result,
                    verification_details, reproducibility_score, sharing_history_json, origin
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        d["discovery_id"],
                        run_id,
                        d["task_id"],
                        d["discoverer_id"],
                        json.dumps(d["discoverer_group"]),
                        d["timestamp"],
                        d["tick"],
                        json.dumps(d["experimental_conditions"]),
                        json.dumps(d["proposed_solution"]),
                        1 if d["verification_result"] else 0,
                        d["verification_details"],
                        d["reproducibility_score"],
                        json.dumps(d["sharing_history"]),
                        d["origin"],
                    )
                    for d in discoveries
                ],
            )

            # Generation stats
            for gen, st in generation_stats.items():
                cur.execute(
                    """
                    INSERT OR REPLACE INTO generation_stats (
                        generation, run_id, alive_count, avg_energy, avg_health,
                        avg_knowledge, avg_fitness, diversity_index, trait_means_json, last_seen_tick
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        gen,
                        run_id,
                        st["alive_count"],
                        st["avg_energy"],
                        st["avg_health"],
                        st["avg_knowledge"],
                        st["avg_fitness"],
                        st["diversity_index"],
                        json.dumps(st["trait_means"]),
                        st["last_seen_tick"],
                    ),
                )

            # Tick metrics
            cur.executemany(
                """
                INSERT OR REPLACE INTO tick_metrics (
                    tick, run_id, population, births, deaths, diversity_index, avg_knowledge, avg_reward, total_biomass
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        tm["tick"],
                        run_id,
                        tm["population"],
                        tm["births"],
                        tm["deaths"],
                        tm["diversity_index"],
                        tm["avg_knowledge"],
                        tm["avg_reward"],
                        tm["total_biomass"],
                    )
                    for tm in tick_metrics
                ],
            )

            # Lab tasks (custom and catalog snapshot for run_id)
            if lab_tasks:
                cur.executemany(
                    """
                    INSERT OR REPLACE INTO lab_tasks (
                        task_id, run_id, task_type, title, difficulty, description, conditions_json, origin, created_tick
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        (
                            t["task_id"],
                            run_id,
                            t["task_type"],
                            t["title"],
                            int(t.get("difficulty", 2)),
                            t["description"],
                            json.dumps(t.get("conditions", {})),
                            str(t.get("origin", "catalog")),
                            int(t.get("created_tick", 0)),
                        )
                        for t in lab_tasks
                    ],
                )

            self.conn.commit()
            return checkpoint_id

    def load_latest_checkpoint(self, checkpoint_id: Optional[int] = None) -> Optional[Dict[str, Any]]:
        with self._lock:
            if checkpoint_id is not None:
                cp = self.conn.execute("SELECT * FROM checkpoints WHERE id = ?", (checkpoint_id,)).fetchone()
            else:
                cp = self.conn.execute("SELECT * FROM checkpoints ORDER BY id DESC LIMIT 1").fetchone()
            if not cp:
                return None
            run_id = cp["run_id"]
            orgs = self.conn.execute("SELECT * FROM organisms WHERE run_id = ?", (run_id,)).fetchall()
            gens = self.conn.execute("SELECT * FROM genealogy WHERE run_id = ? ORDER BY id ASC", (run_id,)).fetchall()
            links = self.conn.execute("SELECT * FROM social_links WHERE run_id = ?", (run_id,)).fetchall()
            msgs = self.conn.execute("SELECT * FROM messages WHERE run_id = ? ORDER BY tick DESC LIMIT 200", (run_id,)).fetchall()
            discs = self.conn.execute("SELECT * FROM discoveries WHERE run_id = ? ORDER BY tick ASC", (run_id,)).fetchall()
            gen_stats = self.conn.execute("SELECT * FROM generation_stats WHERE run_id = ?", (run_id,)).fetchall()
            tmetrics = self.conn.execute(
                "SELECT * FROM tick_metrics WHERE run_id = ? ORDER BY tick DESC LIMIT 400", (run_id,)
            ).fetchall()
            tmetrics = list(reversed(tmetrics))
            ltasks = self.conn.execute(
                "SELECT * FROM lab_tasks WHERE run_id = ? ORDER BY created_tick ASC, task_id ASC", (run_id,)
            ).fetchall()

        return {
            "checkpoint": dict(cp),
            "world_state": json.loads(cp["world_state_json"]),
            "sim_meta": json.loads(cp["sim_meta_json"]),
            "organisms": [dict(r) for r in orgs],
            "genealogy": [dict(r) for r in gens],
            "social_links": [dict(r) for r in links],
            "messages": [dict(r) for r in msgs],
            "discoveries": [dict(r) for r in discs],
            "generation_stats": [dict(r) for r in gen_stats],
            "tick_metrics": [dict(r) for r in tmetrics],
            "lab_tasks": [dict(r) for r in ltasks],
        }

    def prune_checkpoints(self, keep_latest: int = 20) -> int:
        keep = max(2, int(keep_latest))
        with self._lock:
            rows = self.conn.execute("SELECT id, run_id FROM checkpoints ORDER BY id DESC").fetchall()
            if len(rows) <= keep:
                return 0
            to_delete = rows[keep:]
            delete_ids = [(r["id"],) for r in to_delete]
            kept_runs = {r["run_id"] for r in rows[:keep]}
            cand_runs = {r["run_id"] for r in to_delete} - kept_runs

            cur = self.conn.cursor()
            cur.executemany("DELETE FROM checkpoints WHERE id = ?", delete_ids)
            for rid in cand_runs:
                for tbl in ("organisms", "genealogy", "social_links", "messages", "generation_stats", "tick_metrics", "lab_tasks"):
                    cur.execute(f"DELETE FROM {tbl} WHERE run_id = ?", (rid,))
            self.conn.commit()
            return len(delete_ids)

    def save_dev_build(self, record: Dict[str, Any]) -> None:
        import uuid
        rec_id = str(record.get("id") or f"dev_{uuid.uuid4().hex[:10]}")
        with self._lock:
            self.conn.execute(
                """
                INSERT OR REPLACE INTO dev_history (
                    id, app_name, prompt, origin, generation_mode, timestamp,
                    files_json, test_passed, test_output, test_errors, trace_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    rec_id,
                    str(record.get("app_name", "evolife_app")),
                    str(record.get("prompt", "")),
                    str(record.get("origin", "user_guided_dev_agent")),
                    str(record.get("generation_mode", "deterministic_fallback")),
                    str(record.get("timestamp", datetime.now(timezone.utc).isoformat())),
                    json.dumps(record.get("files", [])),
                    1 if record.get("test_passed") else 0,
                    str(record.get("test_output", "")),
                    str(record.get("test_errors", "")),
                    json.dumps(record.get("trace", [])),
                ),
            )
            self.conn.commit()

    def list_dev_builds(self, limit: int = 25) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self.conn.execute(
                "SELECT * FROM dev_history ORDER BY timestamp DESC LIMIT ?", (limit,)
            ).fetchall()
        return [
            {
                "id": r["id"],
                "app_name": r["app_name"],
                "prompt": r["prompt"],
                "origin": r["origin"],
                "generation_mode": r["generation_mode"],
                "timestamp": r["timestamp"],
                "files": json.loads(r["files_json"]),
                "test_passed": bool(r["test_passed"]),
                "test_output": r["test_output"],
                "test_errors": r["test_errors"],
                "trace": json.loads(r["trace_json"]),
            }
            for r in rows
        ]

    def list_checkpoints(self, limit: int = 20) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self.conn.execute(
                """
                SELECT id, run_id, tick, day, season, weather, seed, alive_count, max_generation, created_at
                FROM checkpoints ORDER BY id DESC LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    def database_stats(self) -> Dict[str, Any]:
        tables = [
            "checkpoints",
            "organisms",
            "genealogy",
            "social_links",
            "messages",
            "discoveries",
            "generation_stats",
            "tick_metrics",
            "lab_tasks",
            "dev_history",
            "audit_logs",
            "user_configs",
        ]
        counts = {}
        with self._lock:
            for t in tables:
                counts[t] = self.conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        size_bytes = self.db_path.stat().st_size if self.db_path.exists() else 0
        return {
            "backend": "sqlite",
            "sqlite_path": str(self.db_path),
            "size_kb": round(size_bytes / 1024.0, 2),
            "schema_version": self.schema_version,
            "table_counts": counts,
        }
