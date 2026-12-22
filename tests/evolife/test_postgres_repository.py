"""Tests for PostgreSQL repository contract, migrations, upserts, and factory."""
from __future__ import annotations

import re
import sqlite3
import pytest

from backend.config import load_config
from backend.db.base import BaseEvolifeRepository
from backend.db.factory import create_repository
from backend.db.postgres import PostgresEvolifeRepository
from backend.db.repository import EvolifeRepository


class _PgToSqliteCursor:
    """Translates psycopg %s placeholders and PG DDL/RETURNING into SQLite for real SQL execution testing."""

    def __init__(self, conn: sqlite3.Connection):
        self._conn = conn
        self._cur = conn.cursor()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    @staticmethod
    def _translate(sql: str) -> str:
        s = sql.replace("%s", "?")
        s = re.sub(r"\bSERIAL PRIMARY KEY\b", "INTEGER PRIMARY KEY AUTOINCREMENT", s, flags=re.IGNORECASE)
        s = re.sub(r"\bDOUBLE PRECISION\b", "REAL", s, flags=re.IGNORECASE)
        s = re.sub(r"\bBIGINT\b", "INTEGER", s, flags=re.IGNORECASE)
        s = re.sub(r"\bON CONFLICT\s*\([^)]+\)\s*DO NOTHING", "", s, flags=re.IGNORECASE)
        s = re.sub(
            r"INSERT INTO\s+(\w+)\s*\(([^)]+)\)\s*VALUES\s*\(([^)]+)\)\s*ON CONFLICT\s*\([^)]+\)\s*DO UPDATE SET[\s\S]*",
            r"INSERT OR REPLACE INTO \1 (\2) VALUES (\3)",
            s,
            flags=re.IGNORECASE,
        )
        return s

    def execute(self, sql: str, params=None):
        s = self._translate(sql)
        if "pg_database_size" in s:
            self._cur.execute("SELECT 4096 AS sz")
            return
        if params is not None:
            self._cur.execute(s, params)
        else:
            self._cur.execute(s)

    def executemany(self, sql: str, seq_of_params):
        s = self._translate(sql)
        if "INSERT INTO messages" in s:
            s = s.replace("INSERT INTO messages", "INSERT OR IGNORE INTO messages")
        self._cur.executemany(s, seq_of_params)

    def fetchone(self):
        return self._cur.fetchone()

    def fetchall(self):
        return self._cur.fetchall()


class _FakePgConnection:
    def __init__(self):
        self._sqlite = sqlite3.connect(":memory:")
        self._sqlite.row_factory = sqlite3.Row

    def cursor(self):
        return _PgToSqliteCursor(self._sqlite)

    def commit(self):
        self._sqlite.commit()

    def close(self):
        self._sqlite.close()


def test_sqlite_and_postgres_implement_unified_contract(tmp_path):
    sqlite_repo = EvolifeRepository(tmp_path / "c.sqlite")
    pg_repo = PostgresEvolifeRepository("postgresql://user:pass@localhost/evolife", connection_factory=lambda _dsn: _FakePgConnection())

    assert isinstance(sqlite_repo, BaseEvolifeRepository)
    assert isinstance(pg_repo, BaseEvolifeRepository)
    assert sqlite_repo.backend_name == "sqlite"
    assert pg_repo.backend_name == "postgresql"
    assert sqlite_repo.schema_version == 4
    assert pg_repo.schema_version == 4

    sqlite_repo.close()
    pg_repo.close()


def test_postgres_checkpoint_roundtrip_and_audit():
    pg_repo = PostgresEvolifeRepository("postgresql://user:pass@localhost/evolife", connection_factory=lambda _dsn: _FakePgConnection())
    pg_repo.log_audit("TestActor", "pg_write", True, {"ok": True})
    pg_repo.save_user_config("theme", {"mode": "dark"})

    cp_id = pg_repo.save_checkpoint(
        run_id="run_pg_01",
        world_state={"tick": 15, "day": 0, "season": "spring", "weather": "clear", "seed": 42},
        sim_meta={"alive_count": 1, "max_generation": 2, "total_births": 1, "total_deaths": 0},
        organisms_rows=[
            {
                "id": "org_pg_1",
                "generation": 2,
                "parent_ids": ["org_pg_0"],
                "birth_timestamp": "2026-12-07T00:00:00Z",
                "birth_tick": 3,
                "age": 12,
                "status": "active",
                "lineage_id": "lin_01",
                "x": 10.5,
                "y": 20.5,
                "z": 4.0,
                "heading": 1.2,
                "energy": 0.8,
                "health": 0.95,
                "hunger": 0.2,
                "genetics": {"movement_speed": 0.5},
                "learning": {"memory_capacity": 24, "q_table": {}, "memories": []},
                "metrics": {"offspring_count": 0},
            }
        ],
        genealogy_events=[
            {"tick": 3, "child_id": "org_pg_1", "parent_ids": ["org_pg_0"], "generation": 2, "lineage_id": "lin_01", "mutations": []}
        ],
        social_edges=[{"source": "org_pg_1", "target": "org_pg_0", "weight": 0.6}],
        messages=[{"id": "m1", "tick": 10, "sender_id": "org_pg_1", "receiver_ids": ["org_pg_0"], "topic": "knowledge_share", "payload": {}, "convention_token": "sig_k"}],
        discoveries=[],
        generation_stats={2: {"alive_count": 1, "avg_energy": 0.8, "avg_health": 0.95, "avg_knowledge": 0.1, "avg_fitness": 0.5, "diversity_index": 0.2, "trait_means": {"movement_speed": 0.5}, "last_seen_tick": 15}},
        tick_metrics=[{"tick": 15, "population": 1, "births": 1, "deaths": 0, "diversity_index": 0.2, "avg_knowledge": 0.1, "avg_reward": 0.05, "total_biomass": 1200.0}],
    )
    assert cp_id == 1

    loaded = pg_repo.load_latest_checkpoint()
    assert loaded is not None
    assert loaded["world_state"]["tick"] == 15
    assert loaded["organisms"][0]["id"] == "org_pg_1"
    assert len(pg_repo.list_checkpoints()) == 1
    assert len(pg_repo.get_audit_logs()) == 1
    stats = pg_repo.database_stats()
    assert stats["backend"] == "postgresql"
    assert stats["table_counts"]["organisms"] == 1
    pg_repo.close()


def test_repository_factory_selection(tmp_path, monkeypatch):
    cfg = load_config()
    cfg.database.backend = "sqlite"
    cfg.database.sqlite_path = str(tmp_path / "fac.sqlite")
    repo = create_repository(cfg)
    assert isinstance(repo, EvolifeRepository)
    repo.close()

    monkeypatch.setenv("EVOLIFE_DB_BACKEND", "postgresql")
    monkeypatch.delenv("EVOLIFE_POSTGRES_DSN", raising=False)
    with pytest.raises(ValueError, match="EVOLIFE_POSTGRES_DSN"):
        create_repository(cfg)
