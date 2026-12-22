"""Numba-accelerated SoA batch simulation kernel for PROJECT EVOLIFE (N=1,000-5,000+ at 30+ TPS)."""
from __future__ import annotations

import math
from typing import Any, Dict, List, Tuple
import numpy as np
from numba import njit

from backend.engine.learning import BEHAVIOURS, LearningModule, MemoryEntry
from backend.engine.world import RESOURCE_TYPES

# Discrete context axes matching LearningModule.encode_context
H_BINS = ("fed", "hungry", "starving")
E_BINS = ("tired", "mid_e", "high_e")
R_BINS = ("scarce", "mod_r", "rich")
S_BINS = ("alone", "pair", "group")
Z_BINS = ("safe", "night", "hazard")

NUM_CONTEXTS = 243  # 3^5
NUM_ACTIONS = 8     # len(BEHAVIOURS)

OUTCOME_LABELS = (
    "neutral",
    "explored",
    "searched",
    "gathered_biomass",
    "gathered_mineral",
    "gathered_energy_crystal",
    "gathered_water",
    "empty_patch",
    "rested",
    "communicated",
    "cooperated",
    "no_partner",
    "experiment_success",
    "experiment_inconclusive",
    "reproduce_attempted",
)

STATUS_LABELS = (
    "active",
    "foraging",
    "resting",
    "cooperating",
    "experimenting",
    "reproducing",
    "deceased",
)

INDEX_TO_CONTEXT: List[str] = []
CONTEXT_TO_INDEX: Dict[str, int] = {}
for _hi, _hb in enumerate(H_BINS):
    for _ei, _eb in enumerate(E_BINS):
        for _ri, _rb in enumerate(R_BINS):
            for _si, _sb in enumerate(S_BINS):
                for _zi, _zb in enumerate(Z_BINS):
                    _key = f"{_hb}|{_eb}|{_rb}|{_sb}|{_zb}"
                    CONTEXT_TO_INDEX[_key] = len(INDEX_TO_CONTEXT)
                    INDEX_TO_CONTEXT.append(_key)

ACTION_TO_INDEX: Dict[str, int] = {a: i for i, a in enumerate(BEHAVIOURS)}
OUTCOME_TO_INDEX: Dict[str, int] = {o: i for i, o in enumerate(OUTCOME_LABELS)}
STATUS_TO_INDEX: Dict[str, int] = {s: i for i, s in enumerate(STATUS_LABELS)}


@njit(cache=True)
def _clamp_f(v: float, lo: float, hi: float) -> float:
    if v < lo:
        return lo
    if v > hi:
        return hi
    return v


@njit(cache=True)
def _encode_ctx_idx(
    hunger: float,
    energy: float,
    richness: float,
    nearby_count: int,
    hazard_present: bool,
    is_night: bool,
) -> int:
    h_bin = 2 if hunger > 0.7 else (1 if hunger > 0.4 else 0)
    e_bin = 0 if energy < 0.35 else (1 if energy < 0.7 else 2)
    r_bin = 2 if richness > 0.8 else (0 if richness < 0.25 else 1)
    s_bin = 2 if nearby_count >= 2 else (1 if nearby_count == 1 else 0)
    z_bin = 2 if hazard_present else (1 if is_night else 0)
    return h_bin * 81 + e_bin * 27 + r_bin * 9 + s_bin * 3 + z_bin


@njit(cache=True)
def _build_spatial_csr(
    n: int,
    x: np.ndarray,
    y: np.ndarray,
    alive: np.ndarray,
    cell_size: float,
    cols: int,
    rows: int,
) -> Tuple[np.ndarray, np.ndarray]:
    total_cells = cols * rows
    counts = np.zeros(total_cells, dtype=np.int32)
    cell_of = np.full(n, -1, dtype=np.int32)

    for i in range(n):
        if alive[i] == 0:
            continue
        gx = int(x[i] / cell_size)
        gy = int(y[i] / cell_size)
        if gx < 0:
            gx = 0
        elif gx >= cols:
            gx = cols - 1
        if gy < 0:
            gy = 0
        elif gy >= rows:
            gy = rows - 1
        cid = gy * cols + gx
        cell_of[i] = cid
        counts[cid] += 1

    offsets = np.zeros(total_cells + 1, dtype=np.int32)
    acc = 0
    for c in range(total_cells):
        offsets[c] = acc
        acc += counts[c]
    offsets[total_cells] = acc

    cursor = offsets[:-1].copy()
    indices = np.empty(acc, dtype=np.int32)
    for i in range(n):
        cid = cell_of[i]
        if cid >= 0:
            pos = cursor[cid]
            indices[pos] = i
            cursor[cid] = pos + 1

    return offsets, indices


@njit(cache=True)
def _resolve_obstacles_numba(
    nx: float,
    ny: float,
    world_w: float,
    world_h: float,
    obstacles: np.ndarray,
) -> Tuple[float, float, int]:
    hit = 0
    rx = nx
    ry = ny
    if rx < 1.0:
        rx = 1.0
        hit = 1
    elif rx > world_w - 1.0:
        rx = world_w - 1.0
        hit = 1
    if ry < 1.0:
        ry = 1.0
        hit = 1
    elif ry > world_h - 1.0:
        ry = world_h - 1.0
        hit = 1

    n_obs = obstacles.shape[0]
    for k in range(n_obs):
        ox = obstacles[k, 0]
        oy = obstacles[k, 1]
        r = obstacles[k, 2] + 0.35
        dx = rx - ox
        dy = ry - oy
        d2 = dx * dx + dy * dy
        if d2 < r * r:
            hit = 1
            d = math.sqrt(d2) if d2 > 1e-6 else 0.01
            rx = ox + (dx / d) * r
            ry = oy + (dy / d) * r

    if rx < 1.0:
        rx = 1.0
    elif rx > world_w - 1.0:
        rx = world_w - 1.0
    if ry < 1.0:
        ry = 1.0
    elif ry > world_h - 1.0:
        ry = world_h - 1.0
    return rx, ry, hit


