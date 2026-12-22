"""Genetic profiles, recombination, context-dependent trade-offs, and diversity metrics."""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Tuple
import numpy as np

from backend.config import GeneticsParams
from backend.engine.world import RESOURCE_TYPES

STRATEGY_PARAMS = ("trial_persistence", "imitation_weight", "innovation_rate", "analytical_bias")


def _clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, float(v)))


@dataclass
class Genome:
    exploration_tendency: float = 0.5
    resource_preference: Dict[str, float] = field(
        default_factory=lambda: {"biomass": 0.4, "mineral": 0.2, "energy_crystal": 0.2, "water": 0.2}
    )
    movement_speed: float = 0.55        # normalized [0.15, 1.0] -> maps to world units/tick
    turn_rate: float = 0.5              # normalized [0.1, 1.0]
    vision_range: float = 0.45          # normalized [0.15, 1.0] -> maps to 4..18 units
    memory_capacity: int = 24           # discrete [8, 96]
    learning_rate: float = 0.18         # [0.02, 0.6]
    communication_tendency: float = 0.45
    cooperation_tendency: float = 0.45
    risk_preference: float = 0.35
    energy_efficiency: float = 0.55
    problem_solving_strategy: Dict[str, float] = field(
        default_factory=lambda: {
            "trial_persistence": 0.5,
            "imitation_weight": 0.4,
            "innovation_rate": 0.3,
            "analytical_bias": 0.5,
        }
    )

    @classmethod
    def random(cls, rng: np.random.Generator) -> "Genome":
        raw_pref = rng.dirichlet([1.6, 1.0, 1.0, 1.2])
        res_pref = {r: round(float(raw_pref[i]), 4) for i, r in enumerate(RESOURCE_TYPES)}
        strat = {k: round(float(rng.uniform(0.15, 0.85)), 4) for k in STRATEGY_PARAMS}
        return cls(
            exploration_tendency=round(float(rng.uniform(0.15, 0.88)), 4),
            resource_preference=res_pref,
            movement_speed=round(float(rng.uniform(0.22, 0.88)), 4),
            turn_rate=round(float(rng.uniform(0.20, 0.90)), 4),
            vision_range=round(float(rng.uniform(0.20, 0.85)), 4),
            memory_capacity=int(rng.integers(12, 64)),
            learning_rate=round(float(rng.uniform(0.05, 0.45)), 4),
            communication_tendency=round(float(rng.uniform(0.10, 0.85)), 4),
            cooperation_tendency=round(float(rng.uniform(0.10, 0.85)), 4),
            risk_preference=round(float(rng.uniform(0.10, 0.85)), 4),
            energy_efficiency=round(float(rng.uniform(0.25, 0.85)), 4),
            problem_solving_strategy=strat,
        )

    def basal_metabolic_cost(self) -> float:
        """
        Context-dependent biological trade-off:
        Higher speed, wider vision, larger memory, and faster learning cost more energy.
        Higher energy_efficiency reduces maintenance cost, but trades off slightly against raw burst speed.
        """
        speed_cost = 0.0028 * (self.movement_speed ** 1.4)
        brain_cost = 0.0014 * (self.memory_capacity / 64.0) + 0.0008 * self.learning_rate
        sensor_cost = 0.0012 * self.vision_range
        efficiency_discount = 1.0 - 0.35 * self.energy_efficiency
        return (0.0025 + speed_cost + brain_cost + sensor_cost) * efficiency_discount

    def effective_speed(self) -> float:
        """High energy_efficiency slightly dampens peak sprinting velocity."""
        return (0.45 + 1.45 * self.movement_speed) * (1.0 - 0.12 * max(0.0, self.energy_efficiency - 0.5))

    def effective_vision(self) -> float:
        return 4.0 + 14.0 * self.vision_range

    def dominant_trait(self) -> str:
        traits = {
            "explorer": self.exploration_tendency,
            "sprinter": self.movement_speed,
            "learner": min(1.0, self.learning_rate * 1.8),
            "cooperator": self.cooperation_tendency,
            "communicator": self.communication_tendency,
            "risk_taker": self.risk_preference,
            "efficient": self.energy_efficiency,
        }
        return max(traits.items(), key=lambda kv: kv[1])[0]

    def to_vector(self) -> np.ndarray:
        vec = [
            self.exploration_tendency,
            self.movement_speed,
            self.turn_rate,
            self.vision_range,
            self.memory_capacity / 96.0,
            self.learning_rate / 0.6,
            self.communication_tendency,
            self.cooperation_tendency,
            self.risk_preference,
            self.energy_efficiency,
        ]
        vec.extend(self.resource_preference.get(r, 0.25) for r in RESOURCE_TYPES)
        vec.extend(self.problem_solving_strategy.get(k, 0.5) for k in STRATEGY_PARAMS)
        return np.array(vec, dtype=np.float32)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "exploration_tendency": self.exploration_tendency,
            "resource_preference": dict(self.resource_preference),
            "movement_speed": self.movement_speed,
            "turn_rate": self.turn_rate,
            "vision_range": self.vision_range,
            "memory_capacity": self.memory_capacity,
            "learning_rate": self.learning_rate,
            "communication_tendency": self.communication_tendency,
            "cooperation_tendency": self.cooperation_tendency,
            "risk_preference": self.risk_preference,
            "energy_efficiency": self.energy_efficiency,
            "problem_solving_strategy": dict(self.problem_solving_strategy),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Genome":
        return cls(
            exploration_tendency=float(data["exploration_tendency"]),
            resource_preference=dict(data["resource_preference"]),
            movement_speed=float(data["movement_speed"]),
            turn_rate=float(data["turn_rate"]),
            vision_range=float(data["vision_range"]),
            memory_capacity=int(data["memory_capacity"]),
            learning_rate=float(data["learning_rate"]),
            communication_tendency=float(data["communication_tendency"]),
            cooperation_tendency=float(data["cooperation_tendency"]),
            risk_preference=float(data["risk_preference"]),
            energy_efficiency=float(data["energy_efficiency"]),
            problem_solving_strategy=dict(data["problem_solving_strategy"]),
        )


