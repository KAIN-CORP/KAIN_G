"""Evolution engine: natural selection, reproduction, genealogy, trait analysis, generational stats."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple
import numpy as np

from backend.config import GeneticsParams, LearningParams
from backend.engine.cognitive import mutate_weights, recombine_weights
from backend.engine.genetics import Genome, compute_genetic_diversity, recombine_and_mutate
from backend.engine.organism import Organism
from backend.engine.world import World


@dataclass
class GenealogyEvent:
    tick: int
    child_id: str
    parent_ids: List[str]
    generation: int
    lineage_id: str
    mutations: List[Dict[str, Any]]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "tick": self.tick,
            "child_id": self.child_id,
            "parent_ids": self.parent_ids,
            "generation": self.generation,
            "lineage_id": self.lineage_id,
            "mutations": self.mutations,
        }


class EvolutionEngine:
    """Manages reproduction, selection pressures, genealogy, and generational statistics."""

    def __init__(self, genetics_params: GeneticsParams, learning_params: LearningParams):
        self.gparams = genetics_params
        self.lparams = learning_params
        self.genealogy: List[GenealogyEvent] = []
        self.total_births: int = 0
        self.total_deaths: int = 0
        self.max_generation_reached: int = 0
        # generation -> aggregated stats snapshot
        self.generation_history: Dict[int, Dict[str, Any]] = {}

    def can_reproduce(self, org: Organism, current_tick: int, alive_count: int, carrying_capacity: int) -> bool:
        if org.status == "deceased":
            return False
        if org.age < self.gparams.reproduction_min_age:
            return False
        if (current_tick - org.last_reproduction_tick) < self.gparams.reproduction_cooldown:
            return False
        # Logistic carrying-capacity modulation: higher energy needed when near carrying capacity
        crowd_ratio = alive_count / max(1.0, float(carrying_capacity))
        req_energy = self.gparams.reproduction_energy_threshold + max(0.0, (crowd_ratio - 0.7) * 0.35)
        return org.energy >= min(0.95, req_energy) and org.health >= 0.45

    def reproduce(
        self,
        parent_a: Organism,
        parent_b: Optional[Organism],
        world: World,
        rng: np.random.Generator,
    ) -> Organism:
        child_genome, mutations = recombine_and_mutate(
            parent_a.genetics,
            parent_b.genetics if parent_b else None,
            self.gparams,
            rng,
        )

        # Spatial placement near parent_a with obstacle resolution
        angle = float(rng.uniform(0, 2 * np.pi))
        cx, cy, _ = world.resolve_obstacles(
            parent_a.x + float(np.cos(angle) * 1.4),
            parent_a.y + float(np.sin(angle) * 1.4),
        )
        cz = world.elevation_at(cx, cy)

        parent_ids = [parent_a.id] + ([parent_b.id] if parent_b else [])
        gen = max(parent_a.generation, parent_b.generation if parent_b else 0) + 1
        self.max_generation_reached = max(self.max_generation_reached, gen)

        child = Organism(
            genome=child_genome,
            x=cx,
            y=cy,
            z=cz,
            generation=gen,
            parent_ids=parent_ids,
            birth_tick=world.tick,
            lineage_id=parent_a.lineage_id,
            learning_params=self.lparams,
        )
        # Intergenerational cultural learning (separate from genome!)
        child.learning.inherit_knowledge_from(parent_a.learning, retention=0.35)
        # Evolve neural policy weights across generations via recombination + Gaussian mutation
        if parent_b is not None:
            child.cognitive.policy = recombine_weights(parent_a.cognitive.policy, parent_b.cognitive.policy, rng=rng)
        else:
            child.cognitive.policy = parent_a.cognitive.policy.clone()
        mutate_weights(child.cognitive.policy, rng=rng, rate=self.gparams.mutation_rate, scale=self.gparams.mutation_sigma)
        child.cognitive.role = parent_a.cognitive.role
        child.energy = 0.55

        # Parental energy investment
        cost = self.gparams.reproduction_energy_cost
        parent_a.energy = max(0.15, parent_a.energy - cost)
        parent_a.last_reproduction_tick = world.tick
        parent_a.offspring_count += 1
        if parent_b is not None:
            parent_b.energy = max(0.15, parent_b.energy - cost * 0.55)
            parent_b.last_reproduction_tick = world.tick
            parent_b.offspring_count += 1

        self.total_births += 1
        event = GenealogyEvent(
            tick=world.tick,
            child_id=child.id,
            parent_ids=parent_ids,
            generation=gen,
            lineage_id=child.lineage_id,
            mutations=mutations,
        )
        self.genealogy.append(event)
        if len(self.genealogy) > 2000:
            self.genealogy = self.genealogy[-2000:]

        return child

    def update_generational_stats(self, alive_organisms: List[Organism], current_tick: int) -> None:
        by_gen: Dict[int, List[Organism]] = defaultdict(list)
        for o in alive_organisms:
            by_gen[o.generation].append(o)

        for gen, group in by_gen.items():
            div = compute_genetic_diversity([o.genetics for o in group])
            self.generation_history[gen] = {
                "generation": gen,
                "alive_count": len(group),
                "avg_energy": round(sum(o.energy for o in group) / len(group), 4),
                "avg_health": round(sum(o.health for o in group) / len(group), 4),
                "avg_knowledge": round(sum(o.knowledge_score for o in group) / len(group), 4),
                "avg_fitness": round(sum(o.fitness_estimate() for o in group) / len(group), 4),
                "diversity_index": div["diversity_index"],
                "trait_means": div["trait_means"],
                "last_seen_tick": current_tick,
            }

    def generation_distribution(self, alive_organisms: List[Organism]) -> Dict[int, int]:
        dist: Dict[int, int] = defaultdict(int)
        for o in alive_organisms:
            dist[o.generation] += 1
        return dict(sorted(dist.items()))

    def compare_generations(self, gen_a: int, gen_b: int) -> Dict[str, Any]:
        stats_a = self.generation_history.get(gen_a)
        stats_b = self.generation_history.get(gen_b)
        if not stats_a or not stats_b:
            return {
                "available": False,
                "gen_a": gen_a,
                "gen_b": gen_b,
                "known_generations": sorted(self.generation_history.keys()),
            }
        deltas = {}
        for k, va in stats_a["trait_means"].items():
            vb = stats_b["trait_means"].get(k, va)
            deltas[k] = round(vb - va, 4)
        return {
            "available": True,
            "gen_a": stats_a,
            "gen_b": stats_b,
            "trait_deltas": deltas,
        }
