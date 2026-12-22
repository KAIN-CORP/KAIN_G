"""Storage repository factory selecting SQLite or PostgreSQL."""
from __future__ import annotations

import os
from typing import Optional

from backend.config import AppConfig
from backend.db.base import BaseEvolifeRepository
from backend.db.postgres import PostgresEvolifeRepository
from backend.db.repository import EvolifeRepository


def create_repository(config: AppConfig, postgres_dsn: Optional[str] = None) -> BaseEvolifeRepository:
    backend = os.getenv("EVOLIFE_DB_BACKEND", config.database.backend).strip().lower()
    if backend == "postgresql":
        dsn = postgres_dsn or os.getenv(config.database.postgresql_dsn_env, "").strip()
        if not dsn:
            raise ValueError(
                f"PostgreSQL backend selected, but no DSN found in env var '{config.database.postgresql_dsn_env}'."
            )
        return PostgresEvolifeRepository(dsn=dsn)
    return EvolifeRepository(config.resolved_sqlite_path())