def recombine_and_mutate(
    parent_a: Genome,
    parent_b: Genome | None,
    params: GeneticsParams,
    rng: np.random.Generator,
) -> Tuple[Genome, List[Dict[str, Any]]]:
    """
    Recombine two parental genomes (or clone one if asexual fallback) and apply unbiased random mutations.
    Returns (child_genome, mutation_log). Mutations are strictly random perturbations — never guaranteed beneficial.
    """
    mutation_log: List[Dict[str, Any]] = []

    def pick(val_a: float, val_b: float | None) -> float:
        if val_b is None:
            return val_a
        if float(rng.random()) < params.recombination_rate:
            return val_a if float(rng.random()) < 0.5 else val_b
        return 0.5 * (val_a + val_b)

    def mut_float(name: str, val: float, lo: float, hi: float, sigma_scale: float = 1.0) -> float:
        if float(rng.random()) < params.mutation_rate:
            delta = float(rng.normal(0.0, params.mutation_sigma * sigma_scale))
            new_val = round(_clamp(val + delta, lo, hi), 4)
            if abs(new_val - val) > 1e-5:
                mutation_log.append({"trait": name, "from": round(val, 4), "to": new_val, "delta": round(new_val - val, 4)})
            return new_val
        return round(_clamp(val, lo, hi), 4)

    pb = parent_b
    child_res = {}
    for r in RESOURCE_TYPES:
        base_v = pick(parent_a.resource_preference[r], pb.resource_preference[r] if pb else None)
        child_res[r] = mut_float(f"resource_preference.{r}", base_v, 0.05, 0.90)
    total_pref = sum(child_res.values()) or 1.0
    child_res = {r: round(v / total_pref, 4) for r, v in child_res.items()}

    child_strat = {}
    for k in STRATEGY_PARAMS:
        base_s = pick(parent_a.problem_solving_strategy[k], pb.problem_solving_strategy[k] if pb else None)
        if float(rng.random()) < params.strategy_shift_prob:
            delta = float(rng.normal(0.0, params.mutation_sigma * 1.6))
            new_s = round(_clamp(base_s + delta, 0.05, 0.98), 4)
            mutation_log.append({"trait": f"strategy.{k}", "from": round(base_s, 4), "to": new_s, "delta": round(new_s - base_s, 4)})
            child_strat[k] = new_s
        else:
            child_strat[k] = mut_float(f"strategy.{k}", base_s, 0.05, 0.98)

    mem_base = int(round(pick(float(parent_a.memory_capacity), float(pb.memory_capacity) if pb else None)))
    if float(rng.random()) < params.mutation_rate:
        mem_delta = int(round(float(rng.normal(0.0, 6.0))))
        mem_new = max(8, min(96, mem_base + mem_delta))
        if mem_new != mem_base:
            mutation_log.append({"trait": "memory_capacity", "from": mem_base, "to": mem_new, "delta": mem_new - mem_base})
        mem_cap = mem_new
    else:
        mem_cap = max(8, min(96, mem_base))

    child = Genome(
        exploration_tendency=mut_float("exploration_tendency", pick(parent_a.exploration_tendency, pb.exploration_tendency if pb else None), 0.05, 0.98),
        resource_preference=child_res,
        movement_speed=mut_float("movement_speed", pick(parent_a.movement_speed, pb.movement_speed if pb else None), 0.12, 0.98),
        turn_rate=mut_float("turn_rate", pick(parent_a.turn_rate, pb.turn_rate if pb else None), 0.10, 0.98),
        vision_range=mut_float("vision_range", pick(parent_a.vision_range, pb.vision_range if pb else None), 0.12, 0.98),
        memory_capacity=mem_cap,
        learning_rate=mut_float("learning_rate", pick(parent_a.learning_rate, pb.learning_rate if pb else None), 0.02, 0.60, sigma_scale=0.6),
        communication_tendency=mut_float("communication_tendency", pick(parent_a.communication_tendency, pb.communication_tendency if pb else None), 0.05, 0.98),
        cooperation_tendency=mut_float("cooperation_tendency", pick(parent_a.cooperation_tendency, pb.cooperation_tendency if pb else None), 0.05, 0.98),
        risk_preference=mut_float("risk_preference", pick(parent_a.risk_preference, pb.risk_preference if pb else None), 0.05, 0.98),
        energy_efficiency=mut_float("energy_efficiency", pick(parent_a.energy_efficiency, pb.energy_efficiency if pb else None), 0.10, 0.95),
        problem_solving_strategy=child_strat,
    )
    return child, mutation_log


def compute_genetic_diversity(genomes: List[Genome]) -> Dict[str, Any]:
    """Compute trait means, standard deviations, and normalized genetic diversity index."""
    if not genomes:
        return {"diversity_index": 0.0, "trait_means": {}, "trait_stds": {}}
    mat = np.stack([g.to_vector() for g in genomes], axis=0)
    stds = np.std(mat, axis=0)
    means = np.mean(mat, axis=0)
    # Diversity index: mean normalized std across all loci scaled to [0, 1]
    diversity_index = round(float(np.clip(np.mean(stds) * 3.2, 0.0, 1.0)), 4)

    names = [
        "exploration_tendency",
        "movement_speed",
        "turn_rate",
        "vision_range",
        "memory_capacity_norm",
        "learning_rate_norm",
        "communication_tendency",
        "cooperation_tendency",
        "risk_preference",
        "energy_efficiency",
        *[f"pref_{r}" for r in RESOURCE_TYPES],
        *[f"strat_{k}" for k in STRATEGY_PARAMS],
    ]
    return {
        "diversity_index": diversity_index,
        "trait_means": {n: round(float(means[i]), 4) for i, n in enumerate(names)},
        "trait_stds": {n: round(float(stds[i]), 4) for i, n in enumerate(names)},
    }
