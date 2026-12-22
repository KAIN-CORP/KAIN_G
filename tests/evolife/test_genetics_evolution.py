"""Tests for genetics, recombination, mutation, trade-offs, and evolution."""
from __future__ import annotations

import numpy as np
from backend.config import GeneticsParams, LearningParams
from backend.engine.evolution import EvolutionEngine
from backend.engine.genetics import Genome, compute_genetic_diversity, recombine_and_mutate
from backend.engine.organism import Organism
from backend.engine.world import World


def test_genetic_recombination_and_inheritance():
    rng = np.random.default_rng(7)
    pa = Genome(exploration_tendency=0.8, movement_speed=0.7, energy_efficiency=0.6, memory_capacity=40)
    pb = Genome(exploration_tendency=0.2, movement_speed=0.3, energy_efficiency=0.4, memory_capacity=20)
    params = GeneticsParams(mutation_rate=0.0, strategy_shift_prob=0.0, recombination_rate=1.0)
    child, muts = recombine_and_mutate(pa, pb, params, rng)
    assert muts == []
    assert child.exploration_tendency in (0.8, 0.2)
    assert child.movement_speed in (0.7, 0.3)
    assert child.memory_capacity in (40, 20)


def test_random_mutation_produces_bidirectional_variation():
    rng = np.random.default_rng(123)
    parent = Genome()
    params = GeneticsParams(mutation_rate=1.0, mutation_sigma=0.12, strategy_shift_prob=0.5)
    deltas = []
    for _ in range(40):
        _, muts = recombine_and_mutate(parent, None, params, rng)
        for m in muts:
            if m["trait"] == "movement_speed":
                deltas.append(m["delta"])
    assert any(d > 0 for d in deltas)
    assert any(d < 0 for d in deltas)


def test_context_dependent_metabolic_tradeoff():
    low_cost = Genome(movement_speed=0.2, vision_range=0.2, memory_capacity=12, learning_rate=0.05, energy_efficiency=0.9)
    high_cost = Genome(movement_speed=0.9, vision_range=0.9, memory_capacity=64, learning_rate=0.45, energy_efficiency=0.2)
    assert high_cost.basal_metabolic_cost() > low_cost.basal_metabolic_cost()


def test_reproduction_creates_genealogy_and_increments_generation():
    rng = np.random.default_rng(42)
    world = World(seed=42)
    gp = GeneticsParams(reproduction_min_age=5, reproduction_energy_threshold=0.5)
    evo = EvolutionEngine(gp, LearningParams())
    pa = Organism(Genome.random(rng), x=30.0, y=30.0, generation=0, learning_params=LearningParams())
    pb = Organism(Genome.random(rng), x=31.0, y=30.5, generation=0, learning_params=LearningParams())
    pa.age = 50
    pb.age = 50
    pa.energy = 0.85
    pb.energy = 0.85

    assert evo.can_reproduce(pa, current_tick=50, alive_count=10, carrying_capacity=100)
    child = evo.reproduce(pa, pb, world, rng)
    assert child.generation == 1
    assert set(child.parent_ids) == {pa.id, pb.id}
    assert len(evo.genealogy) == 1
    assert evo.total_births == 1


def test_genetic_diversity_metric():
    rng = np.random.default_rng(9)
    diverse = [Genome.random(rng) for _ in range(30)]
    identical = [Genome() for _ in range(30)]
    d_div = compute_genetic_diversity(diverse)["diversity_index"]
    d_id = compute_genetic_diversity(identical)["diversity_index"]
    assert d_div > 0.25
    assert d_id == 0.0
