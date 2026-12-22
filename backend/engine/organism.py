"""Autonomous Artificial Organism entity for PROJECT EVOLIFE."""
from __future__ import annotations

import math
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
import numpy as np

from backend.config import LearningParams
from backend.engine.cognitive import CIVIC_ROLES, CognitiveProfile, EvolvableNeuralPolicy, generate_npc_name
from backend.engine.communication import CommunicationNetwork
from backend.engine.genetics import Genome
from backend.engine.learning import BEHAVIOURS, LearningModule
from backend.engine.world import RESOURCE_TYPES, World


def _clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, float(v)))


class Organism:
    """
    Autonomous artificial organism with distinct genetic traits (Genome)
    and separate learned/experiential state (LearningModule).
    """

    def __init__(
        self,
        genome: Genome,
        x: float,
        y: float,
        z: float = 0.0,
        generation: int = 0,
        parent_ids: Optional[List[str]] = None,
        birth_tick: int = 0,
        birth_timestamp: Optional[str] = None,
        lineage_id: Optional[str] = None,
        organism_id: Optional[str] = None,
        learning_params: Optional[LearningParams] = None,
    ):
        # Identity
        self.id: str = organism_id or f"org_{uuid.uuid4().hex[:10]}"
        self.generation: int = int(generation)
        self.parent_ids: List[str] = list(parent_ids or [])
        self.birth_tick: int = int(birth_tick)
        self.birth_timestamp: str = birth_timestamp or datetime.now(timezone.utc).isoformat()
        self.age: int = 0
        self.status: str = "active"  # active, foraging, resting, cooperating, experimenting, reproducing, deceased
        self.lineage_id: str = lineage_id or self.id[:10]
        self.death_tick: Optional[int] = None
        self.death_cause: Optional[str] = None

        # Genetics (inherited & immutable during lifetime)
        self.genetics: Genome = genome

        # Internal state
        self.energy: float = 0.78
        self.health: float = 1.0
        self.hunger: float = 0.25
        self.current_objective: str = "explore"
        self.observations: Dict[str, Any] = {}

        # Spatial kinematics
        self.x: float = float(x)
        self.y: float = float(y)
        self.z: float = float(z)
        self.heading: float = 0.0
        self.vx: float = 0.0
        self.vy: float = 0.0

        # Learning & memory (acquired during lifetime, separate from genetics)
        lp = learning_params or LearningParams()
        self.learning = LearningModule(
            memory_capacity=genome.memory_capacity,
            discount_factor=lp.discount_factor,
        )

        # Evolvable civic & neural cognitive profile (Free City NPC layer)
        seed_num = abs(hash(self.id)) % 10000
        self.cognitive = CognitiveProfile(
            npc_name=generate_npc_name(seed_num),
            role=CIVIC_ROLES[seed_num % len(CIVIC_ROLES)],
            credits=50.0,
            policy=EvolvableNeuralPolicy(rng=np.random.default_rng(seed_num + 17)),
        )

        # Lifetime metrics
        self.last_reproduction_tick: int = -1000
        self.offspring_count: int = 0
        self.tasks_solved: int = 0
        self.cooperation_count: int = 0
        self.experiment_count: int = 0
        self.resources_gathered: float = 0.0
        self._last_context: Optional[str] = None
        self._last_action: Optional[str] = None
        self.signal_tokens: Dict[str, str] = {
            "resource_beacon": f"sig_r_{self.lineage_id[-3:]}",
            "hazard_warning": f"sig_h_{self.lineage_id[-3:]}",
            "assist_request": f"sig_a_{self.lineage_id[-3:]}",
            "cooperate_invite": f"sig_c_{self.lineage_id[-3:]}",
            "knowledge_share": f"sig_k_{self.lineage_id[-3:]}",
        }

    @property
    def knowledge_score(self) -> float:
        return self.learning.knowledge_score()

    def fitness_estimate(self) -> float:
        survival_score = min(1.0, self.age / 250.0) * 0.25
        vitality_score = (self.energy * 0.35 + self.health * 0.35 + (1.0 - self.hunger) * 0.3) * 0.25
        repro_score = min(1.0, self.offspring_count / 4.0) * 0.25
        cog_score = min(1.0, (self.knowledge_score + self.tasks_solved * 1.5) / 8.0) * 0.25
        return round(survival_score + vitality_score + repro_score + cog_score, 4)

    def observe(self, world: World, nearby: List["Organism"]) -> str:
        local_res = world.local_resources(self.x, self.y)
        best_res = max(local_res.items(), key=lambda kv: kv[1] * self.genetics.resource_preference.get(kv[0], 0.25))
        richness = sum(local_res.values()) / 4.0
        hazard_dmg = world.hazard_damage_at(self.x, self.y)
        flux = world.energy_flux_at(self.x, self.y)
        shelter = world.shelter_at(self.x, self.y)
        biome = world.biome_at(self.x, self.y)
        temp = world.temperature_at(self.x, self.y)

        self.observations = {
            "biome": biome,
            "temperature": round(temp, 3),
            "local_resources": {k: round(v, 3) for k, v in local_res.items()},
            "best_resource": best_res[0],
            "energy_flux": round(flux, 4),
            "shelter": round(shelter, 3),
            "hazard_level": round(hazard_dmg, 4),
            "nearby_count": len(nearby),
            "is_night": world.is_night,
            "weather": world.weather,
        }

        return self.learning.encode_context(
            hunger=self.hunger,
            energy=self.energy,
            health=self.health,
            local_resource_richness=richness,
            nearby_count=len(nearby),
            hazard_present=hazard_dmg > 0.005,
            is_night=world.is_night,
        )

    def _compute_action_priors(self, nearby: List["Organism"], can_reproduce: bool) -> Dict[str, float]:
        local_res = self.observations.get("local_resources", {})
        best_res_amt = max(local_res.values()) if local_res else 0.0
        hazard = self.observations.get("hazard_level", 0.0)
        g = self.genetics

        priors = {
            "explore": 0.35 + 0.55 * g.exploration_tendency + (0.2 if best_res_amt < 0.25 else 0.0),
            "search": 0.30 + 0.45 * g.vision_range + (0.45 if self.hunger > 0.45 and best_res_amt < 0.4 else 0.0),
            "gather": 0.25 + (0.95 if (self.hunger > 0.42 or self.energy < 0.55) and best_res_amt > 0.2 else 0.15 * best_res_amt),
            "rest": 0.15 + (0.95 if self.energy < 0.34 or self.health < 0.45 else 0.0) + 0.15 * g.energy_efficiency,
            "communicate": 0.10 + (0.45 * g.communication_tendency if nearby else -0.1),
            "cooperate": 0.10 + (0.60 * g.cooperation_tendency if nearby else -0.15),
            "experiment": 0.12 + 0.40 * g.problem_solving_strategy.get("innovation_rate", 0.3) + (0.2 if self.energy > 0.55 else -0.1),
            "reproduce": 1.10 if can_reproduce else -5.0,
        }
        if hazard > 0.005 and g.risk_preference < 0.5:
            priors["explore"] += 0.5
        return priors

    def step(
        self,
        world: World,
        nearby: List["Organism"],
        comm: CommunicationNetwork,
        rng: np.random.Generator,
        can_reproduce: bool,
        epsilon_base: float = 0.12,
        imitation_blend: float = 0.25,
    ) -> Tuple[str, Optional[str]]:
        """
        Execute one simulation tick for this organism.
        Returns (chosen_action, reproduction_partner_id_or_None).
        """
        if self.status == "deceased":
            return "deceased", None

        self.age += 1
        energy_before = self.energy
        health_before = self.health
        hunger_before = self.hunger

        # 1. Observe environment
        ctx = self.observe(world, nearby)

        # 2. Select action using RL policy + genetic priors
        allowed = [a for a in BEHAVIOURS if (a != "reproduce" or can_reproduce)]
        if not nearby:
            allowed = [a for a in allowed if a not in ("communicate", "cooperate")]
        priors = self._compute_action_priors(nearby, can_reproduce)
        epsilon = max(0.03, epsilon_base * (0.6 + 0.7 * self.genetics.exploration_tendency))
        action = self.learning.select_action(
            context=ctx,
            priors=priors,
            learning_rate=self.genetics.learning_rate,
            epsilon=epsilon,
            rng=rng,
            allowed_actions=allowed,
        )
        self.current_objective = action

        # 3. Execute behaviour
        repro_partner_id: Optional[str] = None
        outcome = "neutral"
        bonus_reward = 0.0

        if action == "explore":
            self.status = "active"
            self._move(world, rng, speed_mult=1.05, seek_hotspot=False)
            if world.selection_pressure == "exploration_bounty":
                self.energy = _clamp(self.energy + 0.012)
                bonus_reward += 0.08
            outcome = "explored"

        elif action == "search":
            self.status = "foraging"
            self._move(world, rng, speed_mult=0.95, seek_hotspot=True)
            outcome = "searched"

        elif action == "gather":
            self.status = "foraging"
            gathered, res_kind = self._do_gather(world)
            if gathered > 0.01:
                self.resources_gathered += gathered
                self.learning.record_resource_spot(self.x, self.y, res_kind, gathered)
                outcome = f"gathered_{res_kind}"
                bonus_reward += gathered * 0.35
            else:
                self._move(world, rng, speed_mult=0.7, seek_hotspot=True)
                outcome = "empty_patch"
                bonus_reward -= 0.04

        elif action == "rest":
            self.status = "resting"
            self.vx = 0.0
            self.vy = 0.0
            shelter = self.observations.get("shelter", 0.0)
            flux = self.observations.get("energy_flux", 0.0)
            gain = 0.018 * (0.7 + 0.6 * self.genetics.energy_efficiency) + shelter * 0.012 + flux
            self.energy = _clamp(self.energy + gain)
            if self.hunger < 0.65:
                self.health = _clamp(self.health + 0.008 + shelter * 0.006)
            outcome = "rested"

        elif action == "communicate":
            self.status = "active"
            peers = [p.id for p in nearby[:5]]
            topic = "hazard_warning" if self.observations.get("hazard_level", 0.0) > 0.01 else (
                "resource_beacon" if sum(self.observations.get("local_resources", {}).values()) > 1.2 else "knowledge_share"
            )
            payload = {
                "x": round(self.x, 1),
                "y": round(self.y, 1),
                "biome": self.observations.get("biome"),
                "best_resource": self.observations.get("best_resource"),
            }
            comm.send_message(
                tick=world.tick,
                sender_id=self.id,
                receiver_ids=peers,
                topic=topic,
                payload=payload,
                convention_token=self.signal_tokens.get(topic, "sig_0"),
            )
            # Social learning from best nearby peer
            if nearby:
                best_peer = max(nearby, key=lambda o: o.knowledge_score)
                if best_peer.knowledge_score > self.knowledge_score:
                    self.learning.imitate_from(best_peer.learning, blend=imitation_blend)
            self.energy = _clamp(self.energy - 0.003)
            bonus_reward += 0.05
            outcome = f"communicated_{topic}"

        elif action == "cooperate":
            self.status = "cooperating"
            if nearby:
                partner = max(nearby, key=lambda o: o.genetics.cooperation_tendency)
                coop_synergy = 0.5 * (self.genetics.cooperation_tendency + partner.genetics.cooperation_tendency)
                pressure_mult = 1.8 if world.selection_pressure == "high_cooperation_yield" else 1.0
                # Cooperative resource harvest & mutual energy/knowledge gain
                res_kind = self.observations.get("best_resource", "biomass")
                harvested = world.harvest_resource(self.x, self.y, res_kind, 0.25 * (0.6 + coop_synergy) * pressure_mult)
                share = harvested * 0.55
                self.energy = _clamp(self.energy + share * 0.35 + 0.015 * coop_synergy * pressure_mult)
                partner.energy = _clamp(partner.energy + share * 0.35 + 0.012 * coop_synergy * pressure_mult)
                self.hunger = _clamp(self.hunger - share * 0.45)
                partner.hunger = _clamp(partner.hunger - share * 0.35)
                self.learning.imitate_from(partner.learning, blend=imitation_blend)
                comm.record_cooperation(world.tick, self.id, partner.id, f"coop_{res_kind}")
                self.cooperation_count += 1
                bonus_reward += 0.10 * coop_synergy * pressure_mult
                outcome = "cooperated"
            else:
                outcome = "no_partner"

        elif action == "experiment":
            self.status = "experimenting"
            self.experiment_count += 1
            # Experimentation costs energy; risky environments or higher analytical bias affect outcome
            innov = self.genetics.problem_solving_strategy.get("innovation_rate", 0.3)
            analyt = self.genetics.problem_solving_strategy.get("analytical_bias", 0.5)
            self.energy = _clamp(self.energy - 0.008)
            success_prob = 0.12 + 0.25 * analyt + 0.18 * innov + min(0.2, self.knowledge_score * 0.02)
            if float(rng.random()) < success_prob:
                strat_name = f"heuristic_{self.observations.get('biome', 'field')}_{self.experiment_count % 5}"
                if strat_name not in self.learning.knowledge_base["discovered_strategies"]:
                    self.learning.knowledge_base["discovered_strategies"].append(strat_name)
                    self.learning.knowledge_base["discovered_strategies"] = self.learning.knowledge_base["discovered_strategies"][-8:]
                self.energy = _clamp(self.energy + 0.025)
                bonus_reward += 0.18
                outcome = "experiment_success"
            else:
                outcome = "experiment_inconclusive"

        elif action == "reproduce":
            self.status = "reproducing"
            if nearby:
                # Choose fittest nearby compatible partner
                partner = max(nearby, key=lambda o: o.energy + 0.2 * o.health)
                repro_partner_id = partner.id
            outcome = "reproduce_attempted"

        # 4. Apply basal metabolism, ambient flux, hazards & environmental conditions
        self._apply_metabolism(world)

        # 5. Compute genuine RL reward and update memory/Q-table
        energy_delta = self.energy - energy_before
        health_delta = self.health - health_before
        hunger_delta = hunger_before - self.hunger  # positive if less hungry
        reward = (energy_delta * 1.6) + (health_delta * 2.2) + (hunger_delta * 1.1) + bonus_reward
        next_ctx = self.observe(world, nearby)

        self.learning.update(
            tick=world.tick,
            context=ctx,
            action=action,
            reward=reward,
            next_context=next_ctx,
            learning_rate=self.genetics.learning_rate,
            x=self.x,
            y=self.y,
            outcome=outcome,
        )
        self._last_context = ctx
        self._last_action = action

        # 6. Check mortality
        self._check_death(world)

        return action, repro_partner_id

    def _move(self, world: World, rng: np.random.Generator, speed_mult: float = 1.0, seek_hotspot: bool = False) -> None:
        turn_sigma = 0.35 + 0.9 * self.genetics.turn_rate
        target_heading = self.heading + float(rng.normal(0.0, turn_sigma))

        # Seek known resource hotspot or local gradient if searching
        if seek_hotspot:
            spots = self.learning.knowledge_base.get("successful_resource_spots", [])
            if spots:
                spot = spots[-1]
                dx = spot["x"] - self.x
                dy = spot["y"] - self.y
                if dx * dx + dy * dy > 4.0:
                    target_heading = math.atan2(dy, dx) + float(rng.normal(0.0, 0.25))

        self.heading = target_heading
        spd = self.genetics.effective_speed() * speed_mult
        # Slow slightly on steep terrain or storms
        if world.weather == "storm":
            spd *= 0.78
        nx = self.x + math.cos(self.heading) * spd
        ny = self.y + math.sin(self.heading) * spd
        rx, ry, hit = world.resolve_obstacles(nx, ny)
        if hit:
            self.heading += math.pi * 0.65
        self.vx = rx - self.x
        self.vy = ry - self.y
        self.x = rx
        self.y = ry
        self.z = world.elevation_at(self.x, self.y)

        # Movement cost scaled by efficiency
        move_cost = 0.0022 * spd * (1.15 - 0.35 * self.genetics.energy_efficiency)
        self.energy = _clamp(self.energy - move_cost)

    def _do_gather(self, world: World) -> Tuple[float, str]:
        local = world.local_resources(self.x, self.y)
        prefs = self.genetics.resource_preference
        best_res = max(RESOURCE_TYPES, key=lambda r: local.get(r, 0.0) * prefs.get(r, 0.25))
        want = 0.28 + 0.22 * self.genetics.energy_efficiency
        taken = world.harvest_resource(self.x, self.y, best_res, want)
        if taken <= 0.0:
            return 0.0, best_res

        if best_res == "biomass":
            self.hunger = _clamp(self.hunger - taken * 0.65)
            self.energy = _clamp(self.energy + taken * 0.35)
        elif best_res == "water":
            self.hunger = _clamp(self.hunger - taken * 0.25)
            self.energy = _clamp(self.energy + taken * 0.18)
            self.health = _clamp(self.health + taken * 0.06)
        elif best_res == "energy_crystal":
            self.energy = _clamp(self.energy + taken * 0.60)
        elif best_res == "mineral":
            self.health = _clamp(self.health + taken * 0.08)
            self.energy = _clamp(self.energy + taken * 0.12)
        return taken, best_res

    def _apply_metabolism(self, world: World) -> None:
        basal = self.genetics.basal_metabolic_cost()
        self.hunger = _clamp(self.hunger + 0.0045 + basal * 0.45)
        self.energy = _clamp(self.energy - basal + world.energy_flux_at(self.x, self.y) * 0.4)

        # Temperature stress mitigated by shelter
        temp = world.temperature_at(self.x, self.y)
        shelter = world.shelter_at(self.x, self.y)
        if temp < 0.18 or temp > 0.86:
            stress = 0.006 * (1.0 - shelter) * (1.1 - 0.3 * self.genetics.energy_efficiency)
            self.energy = _clamp(self.energy - stress)

        # Hazard damage (risk preference increases exposure/reward trade-off)
        hz_dmg = world.hazard_damage_at(self.x, self.y)
        if hz_dmg > 0.0:
            exposure = 0.7 + 0.6 * self.genetics.risk_preference
            self.health = _clamp(self.health - hz_dmg * exposure * (1.0 - shelter * 0.5))

        if self.hunger > 0.92:
            self.health = _clamp(self.health - 0.012)
        if self.energy < 0.08:
            self.health = _clamp(self.health - 0.010)
        if self.age > 950:
            # Senescence pressure
            self.health = _clamp(self.health - 0.004)

    def _check_death(self, world: World) -> None:
        if self.health <= 0.01:
            self.status = "deceased"
            self.death_tick = world.tick
            if self.hunger > 0.9:
                self.death_cause = "starvation"
            elif world.hazard_damage_at(self.x, self.y) > 0.005:
                self.death_cause = "hazard"
            elif self.age > 950:
                self.death_cause = "senescence"
            else:
                self.death_cause = "exhaustion"

    def to_compact_frame(self) -> List[Any]:
        """Minimal array representation for high-frequency 1,000+ WebSocket streaming."""
        return [
            self.id,
            round(self.x, 2),
            round(self.y, 2),
            round(self.z, 2),
            round(self.heading, 2),
            self.generation,
            round(self.energy, 2),
            round(self.health, 2),
            self.status,
            self.genetics.dominant_trait(),
            self.lineage_id,
        ]

    def to_summary(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "generation": self.generation,
            "parent_ids": self.parent_ids,
            "birth_timestamp": self.birth_timestamp,
            "birth_tick": self.birth_tick,
            "age": self.age,
            "status": self.status,
            "lineage_id": self.lineage_id,
            "x": round(self.x, 3),
            "y": round(self.y, 3),
            "z": round(self.z, 3),
            "heading": round(self.heading, 3),
            "energy": round(self.energy, 3),
            "health": round(self.health, 3),
            "hunger": round(self.hunger, 3),
            "knowledge_score": self.knowledge_score,
            "memory_count": len(self.learning.memories),
            "current_objective": self.current_objective,
            "dominant_trait": self.genetics.dominant_trait(),
            "fitness_estimate": self.fitness_estimate(),
            "npc_name": self.cognitive.npc_name,
            "role": self.cognitive.role,
            "mood": self.cognitive.mood,
            "credits": self.cognitive.credits,
            "autonomy_score": self.cognitive.autonomy_score,
        }

    def to_detail(self, comm: Optional[CommunicationNetwork] = None) -> Dict[str, Any]:
        base = self.to_summary()
        q_summary = {}
        for ctx, acts in list(self.learning.q_table.items())[:8]:
            q_summary[ctx] = {k: round(v, 3) for k, v in acts.items()}
        base.update(
            {
                "genetics": self.genetics.to_dict(),
                "observations": self.observations,
                "recent_memories": [m.to_dict() for m in list(self.learning.memories)[-15:]],
                "learned_q_summary": q_summary,
                "social_connections": comm.connections_for(self.id) if comm else [],
                "offspring_count": self.offspring_count,
                "tasks_solved": self.tasks_solved,
                "cooperation_count": self.cooperation_count,
                "experiment_count": self.experiment_count,
                "resources_gathered": round(self.resources_gathered, 2),
                "knowledge_base": self.learning.knowledge_base,
                "neural_policy_entropy": round(self.cognitive.last_policy_entropy, 4),
                "trust_scores": dict(self.cognitive.trust_scores),
            }
        )
        return base