@njit(cache=True, fastmath=True)
def _batch_step_kernel(
    n: int,
    world_tick: int,
    world_w: float,
    world_h: float,
    grid_res: int,
    cell_w: float,
    cell_h: float,
    cell_size: float,
    cols: int,
    rows: int,
    is_night: bool,
    sunlight: float,
    season_mod: float,
    weather_mod: float,
    is_storm: bool,
    pressure_code: int,  # 0=standard, 1=scarcity, 2=harsh_climate, 3=coop_yield, 4=exploration_bounty
    carrying_capacity: int,
    max_pop: int,
    repro_min_age: int,
    repro_cooldown: int,
    repro_energy_thresh: float,
    discount_factor: float,
    epsilon_base: float,
    imitation_blend: float,
    # World grids
    elevation: np.ndarray,
    temperature_grid: np.ndarray,
    resources: np.ndarray,  # (4, grid_res, grid_res)
    energy_sources: np.ndarray,  # (M, 5): x, y, radius, output, is_solar
    obstacles: np.ndarray,       # (K, 3): x, y, radius
    habitats: np.ndarray,        # (H, 4): x, y, radius, shelter_bonus
    hazards: np.ndarray,         # (Z, 4): x, y, radius, severity
    # Organism state arrays
    alive: np.ndarray,
    age: np.ndarray,
    status_idx: np.ndarray,
    obj_idx: np.ndarray,
    x: np.ndarray,
    y: np.ndarray,
    z: np.ndarray,
    vx: np.ndarray,
    vy: np.ndarray,
    heading: np.ndarray,
    energy: np.ndarray,
    health: np.ndarray,
    hunger: np.ndarray,
    last_repro_tick: np.ndarray,
    death_tick: np.ndarray,
    death_cause_idx: np.ndarray,  # 0=none,1=starvation,2=hazard,3=senescence,4=exhaustion
    resources_gathered: np.ndarray,
    cooperation_count: np.ndarray,
    experiment_count: np.ndarray,
    tasks_solved: np.ndarray,
    knowledge_score: np.ndarray,
    # Genetics arrays
    g_explore: np.ndarray,
    g_speed: np.ndarray,
    g_turn: np.ndarray,
    g_vision: np.ndarray,
    g_learn_rate: np.ndarray,
    g_comm: np.ndarray,
    g_coop: np.ndarray,
    g_risk: np.ndarray,
    g_effic: np.ndarray,
    g_basal_cost: np.ndarray,
    g_eff_speed: np.ndarray,
    g_eff_vision: np.ndarray,
    g_res_pref: np.ndarray,  # (N, 4)
    g_innov: np.ndarray,
    g_analyt: np.ndarray,
    # Learning arrays
    q_table: np.ndarray,          # (N, 243, 8) float32
    ctx_max_q: np.ndarray,        # (N, 243) float32 (incremental max positive Q per context)
    q_strength_sum: np.ndarray,   # (N,) float32
    total_updates: np.ndarray,    # (N,) int32
    cum_reward: np.ndarray,       # (N,) float32
    recent_rew_ring: np.ndarray,  # (N, 40) float32
    recent_rew_ptr: np.ndarray,   # (N,) int32
    mem_ring: np.ndarray,         # (N, 96, 6) float32: tick, ctx_id, act_id, reward, x, y
    mem_outcome: np.ndarray,      # (N, 96) int16
    mem_ptr: np.ndarray,          # (N,) int32
    mem_count: np.ndarray,        # (N,) int32
    mem_cap: np.ndarray,          # (N,) int32
    spot_xy: np.ndarray,          # (N, 2) float32 (last successful resource spot)
    spot_count: np.ndarray,       # (N,) int32
    strat_count: np.ndarray,      # (N,) int32
    # Pre-sampled deterministic random arrays (N,)
    rand_eps: np.ndarray,
    rand_act: np.ndarray,
    rand_turn: np.ndarray,
    rand_exp: np.ndarray,
    # Spatial CSR
    offsets: np.ndarray,
    indices: np.ndarray,
    # Output event buffers
    out_repro_a: np.ndarray,
    out_repro_b: np.ndarray,
    out_coop_a: np.ndarray,
    out_coop_b: np.ndarray,
    out_comm_sender: np.ndarray,
    out_comm_peer: np.ndarray,
    out_comm_topic: np.ndarray,
    out_exp_org: np.ndarray,
) -> Tuple[int, int, int, int, int]:
    """
    Returns (deaths_count, repro_count, coop_count, comm_count, exp_success_count).
    """
    alive_count = 0
    for i in range(n):
        if alive[i] != 0:
            alive_count += 1

    crowd_ratio = alive_count / max(1.0, float(carrying_capacity))
    if crowd_ratio >= 1.25:
        req_energy = 1.01
    else:
        req_energy = repro_energy_thresh + max(0.0, (crowd_ratio - 0.7) * 0.35)
        if req_energy > 0.96:
            req_energy = 0.96

    deaths_count = 0
    repro_count = 0
    coop_count = 0
    comm_count = 0
    exp_count = 0

    priors = np.empty(NUM_ACTIONS, dtype=np.float64)
    allowed = np.empty(NUM_ACTIONS, dtype=np.int32)

    for i in range(n):
        if alive[i] == 0:
            continue

        age[i] += 1
        e_before = energy[i]
        h_before = health[i]
        hu_before = hunger[i]

        xi = x[i]
        yi = y[i]
        gx = int(xi / cell_w)
        gy = int(yi / cell_h)
        if gx < 0:
            gx = 0
        elif gx >= grid_res:
            gx = grid_res - 1
        if gy < 0:
            gy = 0
        elif gy >= grid_res:
            gy = grid_res - 1

        # Spatial neighbor query via CSR
        vision_r = g_eff_vision[i]
        vr2 = vision_r * vision_r
        cx = int(xi / cell_size)
        cy = int(yi / cell_size)
        span = int(vision_r / cell_size) + 1
        cx0 = max(0, cx - span)
        cx1 = min(cols - 1, cx + span)
        cy0 = max(0, cy - span)
        cy1 = min(rows - 1, cy + span)

        nearby_cnt = 0
        best_peer = -1
        best_peer_know = -1e9
        best_coop_peer = -1
        best_coop_val = -1e9
        best_mate = -1
        best_mate_val = -1e9

        for sy in range(cy0, cy1 + 1):
            for sx in range(cx0, cx1 + 1):
                cid = sy * cols + sx
                start = offsets[cid]
                end = offsets[cid + 1]
                for pos in range(start, end):
                    j = indices[pos]
                    if j == i or alive[j] == 0:
                        continue
                    dx = x[j] - xi
                    dy = y[j] - yi
                    if dx * dx + dy * dy <= vr2:
                        nearby_cnt += 1
                        if knowledge_score[j] > best_peer_know:
                            best_peer_know = knowledge_score[j]
                            best_peer = j
                        if g_coop[j] > best_coop_val:
                            best_coop_val = g_coop[j]
                            best_coop_peer = j
                        mv = energy[j] + 0.2 * health[j]
                        if mv > best_mate_val:
                            best_mate_val = mv
                            best_mate = j
                        if nearby_cnt >= 12:
                            break
                if nearby_cnt >= 12:
                    break
            if nearby_cnt >= 12:
                break

        # Local resources
        r0 = float(resources[0, gy, gx])
        r1 = float(resources[1, gy, gx])
        r2 = float(resources[2, gy, gx])
        r3 = float(resources[3, gy, gx])
        richness = (r0 + r1 + r2 + r3) * 0.25

        best_res_idx = 0
        best_res_score = r0 * g_res_pref[i, 0]
        best_res_amt = r0
        if r1 * g_res_pref[i, 1] > best_res_score:
            best_res_score = r1 * g_res_pref[i, 1]
            best_res_idx = 1
        if r2 * g_res_pref[i, 2] > best_res_score:
            best_res_score = r2 * g_res_pref[i, 2]
            best_res_idx = 2
        if r3 * g_res_pref[i, 3] > best_res_score:
            best_res_score = r3 * g_res_pref[i, 3]
            best_res_idx = 3

        if r1 > best_res_amt:
            best_res_amt = r1
        if r2 > best_res_amt:
            best_res_amt = r2
        if r3 > best_res_amt:
            best_res_amt = r3

        # Hazard & shelter & flux
        hz_dmg = 0.0
        for hz_i in range(hazards.shape[0]):
            hdx = xi - hazards[hz_i, 0]
            hdy = yi - hazards[hz_i, 1]
            hr = hazards[hz_i, 2]
            hd2 = hdx * hdx + hdy * hdy
            if hd2 <= hr * hr:
                hz_dmg += hazards[hz_i, 3] * (1.0 - math.sqrt(hd2) / hr)

        base_temp = float(temperature_grid[gy, gx])
        temp = _clamp_f(base_temp + (sunlight - 0.5) * 0.14 + season_mod + weather_mod, 0.0, 1.0)
        if pressure_code == 2 and (temp < 0.2 or temp > 0.85):
            hz_dmg += 0.015

        shelter = 0.0
        for h_i in range(habitats.shape[0]):
            hdx = xi - habitats[h_i, 0]
            hdy = yi - habitats[h_i, 1]
            hr = habitats[h_i, 2]
            if hdx * hdx + hdy * hdy <= hr * hr:
                if habitats[h_i, 3] > shelter:
                    shelter = habitats[h_i, 3]

        flux = 0.0
        for s_i in range(energy_sources.shape[0]):
            sdx = xi - energy_sources[s_i, 0]
            sdy = yi - energy_sources[s_i, 1]
            sr = energy_sources[s_i, 2]
            sd2 = sdx * sdx + sdy * sdy
            if sd2 <= sr * sr:
                falloff = 1.0 - (math.sqrt(sd2) / sr)
                mult = sunlight if energy_sources[s_i, 4] > 0.5 else 1.0
                flux += energy_sources[s_i, 3] * falloff * mult

        ctx_id = _encode_ctx_idx(hunger[i], energy[i], richness, nearby_cnt, hz_dmg > 0.005, is_night)

        can_rep = (
            (alive_count + repro_count) < max_pop
            and age[i] >= repro_min_age
            and (world_tick - last_repro_tick[i]) >= repro_cooldown
            and energy[i] >= req_energy
            and health[i] >= 0.45
        )

        # Priors for 8 behaviours: explore(0), search(1), gather(2), rest(3), comm(4), coop(5), exp(6), repro(7)
        priors[0] = 0.35 + 0.55 * g_explore[i] + (0.2 if best_res_amt < 0.25 else 0.0)
        priors[1] = 0.30 + 0.45 * g_vision[i] + (0.45 if (hunger[i] > 0.45 and best_res_amt < 0.4) else 0.0)
        priors[2] = 0.25 + (0.95 if ((hunger[i] > 0.42 or energy[i] < 0.55) and best_res_amt > 0.2) else 0.15 * best_res_amt)
        priors[3] = 0.15 + (0.95 if (energy[i] < 0.34 or health[i] < 0.45) else 0.0) + 0.15 * g_effic[i]
        priors[4] = 0.10 + (0.45 * g_comm[i] if nearby_cnt > 0 else -0.1)
        priors[5] = 0.10 + (0.60 * g_coop[i] if nearby_cnt > 0 else -0.15)
        priors[6] = 0.12 + 0.40 * g_innov[i] + (0.2 if energy[i] > 0.55 else -0.1)
        priors[7] = 1.10 if can_rep else -5.0
        if hz_dmg > 0.005 and g_risk[i] < 0.5:
            priors[0] += 0.5

        for a in range(NUM_ACTIONS):
            allowed[a] = 1
        if nearby_cnt == 0:
            allowed[4] = 0
            allowed[5] = 0
        if not can_rep:
            allowed[7] = 0

        eps = max(0.03, epsilon_base * (0.6 + 0.7 * g_explore[i]))
        action = 0
        if rand_eps[i] < eps:
            w_sum = 0.0
            for a in range(NUM_ACTIONS):
                if allowed[a] == 1:
                    w_sum += max(0.05, priors[a])
            target = rand_act[i] * w_sum
            acc = 0.0
            for a in range(NUM_ACTIONS):
                if allowed[a] == 1:
                    acc += max(0.05, priors[a])
                    action = a
                    if target <= acc:
                        break
        else:
            lw = min(1.0, 0.35 + 0.015 * float(total_updates[i]) * (0.5 + g_learn_rate[i]))
            best_sc = -1e9
            for a in range(NUM_ACTIONS):
                if allowed[a] == 1:
                    sc = priors[a] + lw * float(q_table[i, ctx_id, a])
                    if sc > best_sc:
                        best_sc = sc
                        action = a

        obj_idx[i] = action
        bonus_reward = 0.0
        outcome_id = 0

        # Execute chosen action
        if action == 0 or action == 1:  # explore or search
            status_idx[i] = 0 if action == 0 else 1
            turn_sigma = 0.35 + 0.9 * g_turn[i]
            target_hd = heading[i] + rand_turn[i] * turn_sigma
            if action == 1 and spot_count[i] > 0:
                sdx = spot_xy[i, 0] - xi
                sdy = spot_xy[i, 1] - yi
                if sdx * sdx + sdy * sdy > 4.0:
                    target_hd = math.atan2(sdy, sdx) + rand_turn[i] * 0.25
            heading[i] = target_hd
            spd = g_eff_speed[i] * (1.05 if action == 0 else 0.95)
            if is_storm:
                spd *= 0.78
            nx = xi + math.cos(target_hd) * spd
            ny = yi + math.sin(target_hd) * spd
            rx, ry, hit = _resolve_obstacles_numba(nx, ny, world_w, world_h, obstacles)
            if hit != 0:
                heading[i] += math.pi * 0.65
            vx[i] = rx - xi
            vy[i] = ry - yi
            x[i] = rx
            y[i] = ry
            ng_x = min(grid_res - 1, max(0, int(rx / cell_w)))
            ng_y = min(grid_res - 1, max(0, int(ry / cell_h)))
            z[i] = float(elevation[ng_y, ng_x]) * 12.0
            energy[i] = _clamp_f(energy[i] - 0.0022 * spd * (1.15 - 0.35 * g_effic[i]), 0.0, 1.0)
            if action == 0:
                if pressure_code == 4:
                    energy[i] = _clamp_f(energy[i] + 0.012, 0.0, 1.0)
                    bonus_reward += 0.08
                outcome_id = 1
            else:
                outcome_id = 2

        elif action == 2:  # gather
            status_idx[i] = 1
            want = 0.28 + 0.22 * g_effic[i]
            avail = float(resources[best_res_idx, gy, gx])
            taken = min(avail, want)
            if taken > 0.01:
                resources[best_res_idx, gy, gx] = avail - taken
                resources_gathered[i] += taken
                spot_xy[i, 0] = xi
                spot_xy[i, 1] = yi
                spot_count[i] += 1
                if best_res_idx == 0:
                    hunger[i] = _clamp_f(hunger[i] - taken * 0.65, 0.0, 1.0)
                    energy[i] = _clamp_f(energy[i] + taken * 0.35, 0.0, 1.0)
                    outcome_id = 3
                elif best_res_idx == 3:
                    hunger[i] = _clamp_f(hunger[i] - taken * 0.25, 0.0, 1.0)
                    energy[i] = _clamp_f(energy[i] + taken * 0.18, 0.0, 1.0)
                    health[i] = _clamp_f(health[i] + taken * 0.06, 0.0, 1.0)
                    outcome_id = 6
                elif best_res_idx == 2:
                    energy[i] = _clamp_f(energy[i] + taken * 0.60, 0.0, 1.0)
                    outcome_id = 5
                else:
                    health[i] = _clamp_f(health[i] + taken * 0.08, 0.0, 1.0)
                    energy[i] = _clamp_f(energy[i] + taken * 0.12, 0.0, 1.0)
                    outcome_id = 4
                bonus_reward += taken * 0.35
            else:
                # Move toward known spot or explore
                target_hd = heading[i] + rand_turn[i] * (0.35 + 0.9 * g_turn[i])
                if spot_count[i] > 0:
                    sdx = spot_xy[i, 0] - xi
                    sdy = spot_xy[i, 1] - yi
                    if sdx * sdx + sdy * sdy > 4.0:
                        target_hd = math.atan2(sdy, sdx) + rand_turn[i] * 0.25
                heading[i] = target_hd
                spd = g_eff_speed[i] * 0.7
                nx = xi + math.cos(target_hd) * spd
                ny = yi + math.sin(target_hd) * spd
                rx, ry, hit = _resolve_obstacles_numba(nx, ny, world_w, world_h, obstacles)
                if hit != 0:
                    heading[i] += math.pi * 0.65
                vx[i] = rx - xi
                vy[i] = ry - yi
                x[i] = rx
                y[i] = ry
                ng_x = min(grid_res - 1, max(0, int(rx / cell_w)))
                ng_y = min(grid_res - 1, max(0, int(ry / cell_h)))
                z[i] = float(elevation[ng_y, ng_x]) * 12.0
                outcome_id = 7
                bonus_reward -= 0.04

        elif action == 3:  # rest
            status_idx[i] = 2
            vx[i] = 0.0
            vy[i] = 0.0
            gain = 0.018 * (0.7 + 0.6 * g_effic[i]) + shelter * 0.012 + flux
            energy[i] = _clamp_f(energy[i] + gain, 0.0, 1.0)
            if hunger[i] < 0.65:
                health[i] = _clamp_f(health[i] + 0.008 + shelter * 0.006, 0.0, 1.0)
            outcome_id = 8

        elif action == 4:  # communicate
            status_idx[i] = 0
            if comm_count < out_comm_sender.shape[0]:
                topic_id = 1 if hz_dmg > 0.01 else (0 if (r0 + r1 + r2 + r3) > 1.2 else 4)
                out_comm_sender[comm_count] = i
                out_comm_peer[comm_count] = best_peer
                out_comm_topic[comm_count] = topic_id
                comm_count += 1
            if best_peer >= 0 and knowledge_score[best_peer] > knowledge_score[i]:
                # Lightweight Q-imitation on current context
                best_a = 0
                best_q = -1e9
                for a in range(NUM_ACTIONS):
                    if q_table[best_peer, ctx_id, a] > best_q:
                        best_q = q_table[best_peer, ctx_id, a]
                        best_a = a
                if best_q > 0.05:
                    new_iq = (1.0 - imitation_blend) * q_table[i, ctx_id, best_a] + imitation_blend * best_q
                    q_table[i, ctx_id, best_a] = new_iq
                    if new_iq > float(ctx_max_q[i, ctx_id]):
                        q_strength_sum[i] = float(q_strength_sum[i]) + (new_iq - float(ctx_max_q[i, ctx_id]))
                        ctx_max_q[i, ctx_id] = new_iq
            energy[i] = _clamp_f(energy[i] - 0.003, 0.0, 1.0)
            bonus_reward += 0.05
            outcome_id = 9

        elif action == 5:  # cooperate
            status_idx[i] = 3
            if best_coop_peer >= 0:
                p = best_coop_peer
                synergy = 0.5 * (g_coop[i] + g_coop[p])
                pmult = 1.8 if pressure_code == 3 else 1.0
                avail = float(resources[best_res_idx, gy, gx])
                want = 0.25 * (0.6 + synergy) * pmult
                taken = min(avail, want)
                resources[best_res_idx, gy, gx] = avail - taken
                share = taken * 0.55
                resources_gathered[i] += share
                resources_gathered[p] += share
                energy[i] = _clamp_f(energy[i] + share * 0.35 + 0.015 * synergy * pmult, 0.0, 1.0)
                energy[p] = _clamp_f(energy[p] + share * 0.35 + 0.012 * synergy * pmult, 0.0, 1.0)
                hunger[i] = _clamp_f(hunger[i] - share * 0.45, 0.0, 1.0)
                hunger[p] = _clamp_f(hunger[p] - share * 0.35, 0.0, 1.0)
                cooperation_count[i] += 1
                cooperation_count[p] += 1
                # Mutual Q-imitation on current context when cooperating
                best_ca = 0
                best_cq = -1e9
                for a in range(NUM_ACTIONS):
                    if q_table[p, ctx_id, a] > best_cq:
                        best_cq = q_table[p, ctx_id, a]
                        best_ca = a
                if best_cq > 0.05:
                    new_cq = (1.0 - imitation_blend) * q_table[i, ctx_id, best_ca] + imitation_blend * best_cq
                    q_table[i, ctx_id, best_ca] = new_cq
                    if new_cq > float(ctx_max_q[i, ctx_id]):
                        q_strength_sum[i] = float(q_strength_sum[i]) + (new_cq - float(ctx_max_q[i, ctx_id]))
                        ctx_max_q[i, ctx_id] = new_cq
                if coop_count < out_coop_a.shape[0]:
                    out_coop_a[coop_count] = i
                    out_coop_b[coop_count] = p
                    coop_count += 1
                bonus_reward += 0.10 * synergy * pmult
                outcome_id = 10
            else:
                outcome_id = 11

        elif action == 6:  # experiment
            status_idx[i] = 4
            experiment_count[i] += 1
            energy[i] = _clamp_f(energy[i] - 0.008, 0.0, 1.0)
            s_prob = 0.12 + 0.25 * g_analyt[i] + 0.18 * g_innov[i] + min(0.2, knowledge_score[i] * 0.02)
            if rand_exp[i] < s_prob:
                strat_count[i] = min(8, strat_count[i] + 1)
                energy[i] = _clamp_f(energy[i] + 0.025, 0.0, 1.0)
                bonus_reward += 0.18
                outcome_id = 12
                if exp_count < out_exp_org.shape[0]:
                    out_exp_org[exp_count] = i
                    exp_count += 1
            else:
                outcome_id = 13

        elif action == 7:  # reproduce
            status_idx[i] = 5
            if can_rep and repro_count < out_repro_a.shape[0]:
                out_repro_a[repro_count] = i
                out_repro_b[repro_count] = best_mate
                repro_count += 1
            outcome_id = 14

        # Apply metabolism
        basal = g_basal_cost[i]
        hunger[i] = _clamp_f(hunger[i] + 0.0045 + basal * 0.45, 0.0, 1.0)
        energy[i] = _clamp_f(energy[i] - basal + flux * 0.4, 0.0, 1.0)
        if temp < 0.18 or temp > 0.86:
            stress = 0.006 * (1.0 - shelter) * (1.1 - 0.3 * g_effic[i])
            energy[i] = _clamp_f(energy[i] - stress, 0.0, 1.0)
        if hz_dmg > 0.0:
            exposure = 0.7 + 0.6 * g_risk[i]
            health[i] = _clamp_f(health[i] - hz_dmg * exposure * (1.0 - shelter * 0.5), 0.0, 1.0)
        if hunger[i] > 0.92:
            health[i] = _clamp_f(health[i] - 0.012, 0.0, 1.0)
        if energy[i] < 0.08:
            health[i] = _clamp_f(health[i] - 0.010, 0.0, 1.0)
        if age[i] > 950:
            health[i] = _clamp_f(health[i] - 0.004, 0.0, 1.0)

        # Q-learning update
        reward = (energy[i] - e_before) * 1.6 + (health[i] - h_before) * 2.2 + (hu_before - hunger[i]) * 1.1 + bonus_reward
        next_ctx = _encode_ctx_idx(hunger[i], energy[i], richness, nearby_cnt, hz_dmg > 0.005, is_night)
        max_next = -1e9
        for a in range(NUM_ACTIONS):
            val = float(q_table[i, next_ctx, a])
            if val > max_next:
                max_next = val
        if max_next < -1e8:
            max_next = 0.0
        old_q = float(q_table[i, ctx_id, action])
        td_target = reward + discount_factor * max_next
        new_q = old_q + g_learn_rate[i] * (td_target - old_q)
        q_table[i, ctx_id, action] = new_q

        # Incremental knowledge score update (8 reads instead of 243*8)
        old_cmax = float(ctx_max_q[i, ctx_id])
        new_cmax = 0.0
        for a_k in range(NUM_ACTIONS):
            qv = float(q_table[i, ctx_id, a_k])
            if qv > new_cmax:
                new_cmax = qv
        ctx_max_q[i, ctx_id] = new_cmax
        q_strength_sum[i] = max(0.0, float(q_strength_sum[i]) + (new_cmax - old_cmax))
        knowledge_score[i] = (
            float(q_strength_sum[i]) * 0.4
            + min(10, spot_count[i]) * 0.25
            + strat_count[i] * 0.8
            + float(tasks_solved[i]) * 1.2
        )

        cum_reward[i] += reward
        tu = total_updates[i]
        recent_rew_ring[i, tu % 40] = reward
        total_updates[i] = tu + 1

        # Episodic memory ring buffer
        cap = max(8, min(96, mem_cap[i]))
        mp = mem_ptr[i] % cap
        mem_ring[i, mp, 0] = float(world_tick)
        mem_ring[i, mp, 1] = float(ctx_id)
        mem_ring[i, mp, 2] = float(action)
        mem_ring[i, mp, 3] = float(reward)
        mem_ring[i, mp, 4] = float(x[i])
        mem_ring[i, mp, 5] = float(y[i])
        mem_outcome[i, mp] = outcome_id
        mem_ptr[i] = (mp + 1) % cap
        if mem_count[i] < cap:
            mem_count[i] += 1

        # Death check
        if health[i] <= 0.01:
            alive[i] = 0
            status_idx[i] = 6
            death_tick[i] = world_tick
            if hunger[i] > 0.9:
                death_cause_idx[i] = 1
            elif hz_dmg > 0.005:
                death_cause_idx[i] = 2
            elif age[i] > 950:
                death_cause_idx[i] = 3
            else:
                death_cause_idx[i] = 4
            deaths_count += 1

    return deaths_count, repro_count, coop_count, comm_count, exp_count


