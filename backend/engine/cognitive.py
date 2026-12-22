"""Evolvable Human-Like NPC Cognitive & Civic Intelligence Layer for PROJECT EVOLIFE."""
from __future__ import annotations

from dataclasses import dataclass, field
import inspect
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple, Union
import numpy as np

CIVIC_ACTIONS: Tuple[str, ...] = (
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

CIVIC_ROLES: Tuple[str, ...] = (
    "citizen",
    "barista",
    "banker",
    "researcher",
    "scout",
    "builder",
    "guardian",
)

MOODS: Tuple[str, ...] = (
    "curious",
    "happy",
    "focused",
    "stressed",
    "inspired",
)

NPC_FIRST_NAMES: Tuple[str, ...] = (
    "Guy",
    "Millie",
    "Ava",
    "Noah",
    "Maya",
    "Liam",
    "Zoe",
    "Kai",
    "Elena",
    "Marcus",
    "Nora",
    "Owen",
    "Clara",
    "Leo",
    "Iris",
    "Julian",
    "Sora",
    "Theo",
    "Ruby",
    "Milo",
    "Aria",
    "Lucas",
    "Nina",
    "Ethan",
)


def generate_npc_name(idx: int, rng: Optional[np.random.Generator] = None) -> str:
    """Return a deterministic human-readable NPC name such as 'Guy-001' or 'Millie-014'."""
    safe_idx = max(0, int(idx))
    if rng is not None:
        first = NPC_FIRST_NAMES[int(rng.integers(0, len(NPC_FIRST_NAMES)))]
    else:
        first = NPC_FIRST_NAMES[safe_idx % len(NPC_FIRST_NAMES)]
    return f"{first}-{safe_idx:03d}"


def compute_autonomy_score(
    policy_entropy: float,
    memory_count: int,
    tasks_solved: int,
    social_links: int,
) -> float:
    """
    Compute an honest empirical autonomy metric in [0.0, 1.0] from observable
    policy diversity, episodic memory depth, solved tasks, and social links.
    """
    mem_term = 1.0 - float(np.exp(-max(0, int(memory_count)) / 12.0))
    task_term = 1.0 - float(np.exp(-max(0, int(tasks_solved)) / 5.0))
    social_term = 1.0 - float(np.exp(-max(0, int(social_links)) / 5.0))

    max_entropy = float(np.log(len(CIVIC_ACTIONS)))
    norm_ent = float(np.clip(float(policy_entropy) / max_entropy, 0.0, 1.0)) if max_entropy > 0 else 0.0
    # Balanced policy diversity peaks around mid-entropy rather than pure uniform noise or rigid collapse.
    ent_term = float(np.clip(1.0 - abs(norm_ent - 0.55) / 0.55, 0.0, 1.0))

    score = 0.30 * mem_term + 0.35 * task_term + 0.20 * social_term + 0.15 * ent_term
    return round(float(np.clip(score, 0.0, 1.0)), 4)


class EvolvableNeuralPolicy:
    """Compact NumPy-backed 16 -> 12 -> 10 MLP with genetic & TD-plasticity operators."""

    INPUT_DIM: int = 16
    HIDDEN_DIM: int = 12
    OUTPUT_DIM: int = len(CIVIC_ACTIONS)
    WEIGHT_CLIP: float = 5.0

    def __init__(
        self,
        w1: Optional[np.ndarray] = None,
        b1: Optional[np.ndarray] = None,
        w2: Optional[np.ndarray] = None,
        b2: Optional[np.ndarray] = None,
        rng: Optional[np.random.Generator] = None,
    ) -> None:
        gen = rng if rng is not None else np.random.default_rng()
        if w1 is None:
            self.w1 = gen.normal(0.0, np.sqrt(2.0 / self.INPUT_DIM), size=(self.INPUT_DIM, self.HIDDEN_DIM))
        else:
            self.w1 = np.array(w1, dtype=np.float64, copy=True)

        if b1 is None:
            self.b1 = np.zeros(self.HIDDEN_DIM, dtype=np.float64)
        else:
            self.b1 = np.array(b1, dtype=np.float64, copy=True)

        if w2 is None:
            self.w2 = gen.normal(0.0, np.sqrt(2.0 / self.HIDDEN_DIM), size=(self.HIDDEN_DIM, self.OUTPUT_DIM))
        else:
            self.w2 = np.array(w2, dtype=np.float64, copy=True)

        if b2 is None:
            self.b2 = np.zeros(self.OUTPUT_DIM, dtype=np.float64)
        else:
            self.b2 = np.array(b2, dtype=np.float64, copy=True)

        self._validate_shapes()

    def _validate_shapes(self) -> None:
        if self.w1.shape != (self.INPUT_DIM, self.HIDDEN_DIM):
            raise ValueError(f"w1 must have shape {(self.INPUT_DIM, self.HIDDEN_DIM)}, got {self.w1.shape}")
        if self.b1.shape != (self.HIDDEN_DIM,):
            raise ValueError(f"b1 must have shape {(self.HIDDEN_DIM,)}, got {self.b1.shape}")
        if self.w2.shape != (self.HIDDEN_DIM, self.OUTPUT_DIM):
            raise ValueError(f"w2 must have shape {(self.HIDDEN_DIM, self.OUTPUT_DIM)}, got {self.w2.shape}")
        if self.b2.shape != (self.OUTPUT_DIM,):
            raise ValueError(f"b2 must have shape {(self.OUTPUT_DIM,)}, got {self.b2.shape}")

    def _prepare_features(self, features: Sequence[float] | np.ndarray) -> np.ndarray:
        x = np.asarray(features, dtype=np.float64).ravel()
        if x.shape[0] != self.INPUT_DIM:
            raise ValueError(f"Expected {self.INPUT_DIM} input features, got {x.shape[0]}")
        return x

    def _forward_with_hidden(self, x: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        hidden = np.tanh(x @ self.w1 + self.b1)
        logits = hidden @ self.w2 + self.b2
        return hidden, logits

    def decide_logits(self, features: Sequence[float] | np.ndarray) -> np.ndarray:
        """Run a forward pass and return raw action logits of shape (10,)."""
        x = self._prepare_features(features)
        _, logits = self._forward_with_hidden(x)
        return logits

    @staticmethod
    def _softmax(logits: np.ndarray, temperature: float = 1.0) -> np.ndarray:
        temp = max(1e-6, float(temperature))
        scaled = logits / temp
        shifted = scaled - np.max(scaled)
        exp_vals = np.exp(shifted)
        return exp_vals / np.sum(exp_vals)

    def action_probabilities(
        self,
        features: Sequence[float] | np.ndarray,
        temperature: float = 1.0,
    ) -> np.ndarray:
        """Return softmax action probabilities over the 10 civic-ecological actions."""
        logits = self.decide_logits(features)
        return self._softmax(logits, temperature=temperature)

    @staticmethod
    def compute_entropy(probs: np.ndarray) -> float:
        """Compute Shannon entropy (in nats) of an action probability vector."""
        p = np.clip(np.asarray(probs, dtype=np.float64), 1e-12, 1.0)
        p = p / np.sum(p)
        return float(-np.sum(p * np.log(p)))

    def select_action(
        self,
        features: Sequence[float] | np.ndarray,
        rng: Optional[np.random.Generator] = None,
        temperature: float = 1.0,
        greedy: bool = False,
    ) -> Tuple[int, str, np.ndarray]:
        """Select an action index and name, returning (action_idx, action_name, probs)."""
        probs = self.action_probabilities(features, temperature=temperature)
        if greedy:
            idx = int(np.argmax(probs))
        else:
            gen = rng if rng is not None else np.random.default_rng()
            idx = int(gen.choice(self.OUTPUT_DIM, p=probs))
        return idx, CIVIC_ACTIONS[idx], probs

    def adapt_weights(
        self,
        features: Sequence[float] | np.ndarray,
        action_idx: int,
        td_error: float,
        lr: float = 0.02,
    ) -> float:
        """
        Apply lifetime TD-error modulated plasticity to policy weights.
        Positive td_error reinforces the chosen action; negative td_error suppresses it.
        Returns the L2 norm of the applied weight update.
        """
        if not (0 <= int(action_idx) < self.OUTPUT_DIM):
            raise ValueError(f"action_idx must be in [0, {self.OUTPUT_DIM - 1}], got {action_idx}")

        x = self._prepare_features(features)
        hidden, logits = self._forward_with_hidden(x)
        probs = self._softmax(logits)

        clipped_td = float(np.clip(td_error, -5.0, 5.0))
        step_lr = max(0.0, float(lr))

        grad_logits = -probs
        grad_logits[int(action_idx)] += 1.0
        delta_out = step_lr * clipped_td * grad_logits

        dw2 = np.outer(hidden, delta_out)
        db2 = delta_out

        dh = (delta_out @ self.w2.T) * (1.0 - hidden ** 2)
        dw1 = np.outer(x, dh)
        db1 = dh

        self.w2 = np.clip(self.w2 + dw2, -self.WEIGHT_CLIP, self.WEIGHT_CLIP)
        self.b2 = np.clip(self.b2 + db2, -self.WEIGHT_CLIP, self.WEIGHT_CLIP)
        self.w1 = np.clip(self.w1 + dw1, -self.WEIGHT_CLIP, self.WEIGHT_CLIP)
        self.b1 = np.clip(self.b1 + db1, -self.WEIGHT_CLIP, self.WEIGHT_CLIP)

        update_norm = float(
            np.sqrt(np.sum(dw1 ** 2) + np.sum(db1 ** 2) + np.sum(dw2 ** 2) + np.sum(db2 ** 2))
        )
        return update_norm

    @classmethod
    def recombine_weights(
        cls,
        parent_a: "EvolvableNeuralPolicy",
        parent_b: "EvolvableNeuralPolicy",
        rng: Optional[np.random.Generator] = None,
    ) -> "EvolvableNeuralPolicy":
        """Uniform genetic recombination of two parent policies."""
        gen = rng if rng is not None else np.random.default_rng()
        w1 = np.where(gen.random(parent_a.w1.shape) < 0.5, parent_a.w1, parent_b.w1)
        b1 = np.where(gen.random(parent_a.b1.shape) < 0.5, parent_a.b1, parent_b.b1)
        w2 = np.where(gen.random(parent_a.w2.shape) < 0.5, parent_a.w2, parent_b.w2)
        b2 = np.where(gen.random(parent_a.b2.shape) < 0.5, parent_a.b2, parent_b.b2)
        return cls(w1=w1, b1=b1, w2=w2, b2=b2, rng=gen)

    def mutate_weights(
        self,
        rng: Optional[np.random.Generator] = None,
        rate: float = 0.1,
        scale: float = 0.15,
    ) -> "EvolvableNeuralPolicy":
        """Mutate weights in-place with Gaussian perturbations and return self."""
        gen = rng if rng is not None else np.random.default_rng()
        mut_rate = float(np.clip(rate, 0.0, 1.0))
        mut_scale = max(0.0, float(scale))

        for attr in ("w1", "b1", "w2", "b2"):
            arr = getattr(self, attr)
            mask = gen.random(arr.shape) < mut_rate
            noise = gen.normal(0.0, mut_scale, size=arr.shape)
            updated = np.clip(arr + np.where(mask, noise, 0.0), -self.WEIGHT_CLIP, self.WEIGHT_CLIP)
            setattr(self, attr, updated)
        return self

    def clone(self) -> "EvolvableNeuralPolicy":
        return EvolvableNeuralPolicy(w1=self.w1, b1=self.b1, w2=self.w2, b2=self.b2)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "w1": self.w1.tolist(),
            "b1": self.b1.tolist(),
            "w2": self.w2.tolist(),
            "b2": self.b2.tolist(),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "EvolvableNeuralPolicy":
        return cls(w1=data["w1"], b1=data["b1"], w2=data["w2"], b2=data["b2"])


def recombine_weights(
    parent_a: EvolvableNeuralPolicy,
    parent_b: EvolvableNeuralPolicy,
    rng: Optional[np.random.Generator] = None,
) -> EvolvableNeuralPolicy:
    """Module-level wrapper for EvolvableNeuralPolicy.recombine_weights."""
    return EvolvableNeuralPolicy.recombine_weights(parent_a, parent_b, rng=rng)


def mutate_weights(
    policy: EvolvableNeuralPolicy,
    rng: Optional[np.random.Generator] = None,
    rate: float = 0.1,
    scale: float = 0.15,
) -> EvolvableNeuralPolicy:
    """Module-level wrapper for EvolvableNeuralPolicy.mutate_weights."""
    return policy.mutate_weights(rng=rng, rate=rate, scale=scale)


@dataclass
class CognitiveProfile:
    """Civic identity, economic state, mood, social trust, and evolvable policy for an NPC."""

    npc_name: str
    role: str = "citizen"
    credits: float = 50.0
    mood: str = "curious"
    trust_scores: Dict[str, float] = field(default_factory=dict)
    policy: EvolvableNeuralPolicy = field(default_factory=EvolvableNeuralPolicy)
    recent_memories: List[Dict[str, Any]] = field(default_factory=list)
    tasks_solved: int = 0
    last_action: str = "explore"
    last_policy_entropy: float = 1.5
    autonomy_score: float = 0.0

    def __post_init__(self) -> None:
        if self.role not in CIVIC_ROLES:
            self.role = "citizen"
        if self.mood not in MOODS:
            self.mood = "curious"
        self.credits = round(max(0.0, float(self.credits)), 2)
        self.refresh_autonomy_score()

    def update_mood(
        self,
        energy: float,
        hunger: float,
        recent_reward: float,
        nearby_allies: int = 0,
    ) -> str:
        """Update and return the NPC's mood from physiological and social signals."""
        if hunger > 0.75 or energy < 0.25 or recent_reward < -0.5:
            self.mood = "stressed"
        elif recent_reward > 0.6:
            self.mood = "inspired"
        elif nearby_allies >= 2 and energy > 0.5:
            self.mood = "happy"
        elif energy > 0.6 and recent_reward >= 0.0:
            self.mood = "focused"
        else:
            self.mood = "curious"
        return self.mood

    def get_trust(self, entity_id: str) -> float:
        return float(self.trust_scores.get(entity_id, 0.5))

    def adjust_trust(self, entity_id: str, delta: float) -> float:
        updated = float(np.clip(self.get_trust(entity_id) + float(delta), 0.0, 1.0))
        self.trust_scores[entity_id] = round(updated, 4)
        self.refresh_autonomy_score()
        return self.trust_scores[entity_id]

    def earn_credits(self, amount: float) -> float:
        self.credits = round(max(0.0, self.credits + max(0.0, float(amount))), 2)
        return self.credits

    def spend_credits(self, amount: float) -> bool:
        cost = max(0.0, float(amount))
        if self.credits < cost:
            return False
        self.credits = round(self.credits - cost, 2)
        return True

    def add_memory(
        self,
        summary: str,
        tick: int = 0,
        reward: float = 0.0,
        max_memories: int = 16,
    ) -> None:
        self.recent_memories.append(
            {
                "tick": int(tick),
                "summary": str(summary),
                "reward": round(float(reward), 4),
            }
        )
        if len(self.recent_memories) > max(1, int(max_memories)):
            self.recent_memories = self.recent_memories[-max_memories:]
        self.refresh_autonomy_score()

    def refresh_autonomy_score(self) -> float:
        self.autonomy_score = compute_autonomy_score(
            policy_entropy=self.last_policy_entropy,
            memory_count=len(self.recent_memories),
            tasks_solved=self.tasks_solved,
            social_links=len(self.trust_scores),
        )
        return self.autonomy_score

    def to_dict(self) -> Dict[str, Any]:
        return {
            "npc_name": self.npc_name,
            "role": self.role,
            "credits": round(self.credits, 2),
            "mood": self.mood,
            "trust_scores": dict(self.trust_scores),
            "recent_memories": list(self.recent_memories),
            "tasks_solved": int(self.tasks_solved),
            "last_action": self.last_action,
            "last_policy_entropy": round(self.last_policy_entropy, 4),
            "autonomy_score": round(self.autonomy_score, 4),
        }


_ROLE_LINES: Dict[str, str] = {
    "barista": "I've been keeping the espresso machine running at the cafe.",
    "banker": "I'm tracking credit flows and vault reserves across the district.",
    "researcher": "I'm logging behavioral experiments and local resource patterns.",
    "scout": "I've been mapping the avenues and checking outer-block supplies.",
    "builder": "I'm reinforcing civic structures and keeping the block in shape.",
    "guardian": "I'm patrolling the crossroads to keep the neighborhood safe.",
    "citizen": "I'm making my way through the city and pitching in where I can.",
}

_MOOD_PREFIX: Dict[str, str] = {
    "curious": "I've been wondering about what's next around here.",
    "happy": "Things are feeling bright today!",
    "focused": "Staying locked in on the task ahead.",
    "stressed": "It's been a demanding shift, honestly.",
    "inspired": "I just had a great spark of momentum!",
}


def _extract_state_fields(npc_state: Union[CognitiveProfile, Dict[str, Any]]) -> Dict[str, Any]:
    if isinstance(npc_state, CognitiveProfile):
        return {
            "npc_name": npc_state.npc_name,
            "role": npc_state.role,
            "mood": npc_state.mood,
            "credits": npc_state.credits,
            "recent_memories": npc_state.recent_memories,
            "trust_scores": npc_state.trust_scores,
            "last_action": npc_state.last_action,
            "autonomy_score": npc_state.autonomy_score,
        }
    return {
        "npc_name": str(npc_state.get("npc_name") or npc_state.get("name") or "Citizen-000"),
        "role": str(npc_state.get("role", "citizen")),
        "mood": str(npc_state.get("mood", "curious")),
        "credits": float(npc_state.get("credits", 50.0)),
        "recent_memories": list(npc_state.get("recent_memories", [])),
        "trust_scores": dict(npc_state.get("trust_scores", {})),
        "last_action": str(npc_state.get("last_action", "explore")),
        "autonomy_score": float(npc_state.get("autonomy_score", 0.0)),
    }


def _format_memory_snippet(recent_memories: List[Any]) -> Optional[str]:
    if not recent_memories:
        return None
    latest = recent_memories[-1]
    if isinstance(latest, dict):
        text = latest.get("summary") or latest.get("outcome") or latest.get("action")
        return str(text) if text else None
    return str(latest)


def _call_optional_llm(
    optional_llm_fn: Callable[..., Optional[str]],
    system_prompt: str,
    user_message: str,
) -> Optional[str]:
    try:
        sig = inspect.signature(optional_llm_fn)
        params = [
            p for p in sig.parameters.values()
            if p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
        ]
        has_varargs = any(p.kind == inspect.Parameter.VAR_POSITIONAL for p in sig.parameters.values())
        if has_varargs or len(params) >= 2:
            result = optional_llm_fn(system_prompt, user_message)
        elif len(params) == 1:
            result = optional_llm_fn(f"{system_prompt}\nUser: {user_message}")
        else:
            result = optional_llm_fn()
        if isinstance(result, str) and result.strip():
            return result.strip()
    except Exception:
        return None
    return None


def generate_npc_dialogue(
    npc_state: Union[CognitiveProfile, Dict[str, Any]],
    user_message: str,
    optional_llm_fn: Optional[Callable[..., Optional[str]]] = None,
) -> str:
    """
    Generate an in-character NPC reply grounded in name, role, mood, credits,
    recent memories, and relationship trust. Uses optional_llm_fn if provided
    and falls back cleanly to rich contextual procedural dialogue.
    """
    state = _extract_state_fields(npc_state)
    name = state["npc_name"]
    role = state["role"]
    mood = state["mood"]
    credits = state["credits"]
    trust_scores = state["trust_scores"]
    player_trust = float(trust_scores.get("player", 0.5))
    memory_snippet = _format_memory_snippet(state["recent_memories"])

    if optional_llm_fn is not None:
        system_prompt = (
            f"You are {name}, a {role} in Free City. Mood: {mood}. "
            f"Credits: {credits:.2f}. Player trust: {player_trust:.2f}. "
            f"Recent memory: {memory_snippet or 'none'}. Reply concisely in-character."
        )
        llm_reply = _call_optional_llm(optional_llm_fn, system_prompt, user_message)
        if llm_reply:
            return llm_reply

    msg_lower = (user_message or "").strip().lower()

    if player_trust >= 0.75:
        greeting = f"Good to see you again, friend — it's {name}."
    elif player_trust <= 0.3:
        greeting = f"Easy there. I'm {name}, and I'm keeping my guard up."
    else:
        greeting = f"Hey there, I'm {name}."

    mood_line = _MOOD_PREFIX.get(mood, _MOOD_PREFIX["curious"])
    role_line = _ROLE_LINES.get(role, _ROLE_LINES["citizen"])

    parts: List[str] = [greeting, mood_line]

    if any(k in msg_lower for k in ("credit", "money", "pay", "bank", "work", "job", "buy")):
        if credits < 20.0:
            econ_line = f"My wallet's pretty tight at {credits:.0f} credits, so I'm looking for steady work."
        elif credits > 100.0:
            econ_line = f"I'm sitting comfortably at {credits:.0f} credits right now."
        else:
            econ_line = f"I've got {credits:.0f} credits on hand — enough to get by."
        parts.append(role_line)
        parts.append(econ_line)
    elif any(k in msg_lower for k in ("remember", "memory", "recent", "happen", "news", "doing")):
        parts.append(role_line)
        if memory_snippet:
            parts.append(f"Last thing on my mind: {memory_snippet}.")
        else:
            parts.append(f"My last move was '{state['last_action']}' out on the block.")
    else:
        parts.append(role_line)
        if memory_snippet:
            parts.append(f"Earlier I noted: {memory_snippet}.")

    return " ".join(parts)
