"""Tests for individual RL learning, bounded memory, social imitation, and intergenerational transfer."""
from __future__ import annotations

import numpy as np
from backend.engine.learning import LearningModule


def test_rl_q_update_and_bounded_memory():
    lm = LearningModule(memory_capacity=10, discount_factor=0.8)
    for t in range(20):
        lm.update(
            tick=t,
            context="hungry|mid_e|rich|alone|safe",
            action="gather",
            reward=0.4,
            next_context="fed|mid_e|rich|alone|safe",
            learning_rate=0.25,
            x=10.0,
            y=10.0,
            outcome="gathered_biomass",
        )
    assert len(lm.memories) == 10  # strictly bounded by memory_capacity
    assert lm.q_table["hungry|mid_e|rich|alone|safe"]["gather"] > 0.3
    assert lm.total_updates == 20


def test_social_imitation_and_intergenerational_transfer():
    rng = np.random.default_rng(1)
    mentor = LearningModule(memory_capacity=20)
    mentor.update(1, "starving|tired|rich|pair|safe", "gather", 0.9, "fed|mid_e|rich|pair|safe", 0.5, 5.0, 5.0, "ok")
    mentor.record_resource_spot(12.0, 14.0, "biomass", 0.8)

    novice = LearningModule(memory_capacity=20)
    transferred = novice.imitate_from(mentor, blend=0.5)
    assert transferred >= 1
    assert novice.q_table["starving|tired|rich|pair|safe"]["gather"] > 0.0
    assert len(novice.knowledge_base["successful_resource_spots"]) == 1

    offspring = LearningModule(memory_capacity=16)
    offspring.inherit_knowledge_from(mentor, retention=0.4)
    assert offspring.q_table["starving|tired|rich|pair|safe"]["gather"] > 0.0
    # Genetic-free policy choice should lean toward gather
    chosen = offspring.select_action(
        "starving|tired|rich|pair|safe",
        priors={a: 0.0 for a in ("explore", "search", "gather", "rest", "communicate", "cooperate", "experiment", "reproduce")},
        learning_rate=0.2,
        epsilon=0.0,
        rng=rng,
    )
    assert chosen == "gather"