class BatchPopulationBuffers:
    """Structure-of-Arrays backing store synchronized with SimulationEngine.organisms."""

    def __init__(self, initial_capacity: int = 1280):
        self.capacity = max(64, initial_capacity)
        self.count = 0
        self._allocate(self.capacity)

    def _allocate(self, cap: int) -> None:
        self.capacity = cap
        self.alive = np.zeros(cap, dtype=np.int8)
        self.age = np.zeros(cap, dtype=np.int32)
        self.status_idx = np.zeros(cap, dtype=np.int32)
        self.obj_idx = np.zeros(cap, dtype=np.int32)
        self.generation = np.zeros(cap, dtype=np.int32)
        self.x = np.zeros(cap, dtype=np.float64)
        self.y = np.zeros(cap, dtype=np.float64)
        self.z = np.zeros(cap, dtype=np.float64)
        self.vx = np.zeros(cap, dtype=np.float64)
        self.vy = np.zeros(cap, dtype=np.float64)
        self.heading = np.zeros(cap, dtype=np.float64)
        self.energy = np.zeros(cap, dtype=np.float64)
        self.health = np.zeros(cap, dtype=np.float64)
        self.hunger = np.zeros(cap, dtype=np.float64)
        self.last_repro_tick = np.full(cap, -1000, dtype=np.int32)
        self.death_tick = np.full(cap, -1, dtype=np.int32)
        self.death_cause_idx = np.zeros(cap, dtype=np.int8)
        self.resources_gathered = np.zeros(cap, dtype=np.float64)
        self.cooperation_count = np.zeros(cap, dtype=np.int32)
        self.experiment_count = np.zeros(cap, dtype=np.int32)
        self.tasks_solved = np.zeros(cap, dtype=np.int32)
        self.knowledge_score = np.zeros(cap, dtype=np.float64)

        self.g_explore = np.zeros(cap, dtype=np.float64)
        self.g_speed = np.zeros(cap, dtype=np.float64)
        self.g_turn = np.zeros(cap, dtype=np.float64)
        self.g_vision = np.zeros(cap, dtype=np.float64)
        self.g_learn_rate = np.zeros(cap, dtype=np.float64)
        self.g_comm = np.zeros(cap, dtype=np.float64)
        self.g_coop = np.zeros(cap, dtype=np.float64)
        self.g_risk = np.zeros(cap, dtype=np.float64)
        self.g_effic = np.zeros(cap, dtype=np.float64)
        self.g_basal_cost = np.zeros(cap, dtype=np.float64)
        self.g_eff_speed = np.zeros(cap, dtype=np.float64)
        self.g_eff_vision = np.zeros(cap, dtype=np.float64)
        self.g_res_pref = np.zeros((cap, 4), dtype=np.float64)
        self.g_innov = np.zeros(cap, dtype=np.float64)
        self.g_analyt = np.zeros(cap, dtype=np.float64)

        self.q_table = np.zeros((cap, NUM_CONTEXTS, NUM_ACTIONS), dtype=np.float32)
        self.ctx_max_q = np.zeros((cap, NUM_CONTEXTS), dtype=np.float32)
        self.q_strength_sum = np.zeros(cap, dtype=np.float32)
        self.total_updates = np.zeros(cap, dtype=np.int32)
        self.cum_reward = np.zeros(cap, dtype=np.float32)
        self.recent_rew_ring = np.zeros((cap, 40), dtype=np.float32)
        self.recent_rew_ptr = np.zeros(cap, dtype=np.int32)
        self.mem_ring = np.zeros((cap, 96, 6), dtype=np.float32)
        self.mem_outcome = np.zeros((cap, 96), dtype=np.int16)
        self.mem_ptr = np.zeros(cap, dtype=np.int32)
        self.mem_count = np.zeros(cap, dtype=np.int32)
        self.mem_cap = np.full(cap, 24, dtype=np.int32)
        self.spot_xy = np.zeros((cap, 2), dtype=np.float32)
        self.spot_count = np.zeros(cap, dtype=np.int32)
        self.strat_count = np.zeros(cap, dtype=np.int32)

        # Scratch output event arrays
        self.out_repro_a = np.zeros(cap, dtype=np.int32)
        self.out_repro_b = np.zeros(cap, dtype=np.int32)
        self.out_coop_a = np.zeros(cap, dtype=np.int32)
        self.out_coop_b = np.zeros(cap, dtype=np.int32)
        self.out_comm_sender = np.zeros(cap, dtype=np.int32)
        self.out_comm_peer = np.full(cap, -1, dtype=np.int32)
        self.out_comm_topic = np.zeros(cap, dtype=np.int32)
        self.out_exp_org = np.zeros(cap, dtype=np.int32)

    def ensure_capacity(self, needed: int) -> None:
        if needed <= self.capacity:
            return
        new_cap = max(needed, int(self.capacity * 1.5))
        old_n = self.count
        old_attrs = {k: getattr(self, k)[:old_n].copy() for k in (
            "alive", "age", "status_idx", "obj_idx", "generation", "x", "y", "z", "vx", "vy",
            "heading", "energy", "health", "hunger", "last_repro_tick", "death_tick", "death_cause_idx",
            "resources_gathered", "cooperation_count", "experiment_count", "tasks_solved", "knowledge_score",
            "g_explore", "g_speed", "g_turn", "g_vision", "g_learn_rate", "g_comm", "g_coop",
            "g_risk", "g_effic", "g_basal_cost", "g_eff_speed", "g_eff_vision", "g_res_pref",
            "g_innov", "g_analyt", "q_table", "ctx_max_q", "q_strength_sum", "total_updates", "cum_reward", "recent_rew_ring",
            "recent_rew_ptr", "mem_ring", "mem_outcome", "mem_ptr", "mem_count", "mem_cap",
            "spot_xy", "spot_count", "strat_count",
        )}
        self._allocate(new_cap)
        for k, arr in old_attrs.items():
            getattr(self, k)[:old_n] = arr

    def load_from_organisms(self, organisms: List[Any]) -> None:
        n = len(organisms)
        self.ensure_capacity(n)
        self.count = n
        for i, o in enumerate(organisms):
            self._write_one(i, o)

    def append_organism(self, o: Any) -> int:
        idx = self.count
        self.ensure_capacity(idx + 1)
        self._write_one(idx, o)
        self.count += 1
        return idx

    def inherit_learning(self, parent_idx: int, child_idx: int, retention: float = 0.35) -> None:
        """Fast vectorized SoA intergenerational cultural transfer (Q-policy + hotspots + strategies)."""
        self.q_table[child_idx] = self.q_table[parent_idx] * retention
        self.ctx_max_q[child_idx] = np.maximum(0.0, self.ctx_max_q[parent_idx] * retention)
        self.q_strength_sum[child_idx] = float(np.sum(self.ctx_max_q[child_idx]))
        self.spot_xy[child_idx] = self.spot_xy[parent_idx]
        self.spot_count[child_idx] = min(4, int(self.spot_count[parent_idx]))
        self.strat_count[child_idx] = min(5, int(self.strat_count[parent_idx]))
        self.knowledge_score[child_idx] = (
            float(self.q_strength_sum[child_idx]) * 0.4
            + min(10, int(self.spot_count[child_idx])) * 0.25
            + int(self.strat_count[child_idx]) * 0.8
        )

    def _write_one(self, i: int, o: Any) -> None:
        g = o.genetics
        lm = o.learning
        self.alive[i] = 0 if o.status == "deceased" else 1
        self.age[i] = o.age
        self.status_idx[i] = STATUS_TO_INDEX.get(o.status, 0)
        self.obj_idx[i] = ACTION_TO_INDEX.get(o.current_objective, 0)
        self.generation[i] = o.generation
        self.x[i] = o.x
        self.y[i] = o.y
        self.z[i] = o.z
        self.vx[i] = o.vx
        self.vy[i] = o.vy
        self.heading[i] = o.heading
        self.energy[i] = o.energy
        self.health[i] = o.health
        self.hunger[i] = o.hunger
        self.last_repro_tick[i] = o.last_reproduction_tick
        self.death_tick[i] = -1 if o.death_tick is None else o.death_tick
        self.death_cause_idx[i] = 0
        self.resources_gathered[i] = o.resources_gathered
        self.cooperation_count[i] = o.cooperation_count
        self.experiment_count[i] = o.experiment_count
        self.tasks_solved[i] = o.tasks_solved
        self.knowledge_score[i] = o.knowledge_score

        self.g_explore[i] = g.exploration_tendency
        self.g_speed[i] = g.movement_speed
        self.g_turn[i] = g.turn_rate
        self.g_vision[i] = g.vision_range
        self.g_learn_rate[i] = g.learning_rate
        self.g_comm[i] = g.communication_tendency
        self.g_coop[i] = g.cooperation_tendency
        self.g_risk[i] = g.risk_preference
        self.g_effic[i] = g.energy_efficiency
        self.g_basal_cost[i] = g.basal_metabolic_cost()
        self.g_eff_speed[i] = g.effective_speed()
        self.g_eff_vision[i] = g.effective_vision()
        for r_i, r_name in enumerate(RESOURCE_TYPES):
            self.g_res_pref[i, r_i] = g.resource_preference.get(r_name, 0.25)
        self.g_innov[i] = g.problem_solving_strategy.get("innovation_rate", 0.3)
        self.g_analyt[i] = g.problem_solving_strategy.get("analytical_bias", 0.5)

        self.q_table[i].fill(0.0)
        self.ctx_max_q[i].fill(0.0)
        self.q_strength_sum[i] = 0.0
        for ctx_str, acts in lm.q_table.items():
            cid = CONTEXT_TO_INDEX.get(ctx_str)
            if cid is not None:
                cmax = 0.0
                for act_name, val in acts.items():
                    aid = ACTION_TO_INDEX.get(act_name)
                    if aid is not None:
                        fv = float(val)
                        self.q_table[i, cid, aid] = fv
                        if fv > cmax:
                            cmax = fv
                self.ctx_max_q[i, cid] = cmax
                self.q_strength_sum[i] += cmax

        self.total_updates[i] = lm.total_updates
        self.cum_reward[i] = lm.cumulative_reward
        self.recent_rew_ring[i].fill(0.0)
        for ri, rv in enumerate(lm.reward_history):
            self.recent_rew_ring[i, ri % 40] = float(rv)
        self.recent_rew_ptr[i] = len(lm.reward_history)

        self.mem_cap[i] = min(96, max(8, lm.memory_capacity))
        mems = list(lm.memories)
        self.mem_count[i] = min(len(mems), self.mem_cap[i])
        self.mem_ptr[i] = self.mem_count[i] % self.mem_cap[i]
        for mi, m in enumerate(mems[-self.mem_cap[i]:]):
            self.mem_ring[i, mi, 0] = float(m.tick)
            self.mem_ring[i, mi, 1] = float(CONTEXT_TO_INDEX.get(m.context, 0))
            self.mem_ring[i, mi, 2] = float(ACTION_TO_INDEX.get(m.action, 0))
            self.mem_ring[i, mi, 3] = float(m.reward)
            self.mem_ring[i, mi, 4] = float(m.x)
            self.mem_ring[i, mi, 5] = float(m.y)
            self.mem_outcome[i, mi] = OUTCOME_TO_INDEX.get(m.outcome, 0)

        spots = lm.knowledge_base.get("successful_resource_spots", [])
        self.spot_count[i] = len(spots)
        if spots:
            self.spot_xy[i, 0] = float(spots[-1]["x"])
            self.spot_xy[i, 1] = float(spots[-1]["y"])
        self.strat_count[i] = len(lm.knowledge_base.get("discovered_strategies", []))

    def sync_scalars_to_organisms(self, organisms: List[Any]) -> None:
        causes = (None, "starvation", "hazard", "senescence", "exhaustion")
        n = min(self.count, len(organisms))
        for i in range(n):
            o = organisms[i]
            o.age = int(self.age[i])
            o.status = STATUS_LABELS[int(self.status_idx[i])]
            o.current_objective = BEHAVIOURS[int(self.obj_idx[i])]
            o.x = float(self.x[i])
            o.y = float(self.y[i])
            o.z = float(self.z[i])
            o.vx = float(self.vx[i])
            o.vy = float(self.vy[i])
            o.heading = float(self.heading[i])
            o.energy = float(self.energy[i])
            o.health = float(self.health[i])
            o.hunger = float(self.hunger[i])
            o.last_reproduction_tick = int(self.last_repro_tick[i])
            o.resources_gathered = float(self.resources_gathered[i])
            o.cooperation_count = int(self.cooperation_count[i])
            o.experiment_count = int(self.experiment_count[i])
            o.tasks_solved = int(self.tasks_solved[i])
            if self.alive[i] == 0 and o.death_tick is None:
                o.death_tick = int(self.death_tick[i])
                o.death_cause = causes[int(self.death_cause_idx[i])]

    def sync_learning_to_organism(self, i: int, o: Any) -> None:
        lm: LearningModule = o.learning
        lm.cumulative_reward = float(self.cum_reward[i])
        lm.total_updates = int(self.total_updates[i])

        # Sync recent reward history
        lm.reward_history.clear()
        tu = int(self.total_updates[i])
        cnt_r = min(40, tu)
        start_r = max(0, tu - cnt_r)
        for k in range(start_r, tu):
            lm.reward_history.append(float(self.recent_rew_ring[i, k % 40]))

        # Sync episodic memories
        lm.memories.clear()
        cap = int(self.mem_cap[i])
        mc = int(self.mem_count[i])
        ptr = int(self.mem_ptr[i])
        start_m = (ptr - mc) % cap if mc == cap else 0
        for step_m in range(mc):
            slot = (start_m + step_m) % cap
            ctx_id = int(self.mem_ring[i, slot, 1])
            act_id = int(self.mem_ring[i, slot, 2])
            rew = float(self.mem_ring[i, slot, 3])
            lm.memories.append(
                MemoryEntry(
                    tick=int(self.mem_ring[i, slot, 0]),
                    context=INDEX_TO_CONTEXT[ctx_id] if 0 <= ctx_id < NUM_CONTEXTS else INDEX_TO_CONTEXT[0],
                    action=BEHAVIOURS[act_id] if 0 <= act_id < NUM_ACTIONS else "explore",
                    reward=rew,
                    x=float(self.mem_ring[i, slot, 4]),
                    y=float(self.mem_ring[i, slot, 5]),
                    outcome=OUTCOME_LABELS[int(self.mem_outcome[i, slot])],
                    importance=min(1.0, 0.25 + abs(rew) * 1.2),
                )
            )

        # Sync non-zero Q-rows
        qt = self.q_table[i]
        nonzero_rows = np.where(np.any(np.abs(qt) > 1e-6, axis=1))[0]
        lm.q_table.clear()
        for cid in nonzero_rows:
            ctx_str = INDEX_TO_CONTEXT[int(cid)]
            lm.q_table[ctx_str] = {BEHAVIOURS[a]: round(float(qt[cid, a]), 5) for a in range(NUM_ACTIONS)}

        if self.spot_count[i] > 0 and not lm.knowledge_base.get("successful_resource_spots"):
            lm.record_resource_spot(float(self.spot_xy[i, 0]), float(self.spot_xy[i, 1]), "biomass", 0.3)
        sc = int(self.strat_count[i])
        strats = lm.knowledge_base.setdefault("discovered_strategies", [])
        while len(strats) < sc:
            strats.append(f"heuristic_adaptive_{len(strats)}")
