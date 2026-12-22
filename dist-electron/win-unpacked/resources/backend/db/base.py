"""Abstract repository contract implemented by SQLite and PostgreSQL backends."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional


class BaseEvolifeRepository(ABC):
    """Unified persistence contract for PROJECT EVOLIFE."""

    schema_version: int
    backend_name: str

    @abstractmethod
    def close(self) -> None:
        ...

    @abstractmethod
    def log_audit(self, actor: str, action: str, allowed: bool, details: Dict[str, Any]) -> None:
        ...

    @abstractmethod
    def get_audit_logs(self, limit: int = 50) -> List[Dict[str, Any]]:
        ...

    @abstractmethod
    def save_user_config(self, key: str, value: Any) -> None:
        ...

    @abstractmethod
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
        ...

    @abstractmethod
    def prune_checkpoints(self, keep_latest: int = 20) -> int:
        ...

    @abstractmethod
    def save_dev_build(self, record: Dict[str, Any]) -> None:
        ...

    @abstractmethod
    def list_dev_builds(self, limit: int = 25) -> List[Dict[str, Any]]:
        ...

    @abstractmethod
    def load_latest_checkpoint(self, checkpoint_id: Optional[int] = None) -> Optional[Dict[str, Any]]:
        ...

    @abstractmethod
    def list_checkpoints(self, limit: int = 20) -> List[Dict[str, Any]]:
        ...

    @abstractmethod
    def database_stats(self) -> Dict[str, Any]:
        ...
