"""Grounded organism state narrator (optional LLM narration with deterministic fallback).

Design boundary: the voice layer narrates observed telemetry and episodic memories only.
It NEVER selects organism actions and NEVER claims consciousness or sentience.
"""
from __future__ import annotations

from typing import Any, Dict

from backend.agents.llm_client import call_llm_chat, llm_is_configured
from backend.engine.organism import Organism


class VoiceNarrator:
    """Produces first-person telemetry-grounded narration for an inspected organism."""

    def narrate_organism(self, org: Organism, world_tick: int, season: str, weather: str) -> Dict[str, Any]:
        mems = list(org.learning.memories)[-6:]
        mem_lines = [
            f"tick {m.tick}: {m.action} -> {m.outcome} (reward={m.reward:+.3f})"
            for m in mems
        ]
        trait = org.genetics.dominant_trait()
        biome = org.observations.get("biome", "unknown")
        best_res = org.observations.get("best_resource", "biomass")

        grounded = {
            "tick": world_tick,
            "generation": org.generation,
            "age": org.age,
            "status": org.status,
            "objective": org.current_objective,
            "dominant_trait": trait,
            "biome": biome,
            "energy": round(org.energy, 3),
            "health": round(org.health, 3),
            "hunger": round(org.hunger, 3),
            "knowledge_score": org.knowledge_score,
            "memory_count": len(org.learning.memories),
        }

        if llm_is_configured():
            prompt = (
                f"World: tick={world_tick}, season={season}, weather={weather}, biome={biome}, top_local_resource={best_res}.\n"
                f"Organism {org.id} (Gen {org.generation}, age {org.age}, dominant_trait={trait}): "
                f"status={org.status}, current_objective={org.current_objective}, "
                f"energy={org.energy:.2f}, health={org.health:.2f}, hunger={org.hunger:.2f}, "
                f"knowledge_score={org.knowledge_score:.2f}, tasks_solved={org.tasks_solved}.\n"
                f"Recent episodic memories:\n" + ("\n".join(mem_lines) if mem_lines else "none")
            )
            llm_res = call_llm_chat(
                system_prompt=(
                    "You are a concise scientific telemetry narrator voicing an artificial organism's "
                    "state in 2-3 present-tense sentences. Use ONLY the provided metrics and memories. "
                    "Do not claim sentience or invent numbers."
                ),
                user_prompt=prompt,
                max_tokens=130,
                temperature=0.4,
                timeout=6.0,
            )
            if llm_res:
                return {
                    "organism_id": org.id,
                    "mode": "llm",
                    "model": llm_res["model"],
                    "narration": llm_res["text"],
                    "grounded_metrics": grounded,
                }

        # Deterministic grounded fallback
        last_mem = mems[-1] if mems else None
        mem_phrase = (
            f"Last recorded outcome was `{last_mem.outcome}` at tick {last_mem.tick} (reward {last_mem.reward:+.3f})."
            if last_mem
            else "No episodic memories recorded yet."
        )
        need_phrase = (
            "Hunger is elevated, prioritizing foraging."
            if org.hunger > 0.55
            else ("Energy reserves are low, favoring recovery." if org.energy < 0.35 else "Vitality reserves are stable.")
        )
        text = (
            f"[{org.id} | Gen {org.generation}, {trait}] Currently in `{biome}` under `{weather}` weather, "
            f"executing `{org.current_objective}` (energy {org.energy:.0%}, health {org.health:.0%}). "
            f"{need_phrase} {mem_phrase}"
        )
        return {
            "organism_id": org.id,
            "mode": "deterministic_fallback",
            "model": None,
            "narration": text,
            "grounded_metrics": grounded,
        }
