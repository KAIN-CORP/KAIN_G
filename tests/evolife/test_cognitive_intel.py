"""Unit tests for PROJECT EVOLIFE's evolvable human-like NPC cognitive layer."""
from __future__ import annotations

import numpy as np
import pytest

from backend.engine.cognitive import (
    CIVIC_ACTIONS,
    CIVIC_ROLES,
    MOODS,
    CognitiveProfile,
    EvolvableNeuralPolicy,
    compute_autonomy_score,
    generate_npc_dialogue,
    generate_npc_name,
    mutate_weights,
    recombine_weights,
)


def test_civic_constants_match_spec() -> None:
    assert CIVIC_ACTIONS == (
        "explore",
        "search",
        "gather",
        "rest",
        "communicate",
        "cooperate",
        "experiment",
        "reproduce",
        "work_building",
        "socialize_cafe",
    )
    assert CIVIC_ROLES == (
        "citizen",
        "barista",
        "banker",
        "researcher",
        "scout",
        "builder",
        "guardian",
    )
    assert MOODS == ("curious", "happy", "focused", "stressed", "inspired")


def test_evolvable_neural_policy_forward_and_validation() -> None:
    rng = np.random.default_rng(42)
    policy = EvolvableNeuralPolicy(rng=rng)
    assert policy.w1.shape == (16, 12)
    assert policy.b1.shape == (12,)
    assert policy.w2.shape == (12, 10)
    assert policy.b2.shape == (10,)

    features = rng.normal(size=16)
    logits = policy.decide_logits(features)
    assert logits.shape == (10,)
    assert np.all(np.isfinite(logits))

    probs = policy.action_probabilities(features)
    assert probs.shape == (10,)
    assert np.isclose(np.sum(probs), 1.0)

    idx, action_name, sel_probs = policy.select_action(features, rng=rng)
    assert 0 <= idx < 10
    assert action_name == CIVIC_ACTIONS[idx]
    assert np.allclose(sel_probs, probs)

    with pytest.raises(ValueError):
        policy.decide_logits(np.zeros(8))


def test_policy_recombination_and_mutation() -> None:
    rng_a = np.random.default_rng(1)
    rng_b = np.random.default_rng(2)
    parent_a = EvolvableNeuralPolicy(rng=rng_a)
    parent_b = EvolvableNeuralPolicy(rng=rng_b)

    child = recombine_weights(parent_a, parent_b, rng=np.random.default_rng(99))
    assert np.all((child.w1 == parent_a.w1) | (child.w1 == parent_b.w1))
    assert np.all((child.w2 == parent_a.w2) | (child.w2 == parent_b.w2))

    before_w1 = child.w1.copy()
    mutate_weights(child, rng=np.random.default_rng(100), rate=0.5, scale=0.2)
    assert not np.allclose(before_w1, child.w1)
    assert np.all(np.abs(child.w1) <= EvolvableNeuralPolicy.WEIGHT_CLIP)


def test_lifetime_td_error_plasticity() -> None:
    rng = np.random.default_rng(7)
    policy = EvolvableNeuralPolicy(rng=rng)
    features = rng.normal(size=16)
    target_action = CIVIC_ACTIONS.index("work_building")

    probs_before = policy.action_probabilities(features)
    norm_pos = policy.adapt_weights(features, target_action, td_error=1.5, lr=0.05)
    assert norm_pos > 0.0
    probs_after_pos = policy.action_probabilities(features)
    assert probs_after_pos[target_action] > probs_before[target_action]

    policy_neg = policy.clone()
    probs_mid = policy_neg.action_probabilities(features)
    norm_neg = policy_neg.adapt_weights(features, target_action, td_error=-1.5, lr=0.05)
    assert norm_neg > 0.0
    probs_after_neg = policy_neg.action_probabilities(features)
    assert probs_after_neg[target_action] < probs_mid[target_action]


def test_policy_serialization_roundtrip() -> None:
    policy = EvolvableNeuralPolicy(rng=np.random.default_rng(11))
    restored = EvolvableNeuralPolicy.from_dict(policy.to_dict())
    x = np.linspace(-1.0, 1.0, 16)
    assert np.allclose(policy.decide_logits(x), restored.decide_logits(x))


def test_npc_name_generation_deterministic() -> None:
    name_a = generate_npc_name(1, np.random.default_rng(123))
    name_b = generate_npc_name(1, np.random.default_rng(123))
    assert name_a == name_b
    assert name_a.endswith("-001")
    assert generate_npc_name(14).endswith("-014")


def test_cognitive_profile_civic_state_and_autonomy() -> None:
    profile = CognitiveProfile(
        npc_name="Guy-001",
        role="barista",
        credits=50.0,
    )
    assert profile.earn_credits(25.0) == 75.0
    assert profile.spend_credits(30.0) is True
    assert profile.credits == 45.0
    assert profile.spend_credits(100.0) is False

    assert profile.update_mood(energy=0.2, hunger=0.8, recent_reward=0.0) == "stressed"
    assert profile.update_mood(energy=0.8, hunger=0.2, recent_reward=0.9) == "inspired"
    assert profile.update_mood(energy=0.7, hunger=0.2, recent_reward=0.1, nearby_allies=3) == "happy"

    assert profile.get_trust("player") == 0.5
    assert profile.adjust_trust("player", 0.4) == 0.9
    assert profile.adjust_trust("player", 0.5) == 1.0
    assert profile.adjust_trust("rival", -0.8) == 0.0

    profile.add_memory("Served coffee to Maya-004", tick=12, reward=0.6)
    profile.tasks_solved = 3
    score = profile.refresh_autonomy_score()
    assert 0.0 < score <= 1.0

    base = compute_autonomy_score(0.0, 0, 0, 0)
    rich = compute_autonomy_score(1.2, 20, 6, 4)
    assert base == 0.0
    assert 0.0 < rich <= 1.0
    assert rich > compute_autonomy_score(1.2, 2, 1, 1)


def test_generate_npc_dialogue_grounded_and_llm_fallback() -> None:
    profile = CognitiveProfile(
        npc_name="Millie-014",
        role="researcher",
        credits=140.0,
        mood="inspired",
        trust_scores={"player": 0.85},
    )
    profile.add_memory("Mapped energy spike near Academy", tick=42, reward=0.8)

    reply = generate_npc_dialogue(profile, "How are your credits and recent news?")
    assert "Millie-014" in reply
    assert "140" in reply

    mem_reply = generate_npc_dialogue(profile, "What do you remember recently?")
    assert "Mapped energy spike near Academy" in mem_reply

    low_trust_dict = {
        "npc_name": "Guy-001",
        "role": "guardian",
        "mood": "stressed",
        "credits": 10.0,
        "trust_scores": {"player": 0.15},
        "recent_memories": ["Patrolled East Avenue"],
    }
    guarded_reply = generate_npc_dialogue(low_trust_dict, "Hey there")
    assert "Guy-001" in guarded_reply
    assert "guard" in guarded_reply.lower()

    # Optional LLM path
    llm_reply = generate_npc_dialogue(
        profile,
        "Hello",
        optional_llm_fn=lambda sys_prompt, msg: f"LLM({profile.npc_name}): Ready to collaborate.",
    )
    assert llm_reply == "LLM(Millie-014): Ready to collaborate."

    # Clean fallback if optional_llm_fn fails or returns None
    def broken_llm(_prompt: str) -> str:
        raise RuntimeError("API quota exhausted")

    fallback_reply = generate_npc_dialogue(profile, "Hello", optional_llm_fn=broken_llm)
    assert "Millie-014" in fallback_reply
    assert len(fallback_reply) > 15
