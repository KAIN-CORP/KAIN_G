"""Decoupled Numba-vectorized SimulationEngine for PROJECT EVOLIFE."""
from __future__ import annotations

import json
import threading
import time
import uuid
from collections import Counter, deque
from typing import Any, Deque, Dict, List, Optional
import numpy as np

from backend.config import AppConfig, load_config
from backend.db.base import BaseEvolifeRepository
from backend.db.factory import create_repository
from backend.engine.batch_kernel import (
    BatchPopulationBuffers,
    STATUS_LABELS,
    _batch_step_kernel,
    _build_spatial_csr,
)
from backend.engine.communication import CommunicationNetwork, MESSAGE_TOPICS, StructuredMessage
from backend.engine.evolution import EvolutionEngine, GenealogyEvent
from backend.engine.genetics import Genome, compute_genetic_diversity
from backend.engine.learning import BEHAVIOURS, LearningModule
from backend.engine.organism import Organism
from backend.engine.spatial import SpatialHashGrid
from backend.engine.world import RESOURCE_TYPES, World
from backend.lab.tasks import VirtualLab
from backend.lab.terminal_sandbox import TerminalSandbox

PRESSURE_TO_CODE = {
    "standard": 0,
    "resource_scarcity": 1,
    "harsh_climate": 2,
    "high_cooperation_yield": 3,
    "exploration_bounty": 4,
}


