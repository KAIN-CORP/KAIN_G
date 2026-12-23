"""Configuration management for PROJECT EVOLIFE."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import List
from dotenv import load_dotenv
from pydantic import BaseModel, Field

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")
_RUNTIME_BASE = Path(os.getenv("EVOLIFE_DATA_DIR", "")).resolve() if os.getenv("EVOLIFE_DATA_DIR", "").strip() else ROOT_DIR
CONFIG_PATH = (_RUNTIME_BASE / "config" / "simulation.json") if _RUNTIME_BASE != ROOT_DIR else (ROOT_DIR / "config" / "simulation.json")
DATA_DIR = _RUNTIME_BASE / "data" if _RUNTIME_BASE == ROOT_DIR else _RUNTIME_BASE
LOGS_DIR = _RUNTIME_BASE / "logs"
WORKSPACE_SANDBOX_DIR = DATA_DIR / "lab_workspace"

DATA_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)
WORKSPACE_SANDBOX_DIR.mkdir(parents=True, exist_ok=True)


class SimulationParams(BaseModel):
    seed: int = 42
    initial_population: int = Field(default=1000, ge=10, le=20000)
    max_population: int = Field(default=5000, ge=50, le=50000)
    carrying_capacity: int = Field(default=2200, ge=50, le=50000)
    world_width: float = Field(default=120.0, ge=20.0, le=1000.0)
    world_height: float = Field(default=120.0, ge=20.0, le=1000.0)
    grid_resolution: int = Field(default=48, ge=16, le=256)
    spatial_cell_size: float = Field(default=5.0, ge=1.0, le=50.0)
    ticks_per_day: int = Field(default=120, ge=12, le=2000)
    days_per_season: int = Field(default=20, ge=1, le=365)
    default_tps: float = Field(default=20.0, ge=0.25, le=200.0)
    max_render_fps: float = Field(default=20.0, ge=1.0, le=60.0)
    checkpoint_interval_ticks: int = Field(default=100, ge=10, le=10000)
    max_checkpoints_retained: int = Field(default=20, ge=2, le=500)
    keep_running_on_ui_close: bool = True


class GeneticsParams(BaseModel):
    mutation_rate: float = Field(default=0.14, ge=0.0, le=1.0)
    mutation_sigma: float = Field(default=0.08, ge=0.0, le=0.5)
    strategy_shift_prob: float = Field(default=0.03, ge=0.0, le=0.5)
    recombination_rate: float = Field(default=0.75, ge=0.0, le=1.0)
    reproduction_energy_threshold: float = Field(default=0.62, ge=0.2, le=0.95)
    reproduction_min_age: int = Field(default=35, ge=5, le=500)
    reproduction_cooldown: int = Field(default=45, ge=5, le=500)
    reproduction_energy_cost: float = Field(default=0.28, ge=0.05, le=0.7)
    sexual_reproduction_radius: float = Field(default=6.5, ge=1.0, le=30.0)


class LearningParams(BaseModel):
    discount_factor: float = Field(default=0.85, ge=0.0, le=0.99)
    exploration_epsilon_base: float = Field(default=0.12, ge=0.0, le=1.0)
    social_observation_radius: float = Field(default=7.5, ge=1.0, le=30.0)
    imitation_blend: float = Field(default=0.25, ge=0.0, le=1.0)


class EnvironmentParams(BaseModel):
    resource_regrowth_rate: float = Field(default=0.022, ge=0.0, le=0.5)
    energy_vent_count: int = Field(default=10, ge=0, le=100)
    obstacle_count: int = Field(default=32, ge=0, le=500)
    habitat_count: int = Field(default=8, ge=0, le=100)
    hazard_probability: float = Field(default=0.015, ge=0.0, le=0.5)
    weather_change_probability: float = Field(default=0.025, ge=0.0, le=0.5)


class SecurityParams(BaseModel):
    allow_terminal_execution: bool = False
    allow_outbound_network: bool = False
    network_allowlist: List[str] = Field(
        default_factory=lambda: ["api.github.com", "docs.python.org", "fastapi.tiangolo.com", "react.dev"]
    )
    allow_software_install: bool = False
    allow_external_file_writes: bool = False
    allow_deployments: bool = False
    terminal_timeout_seconds: int = Field(default=5, ge=1, le=30)
    terminal_max_memory_mb: int = Field(default=256, ge=64, le=2048)
    emergency_stop: bool = False


class DatabaseParams(BaseModel):
    backend: str = "sqlite"  # "sqlite" | "postgresql"
    sqlite_path: str = "data/evolife.sqlite"
    postgresql_dsn_env: str = "EVOLIFE_POSTGRES_DSN"


class AppConfig(BaseModel):
    simulation: SimulationParams = Field(default_factory=SimulationParams)
    genetics: GeneticsParams = Field(default_factory=GeneticsParams)
    learning: LearningParams = Field(default_factory=LearningParams)
    environment: EnvironmentParams = Field(default_factory=EnvironmentParams)
    security: SecurityParams = Field(default_factory=SecurityParams)
    database: DatabaseParams = Field(default_factory=DatabaseParams)

    def resolved_sqlite_path(self) -> Path:
        p = Path(self.database.sqlite_path)
        if p.is_absolute():
            return p
        if _RUNTIME_BASE != ROOT_DIR and str(p).replace("\\", "/").startswith("data/"):
            return DATA_DIR / str(p).replace("\\", "/")[5:]
        return ROOT_DIR / p


def load_config(path: Path | None = None) -> AppConfig:
    target = path or CONFIG_PATH
    if target.exists():
        raw = json.loads(target.read_text(encoding="utf-8"))
        return AppConfig.model_validate(raw)
    cfg = AppConfig()
    save_config(cfg, target)
    return cfg


def save_config(cfg: AppConfig, path: Path | None = None) -> None:
    target = path or CONFIG_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(cfg.model_dump_json(indent=2), encoding="utf-8")


def get_llm_credentials() -> dict:
    """Read optional LLM settings solely inside backend; never expose to frontend."""
    return {
        "configured": bool(os.getenv("OPENAI_API_KEY", "").strip()),
        "base_url": os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
        "model": os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
    }
