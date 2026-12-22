"""Versioned SQLite database migrations (structured for clean PostgreSQL portability)."""
from __future__ import annotations

import sqlite3
from typing import Callable, List, Tuple

MigrationFn = Callable[[sqlite3.Connection], None]


def _migrate_v1(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS checkpoints (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id TEXT NOT NULL,
            tick INTEGER NOT NULL,
            day INTEGER NOT NULL,
            season TEXT NOT NULL,
            weather TEXT NOT NULL,
            seed INTEGER NOT NULL,
            alive_count INTEGER NOT NULL,
            max_generation INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            world_state_json TEXT NOT NULL,
            sim_meta_json TEXT NOT NULL
        );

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
            x REAL NOT NULL,
            y REAL NOT NULL,
            z REAL NOT NULL,
            heading REAL NOT NULL,
            energy REAL NOT NULL,
            health REAL NOT NULL,
            hunger REAL NOT NULL,
            genetics_json TEXT NOT NULL,
            learning_json TEXT NOT NULL,
            metrics_json TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_organisms_status ON organisms(status);
        CREATE INDEX IF NOT EXISTS idx_organisms_gen ON organisms(generation);

        CREATE TABLE IF NOT EXISTS genealogy (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id TEXT NOT NULL,
            tick INTEGER NOT NULL,
            child_id TEXT NOT NULL,
            parent_ids_json TEXT NOT NULL,
            generation INTEGER NOT NULL,
            lineage_id TEXT NOT NULL,
            mutations_json TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS social_links (
            edge_key TEXT PRIMARY KEY,
            run_id TEXT NOT NULL,
            source_id TEXT NOT NULL,
            target_id TEXT NOT NULL,
            weight REAL NOT NULL,
            updated_tick INTEGER NOT NULL
        );

        CREATE TABLE IF NOT EXISTS messages (
            id TEXT PRIMARY KEY,
            run_id TEXT NOT NULL,
            tick INTEGER NOT NULL,
            sender_id TEXT NOT NULL,
            receiver_ids_json TEXT NOT NULL,
            topic TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            convention_token TEXT NOT NULL
        );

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
            reproducibility_score REAL NOT NULL,
            sharing_history_json TEXT NOT NULL,
            origin TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS generation_stats (
            generation INTEGER PRIMARY KEY,
            run_id TEXT NOT NULL,
            alive_count INTEGER NOT NULL,
            avg_energy REAL NOT NULL,
            avg_health REAL NOT NULL,
            avg_knowledge REAL NOT NULL,
            avg_fitness REAL NOT NULL,
            diversity_index REAL NOT NULL,
            trait_means_json TEXT NOT NULL,
            last_seen_tick INTEGER NOT NULL
        );

        CREATE TABLE IF NOT EXISTS audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            actor TEXT NOT NULL,
            action TEXT NOT NULL,
            allowed INTEGER NOT NULL,
            details_json TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS user_configs (
            key TEXT PRIMARY KEY,
            value_json TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        """
    )


def _migrate_v2(conn: sqlite3.Connection) -> None:
    """Add tick_metrics time-series table for scientific observability."""
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS tick_metrics (
            tick INTEGER PRIMARY KEY,
            run_id TEXT NOT NULL,
            population INTEGER NOT NULL,
            births INTEGER NOT NULL,
            deaths INTEGER NOT NULL,
            diversity_index REAL NOT NULL,
            avg_knowledge REAL NOT NULL,
            avg_reward REAL NOT NULL,
            total_biomass REAL NOT NULL
        );
        """
    )


def _migrate_v3(conn: sqlite3.Connection) -> None:
    """Scope organisms, generation_stats, and tick_metrics by run_id to isolate multi-run checkpoints."""
    conn.executescript(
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
            x REAL NOT NULL,
            y REAL NOT NULL,
            z REAL NOT NULL,
            heading REAL NOT NULL,
            energy REAL NOT NULL,
            health REAL NOT NULL,
            hunger REAL NOT NULL,
            genetics_json TEXT NOT NULL,
            learning_json TEXT NOT NULL,
            metrics_json TEXT NOT NULL,
            PRIMARY KEY (run_id, id)
        );
        INSERT OR IGNORE INTO organisms_v3
            SELECT id, run_id, generation, parent_ids_json, birth_timestamp, birth_tick,
                   age, status, lineage_id, x, y, z, heading, energy, health, hunger,
                   genetics_json, learning_json, metrics_json
            FROM organisms;
        DROP TABLE organisms;
        ALTER TABLE organisms_v3 RENAME TO organisms;
        CREATE INDEX IF NOT EXISTS idx_organisms_status ON organisms(status);
        CREATE INDEX IF NOT EXISTS idx_organisms_gen ON organisms(generation);

        CREATE TABLE IF NOT EXISTS generation_stats_v3 (
            generation INTEGER NOT NULL,
            run_id TEXT NOT NULL,
            alive_count INTEGER NOT NULL,
            avg_energy REAL NOT NULL,
            avg_health REAL NOT NULL,
            avg_knowledge REAL NOT NULL,
            avg_fitness REAL NOT NULL,
            diversity_index REAL NOT NULL,
            trait_means_json TEXT NOT NULL,
            last_seen_tick INTEGER NOT NULL,
            PRIMARY KEY (run_id, generation)
        );
        INSERT OR IGNORE INTO generation_stats_v3
            SELECT generation, run_id, alive_count, avg_energy, avg_health,
                   avg_knowledge, avg_fitness, diversity_index, trait_means_json, last_seen_tick
            FROM generation_stats;
        DROP TABLE generation_stats;
        ALTER TABLE generation_stats_v3 RENAME TO generation_stats;

        CREATE TABLE IF NOT EXISTS tick_metrics_v3 (
            tick INTEGER NOT NULL,
            run_id TEXT NOT NULL,
            population INTEGER NOT NULL,
            births INTEGER NOT NULL,
            deaths INTEGER NOT NULL,
            diversity_index REAL NOT NULL,
            avg_knowledge REAL NOT NULL,
            avg_reward REAL NOT NULL,
            total_biomass REAL NOT NULL,
            PRIMARY KEY (run_id, tick)
        );
        INSERT OR IGNORE INTO tick_metrics_v3
            SELECT tick, run_id, population, births, deaths, diversity_index,
                   avg_knowledge, avg_reward, total_biomass
            FROM tick_metrics;
        DROP TABLE tick_metrics;
        ALTER TABLE tick_metrics_v3 RENAME TO tick_metrics;
        """
    )


def _migrate_v4(conn: sqlite3.Connection) -> None:
    """Persist custom Virtual Lab challenges and Dev-Agent build history."""
    conn.executescript(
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
        );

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
        );
        """
    )


MIGRATIONS: List[Tuple[int, str, MigrationFn]] = [
    (1, "initial_evolife_schema", _migrate_v1),
    (2, "add_tick_metrics_timeseries", _migrate_v2),
    (3, "scope_tables_by_run_id", _migrate_v3),
    (4, "add_lab_tasks_and_dev_history", _migrate_v4),
]


def apply_migrations(conn: sqlite3.Connection) -> int:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            applied_at TEXT NOT NULL DEFAULT (datetime('now'))
        )
        """
    )
    applied = {row[0] for row in conn.execute("SELECT version FROM schema_migrations").fetchall()}
    current_version = max(applied) if applied else 0

    for version, name, fn in MIGRATIONS:
        if version not in applied:
            fn(conn)
            conn.execute(
                "INSERT INTO schema_migrations (version, name) VALUES (?, ?)",
                (version, name),
            )
            current_version = version
    conn.commit()
    return current_version
