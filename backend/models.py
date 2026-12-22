"""Structured Pydantic schemas for PROJECT EVOLIFE."""
from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class GeneticsSchema(BaseModel):
    exploration_tendency: float
    resource_preference: Dict[str, float]
    movement_speed: float
    turn_rate: float
    vision_range: float
    memory_capacity: int
    learning_rate: float
    communication_tendency: float
    cooperation_tendency: float
    risk_preference: float
    energy_efficiency: float
    problem_solving_strategy: Dict[str, float]


class OrganismSummary(BaseModel):
    id: str
    generation: int
    parent_ids: List[str]
    birth_timestamp: str
    birth_tick: int
    age: int
    status: str
    lineage_id: str
    x: float
    y: float
    z: float
    heading: float
    energy: float
    health: float
    hunger: float
    knowledge_score: float
    memory_count: int
    current_objective: str
    dominant_trait: str
    fitness_estimate: float


class OrganismDetail(OrganismSummary):
    genetics: GeneticsSchema
    observations: Dict[str, Any]
    recent_memories: List[Dict[str, Any]]
    learned_q_summary: Dict[str, Dict[str, float]]
    social_connections: List[Dict[str, Any]]
    offspring_count: int
    tasks_solved: int


class DiscoveryRecord(BaseModel):
    discovery_id: str
    discoverer_id: str
    discoverer_group: List[str] = Field(default_factory=list)
    timestamp: str
    tick: int
    experimental_conditions: Dict[str, Any]
    proposed_solution: Any
    verification_result: bool
    verification_details: str
    reproducibility_score: float
    sharing_history: List[Dict[str, Any]] = Field(default_factory=list)
    origin: str = "evolutionary"  # "evolutionary" | "external_ai" | "user_guided"


class ConsoleQueryRequest(BaseModel):
    query: str


class ConsoleTraceStep(BaseModel):
    agent: str
    tool: str
    summary: str


class ConsoleQueryResponse(BaseModel):
    query: str
    answer: str
    data: Optional[Dict[str, Any]] = None
    trace: List[ConsoleTraceStep]


class TerminalExecRequest(BaseModel):
    code: str
    filename: str = "experiment.py"
    task_id: Optional[str] = None


class SpeedRequest(BaseModel):
    tps: float = Field(ge=0.25, le=200.0)


class EnvironmentPerturbRequest(BaseModel):
    weather: Optional[str] = None
    hazard_kind: Optional[str] = None
    resource_boost: Optional[float] = None
    selection_pressure: Optional[str] = None


class ResetRequest(BaseModel):
    seed: Optional[int] = None
    initial_population: Optional[int] = None


class ChallengeSubmitRequest(BaseModel):
    task_type: str
    organism_id: Optional[str] = None
    custom_prompt: Optional[str] = None


class DevAppRequest(BaseModel):
    prompt: str
    app_name: str = "evolife_generated_app"


class CreateChallengeRequest(BaseModel):
    task_type: str = "math_logic"
    title: str
    description: str
    conditions: Dict[str, Any] = Field(default_factory=dict)
    difficulty: int = Field(default=2, ge=1, le=5)


class SimulationTuneRequest(BaseModel):
    carrying_capacity: Optional[int] = Field(default=None, ge=50, le=50000)
    mutation_rate: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    exploration_epsilon_base: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    resource_regrowth_rate: Optional[float] = Field(default=None, ge=0.0, le=0.5)
    checkpoint_interval_ticks: Optional[int] = Field(default=None, ge=10, le=10000)
    max_checkpoints_retained: Optional[int] = Field(default=None, ge=2, le=500)


class TerminalRenameRequest(BaseModel):
    old_name: str
    new_name: str


class SoftwareInstallRequest(BaseModel):
    package_name: str
    user_approved: bool = False
    dry_run: bool = True


class DeployRequest(BaseModel):
    app_name: str
    target: str = "local_staging"
    user_approved: bool = False


class PlayerMoveRequest(BaseModel):
    dx: float = Field(ge=-5.0, le=5.0)
    dy: float = Field(ge=-5.0, le=5.0)
    mode: Optional[str] = None


class PlayerInteractRequest(BaseModel):
    action: str = "talk"
    message: Optional[str] = None


class OrganismTalkRequest(BaseModel):
    message: str
