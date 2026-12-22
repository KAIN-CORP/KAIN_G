"""Optional PostgreSQL persistence backend implementing BaseEvolifeRepository."""
from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

from backend.db.base import BaseEvolifeRepository

PG_MIGRATIONS: List[tuple[int, str, List[str]]] = [
    (
        1,
        "initial_evolife_schema_pg",
        [
            """
            CREATE TABLE IF NOT EXISTS checkpoints (
                id SERIAL PRIMARY KEY,
                run_id TEXT NOT NULL,
                tick INTEGER NOT NULL,
                day INTEGER NOT NULL,
                season TEXT NOT NULL,
                weather TEXT NOT NULL,
                seed BIGINT NOT NULL,
                alive_count INTEGER NOT NULL,
                max_generation INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                world_state_json TEXT NOT NULL,
                sim_meta_json TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS organisms (
                id TEXT PRIMARY KEY,
                run_id TEXT NOT NULL,
                generation INTEGER NOT NULL,
                parent_ids_json TEXT NOT NULL,
                birth_timestamp TEXT NOT NULL,
                birth_tick INTEGER NOT NULL,
                age INTEGER NOT NULL,
                status TEXT NOT NULL,
                lineage_id TEXT NOT NULL,
                x DOUBLE PRECISION NOT NULL,
                y DOUBLE PRECISION NOT NULL,
                z DOUBLE PRECISION NOT NULL,
                heading DOUBLE PRECISION NOT NULL,
                energy DOUBLE PRECISION NOT NULL,
                health DOUBLE PRECISION NOT NULL,
                hunger DOUBLE PRECISION NOT NULL,
                genetics_json TEXT NOT NULL,
                learning_json TEXT NOT NULL,
                metrics_json TEXT NOT NULL
            )
            """,
            "CREATE INDEX IF NOT EXISTS idx_pg_organisms_status ON organisms(status)",
            "CREATE INDEX IF NOT EXISTS idx_pg_organisms_gen ON organisms(generation)",
            """
            CREATE TABLE IF NOT EXISTS genealogy (
                id SERIAL PRIMARY KEY,
                run_id TEXT NOT NULL,
                tick INTEGER NOT NULL,
                child_id TEXT NOT NULL,
                parent_ids_json TEXT NOT NULL,
                generation INTEGER NOT NULL,
                lineage_id TEXT NOT NULL,
                mutations_json TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS social_links (
                edge_key TEXT PRIMARY KEY,
                run_id TEXT NOT NULL,
                source_id TEXT NOT NULL,
                target_id TEXT NOT NULL,
                weight DOUBLE PRECISION NOT NULL,
                updated_tick INTEGER NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS messages (
                id TEXT PRIMARY KEY,
                run_id TEXT NOT NULL,
                tick INTEGER NOT NULL,
                sender_id TEXT NOT NULL,
                receiver_ids_json TEXT NOT NULL,
                topic TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                convention_token TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS discoveries (
                discovery_id TEXT PRIMARY KEY,
                run_id TEXT NOT NULL,
                task_id TEXT NOT NULL,
                discoverer_id TEXT NOT NULL,
                discoverer_group_json TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                tick INTEGER NOT NULL,
                conditions_json TEXT NOT NULL,
                solution_json TEXT NOT NULL,
                verification_result INTEGER NOT NULL,
                verification_details TEXT NOT NULL,
                reproducibility_score DOUBLE PRECISION NOT NULL,
                sharing_history_json TEXT NOT NULL,
                origin TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS generation_stats (
                generation INTEGER PRIMARY KEY,
                run_id TEXT NOT NULL,
                alive_count INTEGER NOT NULL,
                avg_energy DOUBLE PRECISION NOT NULL,
                avg_health DOUBLE PRECISION NOT NULL,
                avg_knowledge DOUBLE PRECISION NOT NULL,
                avg_fitness DOUBLE PRECISION NOT NULL,
                diversity_index DOUBLE PRECISION NOT NULL,
                trait_means_json TEXT NOT NULL,
                last_seen_tick INTEGER NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS audit_logs (
                id SERIAL PRIMARY KEY,
                timestamp TEXT NOT NULL,
                actor TEXT NOT NULL,
                action TEXT NOT NULL,
                allowed INTEGER NOT NULL,
                details_json TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS user_configs (
                key TEXT PRIMARY KEY,
                value_json TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """,
        ],
    ),
    (
        2,
        "add_tick_metrics_timeseries_pg",
        [
            """
            CREATE TABLE IF NOT EXISTS tick_metrics (
                tick INTEGER PRIMARY KEY,
                run_id TEXT NOT NULL,
                population INTEGER NOT NULL,
                births INTEGER NOT NULL,
                deaths INTEGER NOT NULL,
                diversity_index DOUBLE PRECISION NOT NULL,
                avg_knowledge DOUBLE PRECISION NOT NULL,
                avg_reward DOUBLE PRECISION NOT NULL,
                total_biomass DOUBLE PRECISION NOT NULL
            )
            """
        ],
    ),
    (
        3,
        "scope_tables_by_run_id_pg",
        [
            """
            CREATE TABLE IF NOT EXISTS organisms_v3 (
                id TEXT NOT NULL,
                run_id TEXT NOT NULL,
                generation INTEGER NOT NULL,
                parent_ids_json TEXT NOT NULL,
                birth_timestamp TEXT NOT NULL,
                birth_tick INTEGER NOT NULL,
                age INTEGER NOT NULL,
                status TEXT NOT NULL,
                lineage_id TEXT NOT NULL,
                x DOUBLE PRECISION NOT NULL,
                y DOUBLE PRECISION NOT NULL,
                z DOUBLE PRECISION NOT NULL,
                heading DOUBLE PRECISION NOT NULL,
                energy DOUBLE PRECISION NOT NULL,
                health DOUBLE PRECISION NOT NULL,
                hunger DOUBLE PRECISION NOT NULL,
                genetics_json TEXT NOT NULL,
                learning_json TEXT NOT NULL,
                metrics_json TEXT NOT NULL,
                PRIMARY KEY (run_id, id)
            )
            """,
            """
            INSERT INTO organisms_v3
            SELECT id, run_id, generation, parent_ids_json, birth_timestamp, birth_tick,
                   age, status, lineage_id, x, y, z, heading, energy, health, hunger,
                   genetics_json, learning_json, metrics_json
            FROM organisms
            """,
            "DROP TABLE organisms",
            "ALTER TABLE organisms_v3 RENAME TO organisms",
            "CREATE INDEX IF NOT EXISTS idx_pg_organisms_status ON organisms(status)",
            "CREATE INDEX IF NOT EXISTS idx_pg_organisms_gen ON organisms(generation)",
            """
            CREATE TABLE IF NOT EXISTS generation_stats_v3 (
                generation INTEGER NOT NULL,
                run_id TEXT NOT NULL,
                alive_count INTEGER NOT NULL,
                avg_energy DOUBLE PRECISION NOT NULL,
                avg_health DOUBLE PRECISION NOT NULL,
                avg_knowledge DOUBLE PRECISION NOT NULL,
                avg_fitness DOUBLE PRECISION NOT NULL,
                diversity_index DOUBLE PRECISION NOT NULL,
                trait_means_json TEXT NOT NULL,
                last_seen_tick INTEGER NOT NULL,
                PRIMARY KEY (run_id, generation)
            )
            """,
            """
            INSERT INTO generation_stats_v3
            SELECT generation, run_id, alive_count, avg_energy, avg_health,
                   avg_knowledge, avg_fitness, diversity_index, trait_means_json, last_seen_tick
            FROM generation_stats
            """,
            "DROP TABLE generation_stats",
            "ALTER TABLE generation_stats_v3 RENAME TO generation_stats",
            """
            CREATE TABLE IF NOT EXISTS tick_metrics_v3 (
                tick INTEGER NOT NULL,
                run_id TEXT NOT NULL,
                population INTEGER NOT NULL,
                births INTEGER NOT NULL,
                deaths INTEGER NOT NULL,
                diversity_index DOUBLE PRECISION NOT NULL,
                avg_knowledge DOUBLE PRECISION NOT NULL,
                avg_reward DOUBLE PRECISION NOT NULL,
                total_biomass DOUBLE PRECISION NOT NULL,
                PRIMARY KEY (run_id, tick)
            )
            """,
            """
            INSERT INTO tick_metrics_v3
            SELECT tick, run_id, population, births, deaths, diversity_index,
                   avg_knowledge, avg_reward, total_biomass
            FROM tick_metrics
            """,
            "DROP TABLE tick_metrics",
            "ALTER TABLE tick_metrics_v3 RENAME TO tick_metrics",
        ],
    ),
    (
        4,
        "add_lab_tasks_and_dev_history_pg",
        [
            """
            CREATE TABLE IF NOT EXISTS lab_tasks (
                task_id TEXT NOT NULL,
                run_id TEXT NOT NULL,
                task_type TEXT NOT NULL,
                title TEXT NOT NULL,
                difficulty INTEGER NOT NULL,
                description TEXT NOT NULL,
                conditions_json TEXT NOT NULL,
                origin TEXT NOT NULL DEFAULT 'user_guided',
                created_tick INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (run_id, task_id)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS dev_history (
                id TEXT PRIMARY KEY,
                app_name TEXT NOT NULL,
                prompt TEXT NOT NULL,
                origin TEXT NOT NULL,
                generation_mode TEXT NOT NULL DEFAULT 'deterministic_fallback',
                timestamp TEXT NOT NULL,
                files_json TEXT NOT NULL,
                test_passed INTEGER NOT NULL,
                test_output TEXT NOT NULL,
                test_errors TEXT NOT NULL,
                trace_json TEXT NOT NULL
            )
            """,
        ],
    ),
]