class SimulationEngine:
    """
    Independent artificial-life simulation orchestrator.
    Uses a Numba-compiled Structure-of-Arrays (SoA) batch kernel for kinematics,
    metabolism, spatial hashing, and contextual Q-learning to sustain 30+ TPS at N=1,000-5,000+.
    """

    def __init__(
        self,
        config: Optional[AppConfig] = None,
        repo: Optional[BaseEvolifeRepository] = None,
        auto_recover: bool = True,
    ):
        self.config = config or load_config()
        self.repo: BaseEvolifeRepository = repo or create_repository(self.config)
        self.lock = threading.RLock()

        self.run_id: str = f"run_{uuid.uuid4().hex[:8]}"
        self.seed: int = self.config.simulation.seed
        self.rng: np.random.Generator = np.random.default_rng(self.seed)
        self.tps: float = float(self.config.simulation.default_tps)
        self.running: bool = False
        self.started_at: float = time.time()
        self.last_tick_duration_ms: float = 0.0
        self.avg_tick_duration_ms: float = 0.0

        self.sandbox = TerminalSandbox(security=self.config.security)
        self.lab = VirtualLab(sandbox=self.sandbox)
        self.comm = CommunicationNetwork()

        self.world: World
        self.spatial: SpatialHashGrid
        self.evolution: EvolutionEngine
        self.organisms: List[Organism] = []
        self.organism_by_id: Dict[str, Organism] = {}
        self.org_index_by_id: Dict[str, int] = {}
        self.buffers = BatchPopulationBuffers(initial_capacity=max(1280, self.config.simulation.initial_population + 256))
        self.tick_metrics: Deque[Dict[str, Any]] = deque(maxlen=400)

        # Cached static world geometry arrays for fast Numba kernel invocation
        self._energy_arr = np.zeros((0, 5), dtype=np.float64)
        self._obstacle_arr = np.zeros((0, 3), dtype=np.float64)
        self._habitat_arr = np.zeros((0, 4), dtype=np.float64)
        self._res_stack = np.zeros((4, self.config.simulation.grid_resolution, self.config.simulation.grid_resolution), dtype=np.float64)
        self._spatial_stats: Dict[str, Any] = {"occupied_cells": 0, "total_cells": 0, "avg_per_occupied_cell": 0.0}
        self.npc_chatter: Deque[Dict[str, Any]] = deque(maxlen=40)
        self._cognitive_cursor: int = 0

        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None

        recovered = False
        if auto_recover:
            recovered = self.recover_from_latest_checkpoint()
        if not recovered:
            self.reset(seed=self.seed, initial_population=self.config.simulation.initial_population)

    def _cache_world_arrays(self) -> None:
        if self.world.energy_sources:
            self._energy_arr = np.array(
                [[s.x, s.y, s.radius, s.output, 1.0 if s.kind == "solar_nexus" else 0.0] for s in self.world.energy_sources],
                dtype=np.float64,
            )
        else:
            self._energy_arr = np.zeros((0, 5), dtype=np.float64)

        if self.world.obstacles:
            self._obstacle_arr = np.array(
                [[o.x, o.y, o.radius] for o in self.world.obstacles],
                dtype=np.float64,
            )
        else:
            self._obstacle_arr = np.zeros((0, 3), dtype=np.float64)

        if self.world.habitats:
            self._habitat_arr = np.array(
                [[h.x, h.y, h.radius, h.shelter_bonus] for h in self.world.habitats],
                dtype=np.float64,
            )
        else:
            self._habitat_arr = np.zeros((0, 4), dtype=np.float64)

    def reset(self, seed: Optional[int] = None, initial_population: Optional[int] = None) -> None:
        with self.lock:
            self.run_id = f"run_{uuid.uuid4().hex[:8]}"
            self.seed = int(seed if seed is not None else self.config.simulation.seed)
            self.rng = np.random.default_rng(self.seed)
            pop_n = int(initial_population if initial_population is not None else self.config.simulation.initial_population)

            sp = self.config.simulation
            self.world = World(
                width=sp.world_width,
                height=sp.world_height,
                grid_res=sp.grid_resolution,
                seed=self.seed,
                ticks_per_day=sp.ticks_per_day,
                days_per_season=sp.days_per_season,
                env_params=self.config.environment,
            )
            self._cache_world_arrays()
            self.spatial = SpatialHashGrid(sp.world_width, sp.world_height, sp.spatial_cell_size)
            self.evolution = EvolutionEngine(self.config.genetics, self.config.learning)
            self.comm = CommunicationNetwork()
            self.lab = VirtualLab(sandbox=self.sandbox)

            self.organisms = []
            self.organism_by_id = {}
            self.org_index_by_id = {}
            self.tick_metrics.clear()

            for idx in range(pop_n):
                ox = float(self.rng.uniform(3.0, self.world.width - 3.0))
                oy = float(self.rng.uniform(3.0, self.world.height - 3.0))
                ox, oy, _ = self.world.resolve_obstacles(ox, oy)
                oz = self.world.elevation_at(ox, oy)
                genome = Genome.random(self.rng)
                org = Organism(
                    genome=genome,
                    x=ox,
                    y=oy,
                    z=oz,
                    generation=0,
                    parent_ids=[],
                    birth_tick=0,
                    lineage_id=f"lin_{idx % 24:02d}",
                    organism_id=f"org_{idx:05d}",
                    learning_params=self.config.learning,
                )
                org.heading = float(self.rng.uniform(0.0, 2.0 * np.pi))
                org.energy = float(self.rng.uniform(0.58, 0.90))
                org.hunger = float(self.rng.uniform(0.10, 0.40))
                org.observe(self.world, [])
                self.organisms.append(org)
                self.organism_by_id[org.id] = org
                self.org_index_by_id[org.id] = idx

            self.buffers.load_from_organisms(self.organisms)
            self._refresh_spatial_stats(pop_n)
            self.evolution.update_generational_stats(self.organisms, 0)
            self._record_tick_metric(pop_n, 0, 0)
            self.save_checkpoint()

    def start_background(self) -> None:
        with self.lock:
            if self._thread is not None and self._thread.is_alive():
                self.running = True
                return
            self._stop_event.clear()
            self.running = True
            self._thread = threading.Thread(target=self._run_loop, daemon=True, name="evolife-sim-loop")
            self._thread.start()

    def pause(self) -> None:
        with self.lock:
            self.running = False

    def resume(self) -> None:
        with self.lock:
            if self._thread is None or not self._thread.is_alive():
                self.start_background()
            else:
                self.running = True

    def stop_thread(self) -> None:
        self.running = False
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)

    def set_speed(self, tps: float) -> None:
        with self.lock:
            self.tps = max(0.25, min(200.0, float(tps)))

    def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            if not self.running or self.config.security.emergency_stop:
                time.sleep(0.05)
                continue
            t0 = time.perf_counter()
            self.step_ticks(1)
            elapsed = time.perf_counter() - t0
            target_dt = 1.0 / max(0.25, self.tps)
            sleep_dt = target_dt - elapsed
            if sleep_dt > 0.001:
                time.sleep(sleep_dt)

    def step_ticks(self, n: int = 1) -> Dict[str, Any]:
        summary = {}
        with self.lock:
            for _ in range(n):
                summary = self._single_tick()
            self.buffers.sync_scalars_to_organisms(self.organisms)
        return summary

    def sync_all_organisms(self, include_learning: bool = False) -> None:
        with self.lock:
            self.buffers.sync_scalars_to_organisms(self.organisms)
            if include_learning:
                for i, o in enumerate(self.organisms[: self.buffers.count]):
                    self.buffers.sync_learning_to_organism(i, o)

    def sync_organism_detail(self, organism_id: str) -> Optional[Organism]:
        with self.lock:
            org = self.organism_by_id.get(organism_id)
            if not org:
                return None
            idx = self.org_index_by_id.get(organism_id)
            if idx is not None and idx < self.buffers.count:
                self.buffers.sync_learning_to_organism(idx, org)
                org.observe(self.world, [])
            return org

    def _refresh_spatial_stats(self, alive_count: int) -> None:
        offsets, _ = _build_spatial_csr(
            self.buffers.count,
            self.buffers.x,
            self.buffers.y,
            self.buffers.alive,
            self.spatial.cell_size,
            self.spatial.cols,
            self.spatial.rows,
        )
        self._update_spatial_stats(offsets, alive_count)

    def _update_spatial_stats(self, offsets: np.ndarray, alive_count: int) -> None:
        cell_counts = np.diff(offsets)
        occupied = int(np.count_nonzero(cell_counts))
        total_cells = self.spatial.cols * self.spatial.rows
        self._spatial_stats = {
            "occupied_cells": occupied,
            "total_cells": total_cells,
            "avg_per_occupied_cell": round(float(alive_count / max(1, occupied)), 2) if alive_count > 0 else 0.0,
        }

    def _single_tick(self) -> Dict[str, Any]:
        t0 = time.perf_counter()
        self.world.advance_tick()
        n = self.buffers.count
        sp = self.config.simulation
        gp = self.config.genetics
        lp = self.config.learning

        # Build spatial CSR grid in compiled Numba
        offsets, indices = _build_spatial_csr(
            n,
            self.buffers.x,
            self.buffers.y,
            self.buffers.alive,
            self.spatial.cell_size,
            self.spatial.cols,
            self.spatial.rows,
        )

        # Reuse preallocated (4, G, G) float64 resource buffer
        for r_i, r_name in enumerate(RESOURCE_TYPES):
            self._res_stack[r_i] = self.world.resources[r_name]
        res_stack = self._res_stack

        if self.world.hazards:
            hz_arr = np.array(
                [[hz.x, hz.y, hz.radius, hz.severity] for hz in self.world.hazards],
                dtype=np.float64,
            )
        else:
            hz_arr = np.zeros((0, 4), dtype=np.float64)

        season_mod = {"spring": 0.0, "summer": 0.14, "autumn": -0.02, "winter": -0.18}[self.world.season]
        weather_mod = {
            "clear": 0.0, "rain": -0.06, "storm": -0.10,
            "drought": 0.12, "heatwave": 0.22, "cold_snap": -0.24,
        }.get(self.world.weather, 0.0)

        rand_eps = self.rng.random(n)
        rand_act = self.rng.random(n)
        rand_turn = self.rng.normal(0.0, 1.0, size=n)
        rand_exp = self.rng.random(n)

        deaths_count, repro_count, coop_count, comm_count, exp_count = _batch_step_kernel(
            n,
            self.world.tick,
            self.world.width,
            self.world.height,
            self.world.grid_res,
            self.world.cell_w,
            self.world.cell_h,
            self.spatial.cell_size,
            self.spatial.cols,
            self.spatial.rows,
            self.world.is_night,
            self.world.sunlight_intensity,
            season_mod,
            weather_mod,
            self.world.weather == "storm",
            PRESSURE_TO_CODE.get(self.world.selection_pressure, 0),
            sp.carrying_capacity,
            sp.max_population,
            gp.reproduction_min_age,
            gp.reproduction_cooldown,
            gp.reproduction_energy_threshold,
            lp.discount_factor,
            lp.exploration_epsilon_base,
            lp.imitation_blend,
            self.world.elevation,
            self.world.temperature,
            res_stack,
            self._energy_arr,
            self._obstacle_arr,
            self._habitat_arr,
            hz_arr,
            self.buffers.alive,
            self.buffers.age,
            self.buffers.status_idx,
            self.buffers.obj_idx,
            self.buffers.x,
            self.buffers.y,
            self.buffers.z,
            self.buffers.vx,
            self.buffers.vy,
            self.buffers.heading,
            self.buffers.energy,
            self.buffers.health,
            self.buffers.hunger,
            self.buffers.last_repro_tick,
            self.buffers.death_tick,
            self.buffers.death_cause_idx,
            self.buffers.resources_gathered,
            self.buffers.cooperation_count,
            self.buffers.experiment_count,
            self.buffers.tasks_solved,
            self.buffers.knowledge_score,
            self.buffers.g_explore,
            self.buffers.g_speed,
            self.buffers.g_turn,
            self.buffers.g_vision,
            self.buffers.g_learn_rate,
            self.buffers.g_comm,
            self.buffers.g_coop,
            self.buffers.g_risk,
            self.buffers.g_effic,
            self.buffers.g_basal_cost,
            self.buffers.g_eff_speed,
            self.buffers.g_eff_vision,
            self.buffers.g_res_pref,
            self.buffers.g_innov,
            self.buffers.g_analyt,
            self.buffers.q_table,
            self.buffers.ctx_max_q,
            self.buffers.q_strength_sum,
            self.buffers.total_updates,
            self.buffers.cum_reward,
            self.buffers.recent_rew_ring,
            self.buffers.recent_rew_ptr,
            self.buffers.mem_ring,
            self.buffers.mem_outcome,
            self.buffers.mem_ptr,
            self.buffers.mem_count,
            self.buffers.mem_cap,
            self.buffers.spot_xy,
            self.buffers.spot_count,
            self.buffers.strat_count,
            rand_eps,
            rand_act,
            rand_turn,
            rand_exp,
            offsets,
            indices,
            self.buffers.out_repro_a,
            self.buffers.out_repro_b,
            self.buffers.out_coop_a,
            self.buffers.out_coop_b,
            self.buffers.out_comm_sender,
            self.buffers.out_comm_peer,
            self.buffers.out_comm_topic,
            self.buffers.out_exp_org,
        )

        # Write harvested resources back to world grids
        for r_i, r_name in enumerate(RESOURCE_TYPES):
            self.world.resources[r_name] = res_stack[r_i].astype(np.float32)

        self.evolution.total_deaths += int(deaths_count)
        alive_now = int(np.count_nonzero(self.buffers.alive[:n]))
        self._update_spatial_stats(offsets, alive_now)

        # Process sampled communication events into CommunicationNetwork
        for ci in range(min(comm_count, 10)):
            s_idx = int(self.buffers.out_comm_sender[ci])
            p_idx = int(self.buffers.out_comm_peer[ci])
            t_idx = int(self.buffers.out_comm_topic[ci])
            sender = self.organisms[s_idx]
            topic = MESSAGE_TOPICS[t_idx % len(MESSAGE_TOPICS)]
            peer_ids: List[str] = []
            if 0 <= p_idx < n and p_idx != s_idx and self.buffers.alive[p_idx] == 1:
                peer_ids.append(self.organisms[p_idx].id)
            self.comm.send_message(
                tick=self.world.tick,
                sender_id=sender.id,
                receiver_ids=peer_ids,
                topic=topic,
                payload={"x": round(float(self.buffers.x[s_idx]), 1), "y": round(float(self.buffers.y[s_idx]), 1)},
                convention_token=sender.signal_tokens.get(topic, "sig_0"),
            )

        # Process sampled cooperation events
        for ki in range(min(coop_count, 12)):
            a_idx = int(self.buffers.out_coop_a[ki])
            b_idx = int(self.buffers.out_coop_b[ki])
            self.comm.record_cooperation(self.world.tick, self.organisms[a_idx].id, self.organisms[b_idx].id, "coop_forage")

        # Process autonomous Virtual Lab experiments across all catalog & user-created task types
        for ei in range(min(exp_count, 3)):
            if float(self.rng.random()) >= 0.14:
                continue
            org_idx = int(self.buffers.out_exp_org[ei])
            org = self.organisms[org_idx]
            # Gather collaborative peers from same lineage or nearby
            peers = [
                o for o in self.organisms[:n]
                if o.id != org.id and self.buffers.alive[self.org_index_by_id[o.id]] == 1
                and (o.lineage_id == org.lineage_id or abs(self.buffers.x[self.org_index_by_id[o.id]] - self.buffers.x[org_idx]) < 8.0)
            ][:3]
            group_ids = [org.id] + [p.id for p in peers]

            # Prefer user-created or diverse tasks alongside core tasks
            task = self.lab.pick_autonomous_task(self.rng)
            ttype = task["task_type"]
            if ttype == "resource_optimization":
                rec = self.lab.autonomous_organism_experiment(
                    organism_id=org.id,
                    analytical_bias=float(self.buffers.g_analyt[org_idx]),
                    innovation_rate=float(self.buffers.g_innov[org_idx]),
                    knowledge_score=float(self.buffers.knowledge_score[org_idx]),
                    tick=self.world.tick,
                    rng=self.rng,
                    task_id=task["task_id"],
                )
            elif ttype == "navigation_puzzle":
                rec = self.lab.autonomous_navigation_experiment(
                    lead_id=org.id,
                    lineage_id=org.lineage_id,
                    group_ids=group_ids,
                    analytical_bias=float(self.buffers.g_analyt[org_idx]),
                    exploration_tendency=float(self.buffers.g_explore[org_idx]),
                    tick=self.world.tick,
                    rng=self.rng,
                    task_id=task["task_id"],
                )
            elif ttype == "pattern_recognition":
                rec = self.lab.autonomous_pattern_experiment(
                    lead_id=org.id,
                    group_ids=group_ids,
                    analytical_bias=float(self.buffers.g_analyt[org_idx]),
                    innovation_rate=float(self.buffers.g_innov[org_idx]),
                    tick=self.world.tick,
                    rng=self.rng,
                    task_id=task["task_id"],
                )
            elif ttype == "math_logic":
                rec = self.lab.autonomous_math_experiment(
                    lead_id=org.id,
                    group_ids=group_ids,
                    analytical_bias=float(self.buffers.g_analyt[org_idx]),
                    innovation_rate=float(self.buffers.g_innov[org_idx]),
                    tick=self.world.tick,
                    rng=self.rng,
                    task_id=task["task_id"],
                )
            else:
                rec = self.lab.autonomous_programming_experiment(
                    lead_id=org.id,
                    lineage_id=org.lineage_id,
                    group_ids=group_ids,
                    analytical_bias=float(self.buffers.g_analyt[org_idx]),
                    innovation_rate=float(self.buffers.g_innov[org_idx]),
                    tick=self.world.tick,
                    rng=self.rng,
                    task_id=task["task_id"],
                )

            if rec and rec["verification_result"]:
                org.tasks_solved += 1
                self.buffers.tasks_solved[org_idx] += 1
                self.buffers.knowledge_score[org_idx] += 1.2
                org.learning.knowledge_base["task_solutions"][rec["task_id"]] = rec["proposed_solution"]
                self.lab.share_discovery_with_network(rec, org, peers, self.comm, self.world.tick)

        # Process reproduction requests
        births_this_tick = 0
        for ri in range(repro_count):
            if (alive_now + births_this_tick) >= sp.max_population:
                break
            a_idx = int(self.buffers.out_repro_a[ri])
            b_idx = int(self.buffers.out_repro_b[ri])
            parent_a = self.organisms[a_idx]
            parent_a.x = float(self.buffers.x[a_idx])
            parent_a.y = float(self.buffers.y[a_idx])
            parent_a.energy = float(self.buffers.energy[a_idx])
            parent_a.health = float(self.buffers.health[a_idx])
            parent_a.age = int(self.buffers.age[a_idx])

            partner: Optional[Organism] = None
            if 0 <= b_idx < n and b_idx != a_idx and self.buffers.alive[b_idx] == 1:
                dx = abs(self.buffers.x[b_idx] - self.buffers.x[a_idx])
                dy = abs(self.buffers.y[b_idx] - self.buffers.y[a_idx])
                if dx <= gp.sexual_reproduction_radius and dy <= gp.sexual_reproduction_radius:
                    partner = self.organisms[b_idx]
                    partner.x = float(self.buffers.x[b_idx])
                    partner.y = float(self.buffers.y[b_idx])
                    partner.energy = float(self.buffers.energy[b_idx])
                    partner.health = float(self.buffers.health[b_idx])
                    partner.age = int(self.buffers.age[b_idx])

            child = self.evolution.reproduce(parent_a, partner, self.world, self.rng)
            # Reflect parental energy & cooldown back into SoA buffers
            self.buffers.energy[a_idx] = parent_a.energy
            self.buffers.last_repro_tick[a_idx] = self.world.tick
            if partner is not None:
                self.buffers.energy[b_idx] = partner.energy
                self.buffers.last_repro_tick[b_idx] = self.world.tick

            self.organisms.append(child)
            self.organism_by_id[child.id] = child
            new_idx = self.buffers.append_organism(child)
            self.buffers.inherit_learning(a_idx, new_idx, retention=0.35)
            self.org_index_by_id[child.id] = new_idx
            births_this_tick += 1

        alive_after = alive_now + births_this_tick

        # Periodic pruning & stats update
        if self.world.tick % 25 == 0:
            if len(self.organisms) > sp.max_population + 800:
                self.buffers.sync_scalars_to_organisms(self.organisms)
                alive_list = [o for o in self.organisms if o.status != "deceased"]
                recent_dead = [o for o in self.organisms if o.status == "deceased"][-300:]
                self.organisms = alive_list + recent_dead
                self.organism_by_id = {o.id: o for o in self.organisms}
                self.org_index_by_id = {o.id: idx for idx, o in enumerate(self.organisms)}
                self.buffers.load_from_organisms(self.organisms)
                alive_rec = int(np.count_nonzero(self.buffers.alive[: self.buffers.count]))
                self._refresh_spatial_stats(alive_rec)

            active_ids = {self.organisms[i].id for i in range(self.buffers.count) if self.buffers.alive[i] == 1}
            self.comm.prune_stale(self.world.tick, active_ids)
            alive_idxs = np.where(self.buffers.alive[: self.buffers.count] == 1)[0]
            if len(alive_idxs) > 0:
                sample_step = max(1, len(alive_idxs) // 400)
                sampled_orgs = []
                for idx_np in alive_idxs[::sample_step]:
                    ii = int(idx_np)
                    oo = self.organisms[ii]
                    oo.energy = float(self.buffers.energy[ii])
                    oo.health = float(self.buffers.health[ii])
                    oo.age = int(self.buffers.age[ii])
                    sampled_orgs.append(oo)
                self.evolution.update_generational_stats(sampled_orgs, self.world.tick)

        if self.world.tick % 5 == 0:
            self._record_tick_metric(alive_after, births_this_tick, int(deaths_count))

        self._step_cognitive_and_city(n)

        if self.world.tick % sp.checkpoint_interval_ticks == 0:
            self.save_checkpoint()

        dt_ms = (time.perf_counter() - t0) * 1000.0
        self.last_tick_duration_ms = round(dt_ms, 2)
        self.avg_tick_duration_ms = round(0.9 * self.avg_tick_duration_ms + 0.1 * dt_ms, 2)

        return {
            "tick": self.world.tick,
            "alive": alive_after,
            "births": births_this_tick,
            "deaths": int(deaths_count),
            "tick_ms": self.last_tick_duration_ms,
        }

    def _step_cognitive_and_city(self, n: int) -> None:
        """Update rotating slice of NPC cognitive profiles, building economy, and PlayerAvatar proximity."""
        if n <= 0:
            return
        pa = self.world.city.player_avatar
        bx = self.buffers.x[:n]
        by = self.buffers.y[:n]
        balive = self.buffers.alive[:n]

        # Fast vectorized PlayerAvatar proximity check (radius 8.0)
        dx = bx - pa.x
        dy = by - pa.y
        near_mask = (balive == 1) & ((dx * dx + dy * dy) <= 64.0)
        near_idxs = np.where(near_mask)[0]
        pa.nearby_npc_ids = [self.organisms[int(idx)].id for idx in near_idxs[:12]]

        # Update rotating slice of up to 12 living NPCs for mood, civic credits, and neural plasticity
        sample_budget = min(12, n)
        for _ in range(sample_budget):
            idx = self._cognitive_cursor % n
            self._cognitive_cursor += 1
            if balive[idx] == 0:
                continue
            org = self.organisms[idx]
            tu = max(1, min(40, int(self.buffers.total_updates[idx])))
            recent_rew = float(np.sum(self.buffers.recent_rew_ring[idx]) / tu)
            org.cognitive.update_mood(
                energy=float(self.buffers.energy[idx]),
                hunger=float(self.buffers.hunger[idx]),
                recent_reward=recent_rew,
                nearby_allies=0,
            )
            ox = float(bx[idx])
            oy = float(by[idx])
            bldg = self.world.city.building_at(ox, oy, margin=2.0)
            if bldg is not None:
                if bldg.kind in ("bank", "market"):
                    org.cognitive.earn_credits(1.5)
                elif bldg.kind == "cafe":
                    self.buffers.energy[idx] = min(1.0, float(self.buffers.energy[idx]) + 0.02)
                    org.cognitive.earn_credits(0.5)
                elif bldg.kind == "academy":
                    self.buffers.knowledge_score[idx] += 0.02
                if float(self.rng.random()) < 0.08:
                    self.npc_chatter.append(
                        {
                            "tick": self.world.tick,
                            "npc_id": org.id,
                            "npc_name": org.cognitive.npc_name,
                            "role": org.cognitive.role,
                            "text": f"Working near {bldg.name} ({bldg.kind}) · {org.cognitive.credits:.1f} cr",
                        }
                    )

            # Lightweight lifetime TD plasticity on the 16-dim feature vector
            features = np.array(
                [
                    float(self.buffers.hunger[idx]),
                    float(self.buffers.energy[idx]),
                    float(self.buffers.health[idx]),
                    float(self.buffers.knowledge_score[idx]) * 0.1,
                    ox / max(1.0, self.world.width),
                    oy / max(1.0, self.world.height),
                    1.0 if self.world.is_night else 0.0,
                    1.0 if bldg is not None else 0.0,
                    org.genetics.exploration_tendency,
                    org.genetics.cooperation_tendency,
                    org.genetics.risk_preference,
                    org.genetics.energy_efficiency,
                    min(1.0, org.cognitive.credits / 200.0),
                    1.0 if org.cognitive.mood == "inspired" else 0.0,
                    1.0 if org.cognitive.mood == "stressed" else 0.0,
                    1.0 if len(pa.nearby_npc_ids) > 0 else 0.0,
                ],
                dtype=np.float64,
            )
            act_idx = int(self.buffers.obj_idx[idx]) % 10
            org.cognitive.policy.adapt_weights(features, act_idx, recent_rew, lr=0.015 * org.genetics.learning_rate)
            probs = org.cognitive.policy.action_probabilities(features)
            org.cognitive.last_policy_entropy = org.cognitive.policy.compute_entropy(probs)
            org.cognitive.tasks_solved = int(self.buffers.tasks_solved[idx])
            org.cognitive.refresh_autonomy_score()

    def move_player(self, dx: float, dy: float, mode: Optional[str] = None) -> Dict[str, Any]:
        with self.lock:
            pa = self.world.city.player_avatar
            if mode in ("observer", "avatar"):
                pa.mode = mode
            pa.move(dx, dy, self.world.city)
            pa.z = self.world.elevation_at(pa.x, pa.y)
            n = self.buffers.count
            if n > 0:
                dxs = self.buffers.x[:n] - pa.x
                dys = self.buffers.y[:n] - pa.y
                near_mask = (self.buffers.alive[:n] == 1) & ((dxs * dxs + dys * dys) <= 64.0)
                pa.nearby_npc_ids = [self.organisms[int(i)].id for i in np.where(near_mask)[0][:12]]
            return pa.snapshot()

    def talk_to_organism(self, organism_id: str, message: str) -> Optional[Dict[str, Any]]:
        from backend.agents.llm_client import call_llm_chat, llm_is_configured
        from backend.engine.cognitive import generate_npc_dialogue

        with self.lock:
            org = self.sync_organism_detail(organism_id)
            if not org:
                return None
            org.cognitive.adjust_trust("player", 0.06)
            org.cognitive.add_memory(f"Talked with player: '{message[:50]}'", tick=self.world.tick, reward=0.2)
            npc_state = {
                "npc_name": org.cognitive.npc_name,
                "role": org.cognitive.role,
                "mood": org.cognitive.mood,
                "credits": org.cognitive.credits,
                "recent_memories": org.cognitive.recent_memories,
                "trust_scores": org.cognitive.trust_scores,
                "autonomy_score": org.cognitive.autonomy_score,
            }

        def _llm_fn(sys_p: str, usr_p: str) -> Optional[str]:
            if not llm_is_configured():
                return None
            res = call_llm_chat(sys_p, usr_p, max_tokens=110, temperature=0.5, timeout=5.0)
            return res["text"] if res else None

        reply = generate_npc_dialogue(npc_state, message, optional_llm_fn=_llm_fn)
        with self.lock:
            self.npc_chatter.append(
                {
                    "tick": self.world.tick,
                    "npc_id": org.id,
                    "npc_name": org.cognitive.npc_name,
                    "role": org.cognitive.role,
                    "text": reply[:140],
                }
            )
        return {
            "organism_id": org.id,
            "npc_name": org.cognitive.npc_name,
            "role": org.cognitive.role,
            "mood": org.cognitive.mood,
            "credits": org.cognitive.credits,
            "autonomy_score": org.cognitive.autonomy_score,
            "reply": reply,
        }

    def interact_player(self, action: str = "talk", message: Optional[str] = None) -> Dict[str, Any]:
        with self.lock:
            pa = self.world.city.player_avatar
            n = self.buffers.count
            best_id: Optional[str] = None
            best_d2 = 100.0
            for i in range(n):
                if self.buffers.alive[i] == 0:
                    continue
                dx = float(self.buffers.x[i]) - pa.x
                dy = float(self.buffers.y[i]) - pa.y
                d2 = dx * dx + dy * dy
                if d2 <= best_d2:
                    best_d2 = d2
                    best_id = self.organisms[i].id
            if not best_id:
                return {"interacted": False, "reason": "No living NPC within interaction range (10 units).", "player_avatar": pa.snapshot()}
            org = self.organism_by_id[best_id]
            if action == "gift" and pa.credits >= 5.0:
                pa.credits -= 5.0
                org.cognitive.earn_credits(5.0)
                org.cognitive.adjust_trust("player", 0.15)
            pa.last_interaction = f"{action} -> {org.cognitive.npc_name} ({best_id})"

        talk_res = self.talk_to_organism(best_id, message or f"Hey {org.cognitive.npc_name}, how's Free City today?")
        return {
            "interacted": True,
            "npc_id": best_id,
            **(talk_res or {}),
            "player_avatar": self.world.city.player_avatar.snapshot(),
        }

    def _record_tick_metric(self, pop: int, births: int, deaths: int) -> None:
        n = self.buffers.count
        alive_idxs = np.where(self.buffers.alive[:n] == 1)[0]
        if len(alive_idxs) > 0:
            sample = [self.organisms[int(i)].genetics for i in alive_idxs[:300]]
            div = compute_genetic_diversity(sample)
            avg_know = float(np.mean(self.buffers.knowledge_score[alive_idxs]))
            # Mean recent reward over last min(total_updates, 40)
            tu = np.maximum(1, np.minimum(40, self.buffers.total_updates[alive_idxs]))
            rew_sums = np.sum(self.buffers.recent_rew_ring[alive_idxs], axis=1)
            avg_rew = float(np.mean(rew_sums / tu))
        else:
            div = {"diversity_index": 0.0}
            avg_know = 0.0
            avg_rew = 0.0

        self.tick_metrics.append(
            {
                "tick": self.world.tick,
                "population": pop,
                "births": births,
                "deaths": deaths,
                "diversity_index": div["diversity_index"],
                "avg_knowledge": round(avg_know, 3),
                "avg_reward": round(avg_rew, 4),
                "total_biomass": round(float(self.world.resources["biomass"].sum()), 1),
            }
        )

    def save_checkpoint(self) -> int:
        with self.lock:
            self.sync_all_organisms(include_learning=True)
            world_state = {
                "tick": self.world.tick,
                "day": self.world.day,
                "season_index": self.world.season_index,
                "season": self.world.season,
                "weather": self.world.weather,
                "selection_pressure": self.world.selection_pressure,
                "seed": self.seed,
                "resources": {r: self.world.resources[r].tolist() for r in RESOURCE_TYPES},
                "hazards": [
                    {
                        "id": hz.id,
                        "kind": hz.kind,
                        "x": hz.x,
                        "y": hz.y,
                        "radius": hz.radius,
                        "severity": hz.severity,
                        "start_tick": hz.start_tick,
                        "duration": hz.duration,
                    }
                    for hz in self.world.hazards
                ],
            }
            sim_meta = {
                "alive_count": sum(1 for o in self.organisms if o.status != "deceased"),
                "max_generation": self.evolution.max_generation_reached,
                "total_births": self.evolution.total_births,
                "total_deaths": self.evolution.total_deaths,
                "tps": self.tps,
                "lab_nav_progress": self.lab.lineage_nav_progress,
                "lab_cell_penalties": {
                    lin: {f"{k[0]},{k[1]}": v for k, v in pmap.items()}
                    for lin, pmap in self.lab.lineage_cell_penalties.items()
                },
            }
            org_rows = [
                {
                    "id": o.id,
                    "generation": o.generation,
                    "parent_ids": o.parent_ids,
                    "birth_timestamp": o.birth_timestamp,
                    "birth_tick": o.birth_tick,
                    "age": o.age,
                    "status": o.status,
                    "lineage_id": o.lineage_id,
                    "x": o.x,
                    "y": o.y,
                    "z": o.z,
                    "heading": o.heading,
                    "energy": o.energy,
                    "health": o.health,
                    "hunger": o.hunger,
                    "genetics": o.genetics.to_dict(),
                    "learning": o.learning.to_dict(),
                    "metrics": {
                        "last_reproduction_tick": o.last_reproduction_tick,
                        "offspring_count": o.offspring_count,
                        "tasks_solved": o.tasks_solved,
                        "cooperation_count": o.cooperation_count,
                        "experiment_count": o.experiment_count,
                        "resources_gathered": o.resources_gathered,
                        "current_objective": o.current_objective,
                        "death_tick": o.death_tick,
                        "death_cause": o.death_cause,
                    },
                }
                for o in self.organisms
            ]
            comm_snap = self.comm.network_snapshot(max_edges=400)
            cp_id = self.repo.save_checkpoint(
                run_id=self.run_id,
                world_state=world_state,
                sim_meta=sim_meta,
                organisms_rows=org_rows,
                genealogy_events=[g.to_dict() for g in self.evolution.genealogy[-500:]],
                social_edges=comm_snap["edges"],
                messages=[m.to_dict() for m in list(self.comm.message_log)[-200:]],
                discoveries=self.lab.discoveries,
                generation_stats=self.evolution.generation_history,
                tick_metrics=list(self.tick_metrics),
                lab_tasks=self.lab.tasks,
            )
            self.repo.prune_checkpoints(self.config.simulation.max_checkpoints_retained)
            return cp_id

    def recover_from_latest_checkpoint(self, checkpoint_id: Optional[int] = None) -> bool:
        data = self.repo.load_latest_checkpoint(checkpoint_id)
        if not data:
            return False
        with self.lock:
            ws = data["world_state"]
            meta = data["sim_meta"]
            sp = self.config.simulation
            self.run_id = data["checkpoint"]["run_id"]
            self.seed = int(ws.get("seed", sp.seed))
            self.rng = np.random.default_rng(self.seed + int(ws["tick"]) + 1)

            self.world = World(
                width=sp.world_width,
                height=sp.world_height,
                grid_res=sp.grid_resolution,
                seed=self.seed,
                ticks_per_day=sp.ticks_per_day,
                days_per_season=sp.days_per_season,
                env_params=self.config.environment,
            )
            self.world.tick = int(ws["tick"])
            self.world.day = int(ws["day"])
            self.world.season_index = int(ws["season_index"])
            self.world.weather = str(ws["weather"])
            self.world.selection_pressure = str(ws.get("selection_pressure", "standard"))
            for r in RESOURCE_TYPES:
                if r in ws.get("resources", {}):
                    self.world.resources[r] = np.array(ws["resources"][r], dtype=np.float32)
            if "hazards" in ws:
                from backend.engine.world import ActiveHazard
                self.world.hazards = [
                    ActiveHazard(
                        id=str(h["id"]),
                        kind=str(h["kind"]),
                        x=float(h["x"]),
                        y=float(h["y"]),
                        radius=float(h["radius"]),
                        severity=float(h["severity"]),
                        start_tick=int(h["start_tick"]),
                        duration=int(h["duration"]),
                    )
                    for h in ws["hazards"]
                ]
            self._cache_world_arrays()

            self.spatial = SpatialHashGrid(sp.world_width, sp.world_height, sp.spatial_cell_size)
            self.evolution = EvolutionEngine(self.config.genetics, self.config.learning)
            self.evolution.max_generation_reached = int(meta.get("max_generation", 0))
            self.evolution.total_births = int(meta.get("total_births", 0))
            self.evolution.total_deaths = int(meta.get("total_deaths", 0))

            self.organisms = []
            self.organism_by_id = {}
            self.org_index_by_id = {}
            for idx, row in enumerate(data["organisms"]):
                genome = Genome.from_dict(json.loads(row["genetics_json"]))
                org = Organism(
                    genome=genome,
                    x=row["x"],
                    y=row["y"],
                    z=row["z"],
                    generation=row["generation"],
                    parent_ids=json.loads(row["parent_ids_json"]),
                    birth_tick=row["birth_tick"],
                    birth_timestamp=row["birth_timestamp"],
                    lineage_id=row["lineage_id"],
                    organism_id=row["id"],
                    learning_params=self.config.learning,
                )
                org.age = int(row["age"])
                org.status = row["status"]
                org.heading = float(row["heading"])
                org.energy = float(row["energy"])
                org.health = float(row["health"])
                org.hunger = float(row["hunger"])
                org.learning = LearningModule.from_dict(json.loads(row["learning_json"]))
                m = json.loads(row["metrics_json"])
                org.last_reproduction_tick = int(m.get("last_reproduction_tick", -1000))
                org.offspring_count = int(m.get("offspring_count", 0))
                org.tasks_solved = int(m.get("tasks_solved", 0))
                org.cooperation_count = int(m.get("cooperation_count", 0))
                org.experiment_count = int(m.get("experiment_count", 0))
                org.resources_gathered = float(m.get("resources_gathered", 0.0))
                org.current_objective = m.get("current_objective", "explore")
                org.death_tick = m.get("death_tick")
                org.death_cause = m.get("death_cause")
                self.organisms.append(org)
                self.organism_by_id[org.id] = org
                self.org_index_by_id[org.id] = idx

            self.buffers.load_from_organisms(self.organisms)
            alive_rec = int(np.count_nonzero(self.buffers.alive[: self.buffers.count]))
            self._refresh_spatial_stats(alive_rec)

            for g in data["genealogy"]:
                self.evolution.genealogy.append(
                    GenealogyEvent(
                        tick=g["tick"],
                        child_id=g["child_id"],
                        parent_ids=json.loads(g["parent_ids_json"]),
                        generation=g["generation"],
                        lineage_id=g["lineage_id"],
                        mutations=json.loads(g["mutations_json"]),
                    )
                )
            for gs in data["generation_stats"]:
                self.evolution.generation_history[gs["generation"]] = {
                    "generation": gs["generation"],
                    "alive_count": gs["alive_count"],
                    "avg_energy": gs["avg_energy"],
                    "avg_health": gs["avg_health"],
                    "avg_knowledge": gs["avg_knowledge"],
                    "avg_fitness": gs["avg_fitness"],
                    "diversity_index": gs["diversity_index"],
                    "trait_means": json.loads(gs["trait_means_json"]),
                    "last_seen_tick": gs["last_seen_tick"],
                }

            self.comm = CommunicationNetwork()
            for ln in data["social_links"]:
                key = (min(ln["source_id"], ln["target_id"]), max(ln["source_id"], ln["target_id"]))
                self.comm.social_edges[key] = float(ln["weight"])
            for msg in reversed(data["messages"]):
                self.comm.message_log.append(
                    StructuredMessage(
                        id=msg["id"],
                        tick=msg["tick"],
                        sender_id=msg["sender_id"],
                        receiver_ids=json.loads(msg["receiver_ids_json"]),
                        topic=msg["topic"],
                        payload=json.loads(msg["payload_json"]),
                        convention_token=msg["convention_token"],
                    )
                )

            self.lab = VirtualLab(sandbox=self.sandbox)
            existing_ids = {t["task_id"] for t in self.lab.tasks}
            for lt in data.get("lab_tasks", []):
                if lt["task_id"] not in existing_ids:
                    self.lab.tasks.append(
                        {
                            "task_id": lt["task_id"],
                            "task_type": lt["task_type"],
                            "title": lt["title"],
                            "difficulty": int(lt["difficulty"]),
                            "description": lt["description"],
                            "conditions": json.loads(lt["conditions_json"]),
                            "origin": lt.get("origin", "user_guided"),
                            "created_tick": int(lt.get("created_tick", 0)),
                        }
                    )
                    existing_ids.add(lt["task_id"])
            self.lab.lineage_nav_progress = dict(meta.get("lab_nav_progress", {}))
            raw_pen = meta.get("lab_cell_penalties", {})
            self.lab.lineage_cell_penalties = {
                lin: {
                    (int(k.split(",")[0]), int(k.split(",")[1])): float(v)
                    for k, v in pmap.items()
                }
                for lin, pmap in raw_pen.items()
            }
            self.lab.discoveries = [
                {
                    "discovery_id": d["discovery_id"],
                    "task_id": d["task_id"],
                    "discoverer_id": d["discoverer_id"],
                    "discoverer_group": json.loads(d["discoverer_group_json"]),
                    "timestamp": d["timestamp"],
                    "tick": d["tick"],
                    "experimental_conditions": json.loads(d["conditions_json"]),
                    "proposed_solution": json.loads(d["solution_json"]),
                    "verification_result": bool(d["verification_result"]),
                    "verification_details": d["verification_details"],
                    "reproducibility_score": d["reproducibility_score"],
                    "sharing_history": json.loads(d["sharing_history_json"]),
                    "origin": d["origin"],
                }
                for d in data["discoveries"]
            ]
            self.lab.attempt_count = len(self.lab.discoveries)
            self.lab.verified_count = sum(1 for d in self.lab.discoveries if d["verification_result"])

            self.tick_metrics = deque(data["tick_metrics"], maxlen=400)
            return True

    def dashboard_snapshot(self) -> Dict[str, Any]:
        with self.lock:
            n = self.buffers.count
            alive_idxs = np.where(self.buffers.alive[:n] == 1)[0]
            alive_cnt = int(len(alive_idxs))

            sample_orgs = [self.organisms[int(i)].genetics for i in alive_idxs[:400]]
            div = compute_genetic_diversity(sample_orgs) if sample_orgs else {
                "diversity_index": 0.0,
                "trait_means": {},
                "trait_stds": {},
            }

            if alive_cnt > 0:
                s_counts = np.bincount(self.buffers.status_idx[alive_idxs], minlength=len(STATUS_LABELS))
                status_counts = {STATUS_LABELS[k]: int(s_counts[k]) for k in range(len(STATUS_LABELS)) if s_counts[k] > 0}
                o_counts = np.bincount(self.buffers.obj_idx[alive_idxs], minlength=len(BEHAVIOURS))
                obj_counts = {BEHAVIOURS[k]: int(o_counts[k]) for k in range(len(BEHAVIOURS)) if o_counts[k] > 0}
                g_counts = np.bincount(self.buffers.generation[alive_idxs])
                gen_dist = {int(g): int(g_counts[g]) for g in range(len(g_counts)) if g_counts[g] > 0}
                avg_know = round(float(np.mean(self.buffers.knowledge_score[alive_idxs])), 3)
                tu = np.maximum(1, np.minimum(40, self.buffers.total_updates[alive_idxs]))
                avg_rew = round(float(np.mean(np.sum(self.buffers.recent_rew_ring[alive_idxs], axis=1) / tu)), 4)
                total_mem = int(np.sum(self.buffers.mem_count[alive_idxs]))
                total_rl = int(np.sum(self.buffers.total_updates[alive_idxs]))
            else:
                status_counts, obj_counts, gen_dist = {}, {}, {}
                avg_know, avg_rew, total_mem, total_rl = 0.0, 0.0, 0, 0

            verified_discs = [d for d in self.lab.discoveries if d["verification_result"]]

            runtime_s = max(0.01, time.time() - self.started_at)
            return {
                "run_id": self.run_id,
                "running": self.running,
                "emergency_stop": self.config.security.emergency_stop,
                "tps": self.tps,
                "tick": self.world.tick,
                "day": self.world.day,
                "season": self.world.season,
                "weather": self.world.weather,
                "selection_pressure": self.world.selection_pressure,
                "is_night": self.world.is_night,
                "runtime_seconds": round(runtime_s, 1),
                "ticks_per_real_second": round(self.world.tick / runtime_s, 2),
                "last_tick_ms": self.last_tick_duration_ms,
                "avg_tick_ms": self.avg_tick_duration_ms,
                "population": {
                    "total_tracked": n,
                    "alive": alive_cnt,
                    "births": self.evolution.total_births,
                    "deaths": self.evolution.total_deaths,
                    "max_generation": self.evolution.max_generation_reached,
                    "status_breakdown": status_counts,
                    "behaviour_breakdown": obj_counts,
                    "generation_distribution": gen_dist,
                },
                "genetics": div,
                "learning": {
                    "avg_knowledge_score": avg_know,
                    "avg_recent_reward": avg_rew,
                    "total_episodic_memories": total_mem,
                    "total_rl_updates": total_rl,
                },
                "society": {
                    "social_edges": len(self.comm.social_edges),
                    "total_messages": self.comm.total_messages,
                    "active_groups": len(self.comm.active_groups),
                },
                "discoveries": {
                    "total_attempts": self.lab.attempt_count,
                    "verified_count": len(verified_discs),
                    "recent": self.lab.discoveries[-8:],
                },
                "resources": {r: round(float(self.world.resources[r].sum()), 1) for r in RESOURCE_TYPES},
                "spatial": dict(self._spatial_stats),
                "tick_metrics": list(self.tick_metrics)[-80:],
            }

    def frame_snapshot(self) -> Dict[str, Any]:
        """Fast SoA-backed WebSocket frame for real-time 3D WebGL + dashboard updates."""
        with self.lock:
            n = self.buffers.count
            alive_idxs = np.where(self.buffers.alive[:n] == 1)[0]
            bx = self.buffers.x
            by = self.buffers.y
            bz = self.buffers.z
            bh = self.buffers.heading
            bg = self.buffers.generation
            be = self.buffers.energy
            bhl = self.buffers.health
            bst = self.buffers.status_idx

            compact = []
            for idx_np in alive_idxs:
                i = int(idx_np)
                o = self.organisms[i]
                compact.append([
                    o.id,
                    round(float(bx[i]), 2),
                    round(float(by[i]), 2),
                    round(float(bz[i]), 2),
                    round(float(bh[i]), 2),
                    int(bg[i]),
                    round(float(be[i]), 2),
                    round(float(bhl[i]), 2),
                    STATUS_LABELS[int(bst[i])],
                    o.genetics.dominant_trait(),
                    o.lineage_id,
                ])

            world_dyn = self.world.dynamic_snapshot()
            world_dyn["npc_chatter"] = list(self.npc_chatter)[-12:]
            return {
                "type": "frame",
                "world": world_dyn,
                "organisms": compact,
                "summary": self.dashboard_snapshot(),
            }
