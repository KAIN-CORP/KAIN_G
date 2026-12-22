"""Individual, Social, and Intergenerational Learning Engine (separate from genetic traits)."""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Any, Deque, Dict, List, Optional, Tuple
import numpy as np

BEHAVIOURS = (
    "explore",
    "search",
    "gather",
    "rest",
    "communicate",
    "cooperate",
    "experiment",
    "reproduce",
)


@dataclass
class MemoryEntry:
    tick: int
    context: str
    action: str
    reward: float
    x: float
    y: float
    outcome: str
    importance: float = 0.5

    def to_dict(self) -> Dict[str, Any]:
        return {
            "tick": self.tick,
            "context": self.context,
            "action": self.action,
            "reward": round(self.reward, 4),
            "x": round(self.x, 2),
            "y": round(self.y, 2),
            "outcome": self.outcome,
            "importance": round(self.importance, 3),
        }


class LearningModule:
    """
    Separates learned policy & episodic experience from genetic Genome.
    Uses contextual tabular Q-learning updated by genuine reward/penalty signals.
    """

    def __init__(self, memory_capacity: int = 24, discount_factor: float = 0.85):
        self.memory_capacity = max(8, int(memory_capacity))
        self.discount_factor = float(discount_factor)
        self.memories: Deque[MemoryEntry] = deque(maxlen=self.memory_capacity)
        # context_key -> {action: Q_value}
        self.q_table: Dict[str, Dict[str, float]] = {}
        # Learned spatial resource hotspots: biome/sector -> estimated yield
        self.knowledge_base: Dict[str, Any] = {
            "discovered_strategies": [],
            "successful_resource_spots": [],
            "task_solutions": {},
        }
        self.cumulative_reward: float = 0.0
        self.total_updates: int = 0
        self.reward_history: Deque[float] = deque(maxlen=40)

    def _ensure_context(self, context: str) -> Dict[str, float]:
        if context not in self.q_table:
            self.q_table[context] = {a: 0.0 for a in BEHAVIOURS}
        return self.q_table[context]

    @staticmethod
    def encode_context(
        hunger: float,
        energy: float,
        health: float,
        local_resource_richness: float,
        nearby_count: int,
        hazard_present: bool,
        is_night: bool,
    ) -> str:
        h_bin = "starving" if hunger > 0.7 else ("hungry" if hunger > 0.4 else "fed")
        e_bin = "tired" if energy < 0.35 else ("mid_e" if energy < 0.7 else "high_e")
        r_bin = "rich" if local_resource_richness > 0.8 else ("scarce" if local_resource_richness < 0.25 else "mod_r")
        s_bin = "group" if nearby_count >= 2 else ("pair" if nearby_count == 1 else "alone")
        hz_bin = "hazard" if hazard_present else ("night" if is_night else "safe")
        return f"{h_bin}|{e_bin}|{r_bin}|{s_bin}|{hz_bin}"

    def select_action(
        self,
        context: str,
        priors: Dict[str, float],
        learning_rate: float,
        epsilon: float,
        rng: np.random.Generator,
        allowed_actions: Optional[List[str]] = None,
    ) -> str:
        q_row = self._ensure_context(context)
        candidates = allowed_actions or list(BEHAVIOURS)

        if float(rng.random()) < epsilon:
            weights = np.array([max(0.05, priors.get(a, 0.1)) for a in candidates], dtype=np.float64)
            weights /= weights.sum()
            return str(rng.choice(candidates, p=weights))

        # Combine genetic/need priors with learned Q-values
        # As total_updates grows, learned Q-values gain more authority over innate priors
        learned_weight = min(1.0, 0.35 + 0.015 * self.total_updates * (0.5 + learning_rate))
        best_a = candidates[0]
        best_score = -1e9
        for a in candidates:
            score = priors.get(a, 0.0) + learned_weight * q_row.get(a, 0.0)
            if score > best_score:
                best_score = score
                best_a = a
        return best_a

    def update(
        self,
        tick: int,
        context: str,
        action: str,
        reward: float,
        next_context: str,
        learning_rate: float,
        x: float,
        y: float,
        outcome: str,
    ) -> None:
        q_cur = self._ensure_context(context)
        q_next = self._ensure_context(next_context)
        max_next = max(q_next.values()) if q_next else 0.0
        old_q = q_cur.get(action, 0.0)
        td_target = reward + self.discount_factor * max_next
        q_cur[action] = round(old_q + learning_rate * (td_target - old_q), 5)

        self.cumulative_reward += reward
        self.total_updates += 1
        self.reward_history.append(reward)

        importance = min(1.0, 0.25 + abs(reward) * 1.2)
        self.memories.append(
            MemoryEntry(
                tick=tick,
                context=context,
                action=action,
                reward=reward,
                x=x,
                y=y,
                outcome=outcome,
                importance=importance,
            )
        )

    def imitate_from(self, mentor: "LearningModule", blend: float = 0.25) -> int:
        """Social learning: blend top Q-values and share successful strategy hints."""
        transferred = 0
        for ctx, mentor_actions in list(mentor.q_table.items())[:16]:
            q_self = self._ensure_context(ctx)
            best_act, best_val = max(mentor_actions.items(), key=lambda kv: kv[1])
            if best_val > 0.05:
                q_self[best_act] = round((1.0 - blend) * q_self.get(best_act, 0.0) + blend * best_val, 5)
                transferred += 1
        # Share known hotspots (bounded)
        for spot in mentor.knowledge_base.get("successful_resource_spots", [])[-3:]:
            if spot not in self.knowledge_base["successful_resource_spots"]:
                self.knowledge_base["successful_resource_spots"].append(spot)
                self.knowledge_base["successful_resource_spots"] = self.knowledge_base["successful_resource_spots"][-10:]
        return transferred

    def inherit_knowledge_from(self, parent: "LearningModule", retention: float = 0.35) -> None:
        """Intergenerational learning: partial cultural transfer distinct from genetic inheritance."""
        for ctx, actions in list(parent.q_table.items())[:12]:
            self.q_table[ctx] = {a: round(v * retention, 5) for a, v in actions.items()}
        self.knowledge_base["discovered_strategies"] = list(
            parent.knowledge_base.get("discovered_strategies", [])[-5:]
        )
        self.knowledge_base["successful_resource_spots"] = list(
            parent.knowledge_base.get("successful_resource_spots", [])[-4:]
        )

    def record_resource_spot(self, x: float, y: float, resource_type: str, yield_amt: float) -> None:
        entry = {"x": round(x, 1), "y": round(y, 1), "resource": resource_type, "yield": round(yield_amt, 2)}
        spots = self.knowledge_base["successful_resource_spots"]
        spots.append(entry)
        if len(spots) > 10:
            self.knowledge_base["successful_resource_spots"] = spots[-10:]

    def knowledge_score(self) -> float:
        q_strength = sum(max(0.0, max(v.values())) for v in self.q_table.values()) if self.q_table else 0.0
        spots = len(self.knowledge_base.get("successful_resource_spots", []))
        strats = len(self.knowledge_base.get("discovered_strategies", []))
        tasks = len(self.knowledge_base.get("task_solutions", {}))
        return round(q_strength * 0.4 + spots * 0.25 + strats * 0.8 + tasks * 1.2, 3)

    def recent_reward_avg(self) -> float:
        if not self.reward_history:
            return 0.0
        return round(sum(self.reward_history) / len(self.reward_history), 4)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "memory_capacity": self.memory_capacity,
            "discount_factor": self.discount_factor,
            "cumulative_reward": round(self.cumulative_reward, 4),
            "total_updates": self.total_updates,
            "q_table": self.q_table,
            "knowledge_base": self.knowledge_base,
            "memories": [m.to_dict() for m in self.memories],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "LearningModule":
        mod = cls(
            memory_capacity=int(data.get("memory_capacity", 24)),
            discount_factor=float(data.get("discount_factor", 0.85)),
        )
        mod.cumulative_reward = float(data.get("cumulative_reward", 0.0))
        mod.total_updates = int(data.get("total_updates", 0))
        mod.q_table = {k: dict(v) for k, v in data.get("q_table", {}).items()}
        mod.knowledge_base = dict(data.get("knowledge_base", mod.knowledge_base))
        for m in data.get("memories", []):
            mod.memories.append(MemoryEntry(**m))
        return mod