def apply_postgres_migrations(conn: Any) -> int:
    with conn.cursor() as cur:
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                applied_at TEXT NOT NULL
            )
            """
        )
        cur.execute("SELECT version FROM schema_migrations")
        applied = {row[0] for row in cur.fetchall()}
        current = max(applied) if applied else 0

        for version, name, stmts in PG_MIGRATIONS:
            if version not in applied:
                for stmt in stmts:
                    cur.execute(stmt)
                cur.execute(
                    "INSERT INTO schema_migrations (version, name, applied_at) VALUES (%s, %s, %s)",
                    (version, name, datetime.now(timezone.utc).isoformat()),
                )
                current = version
    conn.commit()
    return current


class PostgresEvolifeRepository(BaseEvolifeRepository):
    """Thread-safe PostgreSQL repository using psycopg3 implementing EvolifeRepository contract."""

    backend_name = "postgresql"

    def __init__(self, dsn: str, connection_factory: Optional[Callable[[str], Any]] = None):
        self.dsn = dsn
        self._lock = threading.RLock()
        self._closed = False
        if connection_factory is not None:
            self.conn = connection_factory(dsn)
        else:
            import psycopg
            from psycopg.rows import dict_row
            self.conn = psycopg.connect(dsn, row_factory=dict_row)
        self.schema_version = apply_postgres_migrations(self.conn)

    def close(self) -> None:
        with self._lock:
            if self._closed:
                return
            self._closed = True
            try:
                self.conn.commit()
            finally:
                self.conn.close()

    def log_audit(self, actor: str, action: str, allowed: bool, details: Dict[str, Any]) -> None:
        with self._lock:
            with self.conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO audit_logs (timestamp, actor, action, allowed, details_json) VALUES (%s, %s, %s, %s, %s)",
                    (datetime.now(timezone.utc).isoformat(), actor, action, 1 if allowed else 0, json.dumps(details)),
                )
            self.conn.commit()

    def get_audit_logs(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._lock:
            with self.conn.cursor() as cur:
                cur.execute(
                    "SELECT id, timestamp, actor, action, allowed, details_json FROM audit_logs ORDER BY id DESC LIMIT %s",
                    (limit,),
                )
                rows = cur.fetchall()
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
            with self.conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO user_configs (key, value_json, updated_at)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (key) DO UPDATE SET value_json = EXCLUDED.value_json, updated_at = EXCLUDED.updated_at
                    """,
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
            with self.conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO checkpoints (
                        run_id, tick, day, season, weather, seed,
                        alive_count, max_generation, created_at, world_state_json, sim_meta_json
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING id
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
                row = cur.fetchone()
                checkpoint_id = int(row["id"] if isinstance(row, dict) else row[0])

                cur.execute("DELETE FROM organisms WHERE run_id = %s", (run_id,))
                if organisms_rows:
                    cur.executemany(
                        """
                        INSERT INTO organisms (
                            id, run_id, generation, parent_ids_json, birth_timestamp, birth_tick,
                            age, status, lineage_id, x, y, z, heading, energy, health, hunger,
                            genetics_json, learning_json, metrics_json
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (run_id, id) DO UPDATE SET
                            age = EXCLUDED.age, status = EXCLUDED.status,
                            x = EXCLUDED.x, y = EXCLUDED.y, z = EXCLUDED.z, heading = EXCLUDED.heading,
                            energy = EXCLUDED.energy, health = EXCLUDED.health, hunger = EXCLUDED.hunger,
                            learning_json = EXCLUDED.learning_json, metrics_json = EXCLUDED.metrics_json
                        """,
                        [
                            (
                                o["id"], run_id, o["generation"], json.dumps(o["parent_ids"]),
                                o["birth_timestamp"], o["birth_tick"], o["age"], o["status"],
                                o["lineage_id"], o["x"], o["y"], o["z"], o["heading"],
                                o["energy"], o["health"], o["hunger"],
                                json.dumps(o["genetics"]), json.dumps(o["learning"]), json.dumps(o["metrics"]),
                            )
                            for o in organisms_rows
                        ],
                    )

                cur.execute("DELETE FROM genealogy WHERE run_id = %s", (run_id,))
                if genealogy_events:
                    cur.executemany(
                        """
                        INSERT INTO genealogy (run_id, tick, child_id, parent_ids_json, generation, lineage_id, mutations_json)
                        VALUES (%s, %s, %s, %s, %s, %s, %s)
                        """,
                        [
                            (
                                run_id, g["tick"], g["child_id"], json.dumps(g["parent_ids"]),
                                g["generation"], g["lineage_id"], json.dumps(g["mutations"]),
                            )
                            for g in genealogy_events
                        ],
                    )

                cur.execute("DELETE FROM social_links WHERE run_id = %s", (run_id,))
                if social_edges:
                    cur.executemany(
                        """
                        INSERT INTO social_links (edge_key, run_id, source_id, target_id, weight, updated_tick)
                        VALUES (%s, %s, %s, %s, %s, %s)
                        ON CONFLICT (edge_key) DO UPDATE SET weight = EXCLUDED.weight, updated_tick = EXCLUDED.updated_tick
                        """,
                        [
                            (f"{e['source']}::{e['target']}", run_id, e["source"], e["target"], e["weight"], world_state["tick"])
                            for e in social_edges
                        ],
                    )

                if messages:
                    cur.executemany(
                        """
                        INSERT INTO messages (id, run_id, tick, sender_id, receiver_ids_json, topic, payload_json, convention_token)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (id) DO NOTHING
                        """,
                        [
                            (
                                m["id"], run_id, m["tick"], m["sender_id"], json.dumps(m["receiver_ids"]),
                                m["topic"], json.dumps(m["payload"]), m["convention_token"],
                            )
                            for m in messages
                        ],
                    )

                if discoveries:
                    cur.executemany(
                        """
                        INSERT INTO discoveries (
                            discovery_id, run_id, task_id, discoverer_id, discoverer_group_json,
                            timestamp, tick, conditions_json, solution_json, verification_result,
                            verification_details, reproducibility_score, sharing_history_json, origin
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (discovery_id) DO UPDATE SET
                            sharing_history_json = EXCLUDED.sharing_history_json,
                            verification_result = EXCLUDED.verification_result
                        """,
                        [
                            (
                                d["discovery_id"], run_id, d["task_id"], d["discoverer_id"],
                                json.dumps(d["discoverer_group"]), d["timestamp"], d["tick"],
                                json.dumps(d["experimental_conditions"]), json.dumps(d["proposed_solution"]),
                                1 if d["verification_result"] else 0, d["verification_details"],
                                d["reproducibility_score"], json.dumps(d["sharing_history"]), d["origin"],
                            )
                            for d in discoveries
                        ],
                    )

                for gen, st in generation_stats.items():
                    cur.execute(
                        """
                        INSERT INTO generation_stats (
                            generation, run_id, alive_count, avg_energy, avg_health,
                            avg_knowledge, avg_fitness, diversity_index, trait_means_json, last_seen_tick
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (run_id, generation) DO UPDATE SET
                            alive_count = EXCLUDED.alive_count,
                            avg_energy = EXCLUDED.avg_energy, avg_health = EXCLUDED.avg_health,
                            avg_knowledge = EXCLUDED.avg_knowledge, avg_fitness = EXCLUDED.avg_fitness,
                            diversity_index = EXCLUDED.diversity_index, trait_means_json = EXCLUDED.trait_means_json,
                            last_seen_tick = EXCLUDED.last_seen_tick
                        """,
                        (
                            gen, run_id, st["alive_count"], st["avg_energy"], st["avg_health"],
                            st["avg_knowledge"], st["avg_fitness"], st["diversity_index"],
                            json.dumps(st["trait_means"]), st["last_seen_tick"],
                        ),
                    )

                if tick_metrics:
                    cur.executemany(
                        """
                        INSERT INTO tick_metrics (
                            tick, run_id, population, births, deaths, diversity_index, avg_knowledge, avg_reward, total_biomass
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (run_id, tick) DO UPDATE SET
                            population = EXCLUDED.population, births = EXCLUDED.births, deaths = EXCLUDED.deaths,
                            diversity_index = EXCLUDED.diversity_index, avg_knowledge = EXCLUDED.avg_knowledge,
                            avg_reward = EXCLUDED.avg_reward, total_biomass = EXCLUDED.total_biomass
                        """,
                        [
                            (
                                tm["tick"], run_id, tm["population"], tm["births"], tm["deaths"],
                                tm["diversity_index"], tm["avg_knowledge"], tm["avg_reward"], tm["total_biomass"],
                            )
                            for tm in tick_metrics
                        ],
                    )

                if lab_tasks:
                    cur.executemany(
                        """
                        INSERT INTO lab_tasks (
                            task_id, run_id, task_type, title, difficulty, description, conditions_json, origin, created_tick
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (run_id, task_id) DO UPDATE SET
                            title = EXCLUDED.title, description = EXCLUDED.description, conditions_json = EXCLUDED.conditions_json
                        """,
                        [
                            (
                                t["task_id"], run_id, t["task_type"], t["title"], int(t.get("difficulty", 2)),
                                t["description"], json.dumps(t.get("conditions", {})),
                                str(t.get("origin", "catalog")), int(t.get("created_tick", 0)),
                            )
                            for t in lab_tasks
                        ],
                    )

            self.conn.commit()
            return checkpoint_id

    def load_latest_checkpoint(self, checkpoint_id: Optional[int] = None) -> Optional[Dict[str, Any]]:
        with self._lock:
            with self.conn.cursor() as cur:
                if checkpoint_id is not None:
                    cur.execute("SELECT * FROM checkpoints WHERE id = %s", (checkpoint_id,))
                else:
                    cur.execute("SELECT * FROM checkpoints ORDER BY id DESC LIMIT 1")
                cp = cur.fetchone()
                if not cp:
                    return None
                cp_dict = dict(cp)
                run_id = cp_dict["run_id"]
                cur.execute("SELECT * FROM organisms WHERE run_id = %s", (run_id,))
                orgs = [dict(r) for r in cur.fetchall()]
                cur.execute("SELECT * FROM genealogy WHERE run_id = %s ORDER BY id ASC", (run_id,))
                gens = [dict(r) for r in cur.fetchall()]
                cur.execute("SELECT * FROM social_links WHERE run_id = %s", (run_id,))
                links = [dict(r) for r in cur.fetchall()]
                cur.execute("SELECT * FROM messages WHERE run_id = %s ORDER BY tick DESC LIMIT 200", (run_id,))
                msgs = [dict(r) for r in cur.fetchall()]
                cur.execute("SELECT * FROM discoveries WHERE run_id = %s ORDER BY tick ASC", (run_id,))
                discs = [dict(r) for r in cur.fetchall()]
                cur.execute("SELECT * FROM generation_stats WHERE run_id = %s", (run_id,))
                gen_stats = [dict(r) for r in cur.fetchall()]
                cur.execute("SELECT * FROM tick_metrics WHERE run_id = %s ORDER BY tick DESC LIMIT 400", (run_id,))
                tmetrics = list(reversed([dict(r) for r in cur.fetchall()]))
                cur.execute("SELECT * FROM lab_tasks WHERE run_id = %s ORDER BY created_tick ASC, task_id ASC", (run_id,))
                ltasks = [dict(r) for r in cur.fetchall()]

        return {
            "checkpoint": cp_dict,
            "world_state": json.loads(cp_dict["world_state_json"]),
            "sim_meta": json.loads(cp_dict["sim_meta_json"]),
            "organisms": orgs,
            "genealogy": gens,
            "social_links": links,
            "messages": msgs,
            "discoveries": discs,
            "generation_stats": gen_stats,
            "tick_metrics": tmetrics,
            "lab_tasks": ltasks,
        }

    def prune_checkpoints(self, keep_latest: int = 20) -> int:
        keep = max(2, int(keep_latest))
        with self._lock:
            with self.conn.cursor() as cur:
                cur.execute("SELECT id, run_id FROM checkpoints ORDER BY id DESC")
                rows = [dict(r) for r in cur.fetchall()]
                if len(rows) <= keep:
                    return 0
                to_delete = rows[keep:]
                kept_runs = {r["run_id"] for r in rows[:keep]}
                cand_runs = {r["run_id"] for r in to_delete} - kept_runs
                for r in to_delete:
                    cur.execute("DELETE FROM checkpoints WHERE id = %s", (r["id"],))
                for rid in cand_runs:
                    for tbl in ("organisms", "genealogy", "social_links", "messages", "generation_stats", "tick_metrics", "lab_tasks"):
                        cur.execute(f"DELETE FROM {tbl} WHERE run_id = %s", (rid,))
            self.conn.commit()
            return len(to_delete)

    def save_dev_build(self, record: Dict[str, Any]) -> None:
        import uuid
        rec_id = str(record.get("id") or f"dev_{uuid.uuid4().hex[:10]}")
        with self._lock:
            with self.conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO dev_history (
                        id, app_name, prompt, origin, generation_mode, timestamp,
                        files_json, test_passed, test_output, test_errors, trace_json
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (id) DO UPDATE SET
                        test_passed = EXCLUDED.test_passed, test_output = EXCLUDED.test_output,
                        test_errors = EXCLUDED.test_errors, trace_json = EXCLUDED.trace_json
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
            with self.conn.cursor() as cur:
                cur.execute("SELECT * FROM dev_history ORDER BY timestamp DESC LIMIT %s", (limit,))
                rows = [dict(r) for r in cur.fetchall()]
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
            with self.conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id, run_id, tick, day, season, weather, seed, alive_count, max_generation, created_at
                    FROM checkpoints ORDER BY id DESC LIMIT %s
                    """,
                    (limit,),
                )
                return [dict(r) for r in cur.fetchall()]

    def database_stats(self) -> Dict[str, Any]:
        tables = (
            "checkpoints", "organisms", "genealogy", "social_links", "messages",
            "discoveries", "generation_stats", "tick_metrics", "lab_tasks", "dev_history",
            "audit_logs", "user_configs",
        )
        counts: Dict[str, int] = {}
        size_kb = 0.0
        with self._lock:
            with self.conn.cursor() as cur:
                for t in tables:
                    cur.execute(f"SELECT COUNT(*) AS cnt FROM {t}")
                    r = cur.fetchone()
                    counts[t] = int(r["cnt"] if isinstance(r, dict) else r[0])
                try:
                    cur.execute("SELECT pg_database_size(current_database()) AS sz")
                    sr = cur.fetchone()
                    sz = sr["sz"] if isinstance(sr, dict) else sr[0]
                    size_kb = round(float(sz) / 1024.0, 2)
                except Exception:
                    size_kb = 0.0
        return {
            "backend": "postgresql",
            "sqlite_path": "postgresql://<configured>",
            "size_kb": size_kb,
            "schema_version": self.schema_version,
            "table_counts": counts,
        }
