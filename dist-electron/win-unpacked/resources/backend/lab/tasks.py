"""Virtual Laboratory: Verifiable tasks, challenge generator, and Discovery Registry."""
from __future__ import annotations

import math
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
import numpy as np

from backend.lab.terminal_sandbox import TerminalSandbox


TASK_CATALOG: List[Dict[str, Any]] = [
    {
        "task_id": "res_opt_01",
        "task_type": "resource_optimization",
        "title": "Patch Yield Optimization",
        "difficulty": 1,
        "description": "Select the optimal harvest allocation weights [w_biomass, w_crystal, w_water] summing to <= 1.0 that maximizes net energy yield.",
        "conditions": {"yields": [3.2, 5.0, 2.1], "costs": [0.4, 1.5, 0.2], "max_weight": 1.0},
    },
    {
        "task_id": "nav_puz_01",
        "task_type": "navigation_puzzle",
        "title": "Hazard-Free Corridor Pathing",
        "difficulty": 2,
        "description": "Find a valid orthogonal path from (0,0) to (4,4) avoiding obstacle cells {(1,0),(1,1),(3,2),(3,3),(2,4)} in <= 10 steps.",
        "conditions": {"grid": 5, "start": [0, 0], "goal": [4, 4], "obstacles": [[1, 0], [1, 1], [3, 2], [3, 3], [2, 4]], "max_steps": 10},
    },
    {
        "task_id": "pat_rec_01",
        "task_type": "pattern_recognition",
        "title": "Second-Order Sequence Prediction",
        "difficulty": 2,
        "description": "Predict the next 2 numbers in the sequence: [2, 6, 12, 20, 30, 42, ?, ?].",
        "conditions": {"sequence": [2, 6, 12, 20, 30, 42]},
    },
    {
        "task_id": "math_log_01",
        "task_type": "math_logic",
        "title": "Modular Prime Constraint",
        "difficulty": 3,
        "description": "Find the smallest prime p > 20 such that p % 4 == 3 and (p + 2) is also prime.",
        "conditions": {"min_p": 21, "mod4": 3, "twin_prime": True},
    },
    {
        "task_id": "prog_ex_01",
        "task_type": "programming_exercise",
        "title": "Implement Moving-Average Anomaly Detector",
        "difficulty": 3,
        "description": "Write Python function `solve(values, threshold)` returning indices where values[i] exceeds the running mean of all prior values by > threshold.",
        "conditions": {"function_name": "solve"},
    },
]


class VirtualLab:
    """Evaluates organism & agent task attempts with strict deterministic verification."""

    def __init__(self, sandbox: TerminalSandbox):
        self.sandbox = sandbox
        self.discoveries: List[Dict[str, Any]] = []
        self.tasks: List[Dict[str, Any]] = list(TASK_CATALOG)
        self.attempt_count: int = 0
        self.verified_count: int = 0
        # Incremental collaborative progress & penalty pheromone map per lineage
        self.lineage_nav_progress: Dict[str, List[List[int]]] = {}
        self.lineage_dead_ends: Dict[str, set] = {}
        self.lineage_cell_penalties: Dict[str, Dict[Tuple[int, int], float]] = {}

    def add_challenge(
        self,
        task_type: str,
        title: str,
        description: str,
        conditions: Dict[str, Any],
        difficulty: int = 2,
        origin: str = "user_guided",
        created_tick: int = 0,
    ) -> Dict[str, Any]:
        task = {
            "task_id": f"chal_{uuid.uuid4().hex[:8]}",
            "task_type": task_type,
            "title": title,
            "difficulty": difficulty,
            "description": description,
            "conditions": conditions,
            "origin": origin,
            "created_tick": int(created_tick),
        }
        self.tasks.append(task)
        return task

    def verify_solution(self, task_id: str, proposed_solution: Any) -> Tuple[bool, str, float]:
        """Strictly verify a proposed solution. Returns (passed, details, reproducibility_score)."""
        task = next((t for t in self.tasks if t["task_id"] == task_id), None)
        if not task:
            return False, f"Unknown task_id '{task_id}'", 0.0

        ttype = task["task_type"]
        cond = task["conditions"]

        if ttype == "resource_optimization":
            if not isinstance(proposed_solution, (list, tuple)) or len(proposed_solution) != 3:
                return False, "Expected 3 numeric weights [w1, w2, w3].", 0.0
            try:
                w = [float(x) for x in proposed_solution]
            except (TypeError, ValueError):
                return False, "Non-numeric weights.", 0.0
            if any(x < 0 for x in w) or sum(w) > cond["max_weight"] + 1e-6:
                return False, "Weights must be >= 0 and sum <= 1.0.", 0.0
            net = sum(w[i] * (cond["yields"][i] - cond["costs"][i]) for i in range(3))
            opt = max(y - c for y, c in zip(cond["yields"], cond["costs"]))
            passed = net >= opt * 0.92
            return passed, f"Net yield {net:.3f} vs theoretical optimum {opt:.3f}.", 1.0 if passed else 0.0

        if ttype == "navigation_puzzle":
            if not isinstance(proposed_solution, list) or len(proposed_solution) < 2:
                return False, "Expected list of [x, y] waypoints.", 0.0
            obs = {tuple(p) for p in cond["obstacles"]}
            g = cond["grid"]
            if tuple(proposed_solution[0]) != tuple(cond["start"]) or tuple(proposed_solution[-1]) != tuple(cond["goal"]):
                return False, "Path must begin at start and end at goal.", 0.0
            if len(proposed_solution) - 1 > cond["max_steps"]:
                return False, f"Path exceeds max_steps={cond['max_steps']}.", 0.0
            for idx, pt in enumerate(proposed_solution):
                tpt = tuple(pt)
                if not (0 <= tpt[0] < g and 0 <= tpt[1] < g) or tpt in obs:
                    return False, f"Invalid or obstacle cell {tpt}.", 0.0
                if idx > 0:
                    prev = tuple(proposed_solution[idx - 1])
                    if abs(tpt[0] - prev[0]) + abs(tpt[1] - prev[1]) != 1:
                        return False, f"Non-orthogonal step {prev} -> {tpt}.", 0.0
            return True, f"Valid obstacle-free path in {len(proposed_solution) - 1} steps.", 1.0

        if ttype == "pattern_recognition":
            seq = cond.get("sequence", [])
            expected = cond.get("expected")
            if expected is None:
                expected = self._extrapolate_sequence(seq, count=2)
            if not isinstance(proposed_solution, list) or len(proposed_solution) != len(expected):
                return False, f"Expected {len(expected)} predicted terms.", 0.0
            try:
                cand = [int(round(float(x))) for x in proposed_solution]
            except (TypeError, ValueError):
                return False, "Non-numeric sequence prediction.", 0.0
            passed = cand == [int(x) for x in expected]
            return passed, f"Expected {expected}, got {cand}.", 1.0 if passed else 0.0

        if ttype == "math_logic":
            try:
                val = int(proposed_solution)
            except (TypeError, ValueError):
                return False, "Expected integer prime.", 0.0
            if "target" in cond:
                passed = val == int(cond["target"])
                return passed, f"Expected {cond['target']}, got {val}.", 1.0 if passed else 0.0
            target = self._solve_prime_constraint(
                min_p=int(cond.get("min_p", 21)),
                mod4=cond.get("mod4"),
                twin_prime=bool(cond.get("twin_prime", False)),
            )
            passed = val == target
            return passed, f"Checked prime constraint: expected {target}, got {val}.", 1.0 if passed else 0.0

        if ttype == "programming_exercise":
            fn_name = str(cond.get("function_name", "solve"))
            if not isinstance(proposed_solution, str) or f"def {fn_name}" not in proposed_solution:
                return False, f"Expected Python source defining `{fn_name}(...)`.", 0.0
            custom_cases = cond.get("test_cases")
            if isinstance(custom_cases, list) and custom_cases:
                asserts = "\n".join(
                    f"assert {fn_name}(*{repr(tc['args'])}) == {repr(tc['expected'])}"
                    for tc in custom_cases
                )
            else:
                asserts = (
                    "assert solve([10, 10, 10, 20, 11], 5) == [3]\n"
                    "assert solve([1, 2, 3, 10], 4) == [3]\n"
                    "assert solve([], 1) == []"
                )
            harness = proposed_solution + "\n" + asserts + "\nprint('VERIFIED_OK')\n"
            res = self.sandbox.execute_python(harness, filename="verify_solve.py")
            passed = res["ok"] and "VERIFIED_OK" in res["stdout"]
            details = "All hidden assertions passed in isolated sandbox." if passed else (res["stderr"] or "Assertion failure")
            return passed, details, 1.0 if passed else 0.0

        return False, f"Unsupported task_type '{ttype}'.", 0.0

    @staticmethod
    def _is_prime(n: int) -> bool:
        if n < 2:
            return False
        for d in range(2, math.isqrt(n) + 1):
            if n % d == 0:
                return False
        return True

    @classmethod
    def _solve_prime_constraint(cls, min_p: int, mod4: Optional[int] = None, twin_prime: bool = False) -> int:
        p = max(2, int(min_p))
        while True:
            if cls._is_prime(p):
                if (mod4 is None or (p % 4 == int(mod4))) and (not twin_prime or cls._is_prime(p + 2)):
                    return p
            p += 1

    @staticmethod
    def _extrapolate_sequence(seq: List[float], count: int = 2) -> List[int]:
        if not seq:
            return [0] * count
        layers: List[List[float]] = [list(seq)]
        while len(layers[-1]) > 1 and any(abs(v - layers[-1][0]) > 1e-9 for v in layers[-1]):
            prev = layers[-1]
            layers.append([prev[i + 1] - prev[i] for i in range(len(prev) - 1)])
            if len(layers) >= 6:
                break
        for _ in range(count):
            layers[-1].append(layers[-1][-1])
            for li in range(len(layers) - 2, -1, -1):
                layers[li].append(layers[li][-1] + layers[li + 1][-1])
        return [int(round(v)) for v in layers[0][-count:]]

    def pick_autonomous_task(self, rng: np.random.Generator) -> Dict[str, Any]:
        """Select among catalog and user-created tasks, giving extra weight to newly added challenges."""
        if len(self.tasks) > len(TASK_CATALOG) and float(rng.random()) < 0.35:
            return self.tasks[int(rng.integers(len(TASK_CATALOG), len(self.tasks)))]
        return self.tasks[int(rng.integers(0, len(self.tasks)))]

    def submit_attempt(
        self,
        task_id: str,
        discoverer_id: str,
        proposed_solution: Any,
        tick: int,
        origin: str = "evolutionary",
        discoverer_group: Optional[List[str]] = None,
        experimental_conditions: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        self.attempt_count += 1
        passed, details, repro = self.verify_solution(task_id, proposed_solution)
        if passed:
            self.verified_count += 1

        record = {
            "discovery_id": f"disc_{tick}_{uuid.uuid4().hex[:6]}",
            "task_id": task_id,
            "discoverer_id": discoverer_id,
            "discoverer_group": list(discoverer_group or [discoverer_id]),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "tick": tick,
            "experimental_conditions": experimental_conditions or {"task_id": task_id},
            "proposed_solution": proposed_solution,
            "verification_result": passed,
            "verification_details": details,
            "reproducibility_score": repro,
            "sharing_history": [],
            "origin": origin,
        }
        self.discoveries.append(record)
        if len(self.discoveries) > 500:
            self.discoveries = self.discoveries[-500:]
        return record

    def autonomous_organism_experiment(
        self,
        organism_id: str,
        analytical_bias: float,
        innovation_rate: float,
        knowledge_score: float,
        tick: int,
        rng: np.random.Generator,
        task_id: str = "res_opt_01",
    ) -> Optional[Dict[str, Any]]:
        """
        Let an organism genuinely attempt a parameterized resource optimization task
        using its evolved/learned parameters. Only passes if its candidate satisfies verification.
        """
        task = next((t for t in self.tasks if t["task_id"] == task_id), self.tasks[0])
        cond = task["conditions"]
        yields = cond.get("yields", [3.2, 5.0, 2.1])
        costs = cond.get("costs", [0.4, 1.5, 0.2])
        nets = [y - c for y, c in zip(yields, costs)]
        best_idx = max(range(len(nets)), key=lambda idx: nets[idx])

        noise_scale = max(0.04, 0.35 * (1.0 - 0.6 * analytical_bias) * (1.0 - min(0.4, knowledge_score * 0.05)))
        centers = [0.12 * (1.0 - analytical_bias) + 0.05 * innovation_rate for _ in nets]
        centers[best_idx] = 0.75 + 0.25 * analytical_bias
        raw = np.array([abs(float(rng.normal(c, noise_scale))) for c in centers])
        s = float(raw.sum()) or 1.0
        max_w = float(cond.get("max_weight", 1.0))
        candidate = [round(float((v / s) * max_w), 3) for v in raw]
        return self.submit_attempt(
            task_id=task["task_id"],
            discoverer_id=organism_id,
            proposed_solution=candidate,
            tick=tick,
            origin="evolutionary",
            experimental_conditions={"mode": "autonomous_trial", "noise_scale": round(noise_scale, 3)},
        )

    def autonomous_pattern_experiment(
        self,
        lead_id: str,
        group_ids: List[str],
        analytical_bias: float,
        innovation_rate: float,
        tick: int,
        rng: np.random.Generator,
        task_id: str = "pat_rec_01",
    ) -> Dict[str, Any]:
        """Organisms attempt finite-difference sequence inference; noisy mutations test non-trivial errors."""
        task = next((t for t in self.tasks if t["task_id"] == task_id), self.tasks[2])
        seq = task["conditions"].get("sequence", [2, 6, 12, 20, 30, 42])
        collab_bonus = min(0.25, 0.08 * max(0, len(group_ids) - 1))
        accuracy = min(0.95, 0.25 + 0.50 * analytical_bias + 0.15 * innovation_rate + collab_bonus)

        exact = self._extrapolate_sequence(seq, count=len(task["conditions"].get("expected", [0, 0])))
        if float(rng.random()) < accuracy:
            candidate = exact
        else:
            # Imperfect first-order linear extrapolation instead of second-order
            d1 = seq[-1] - seq[-2] if len(seq) >= 2 else 1
            candidate = [int(seq[-1] + d1 * (k + 1)) for k in range(len(exact))]

        return self.submit_attempt(
            task_id=task["task_id"],
            discoverer_id=lead_id,
            discoverer_group=group_ids or [lead_id],
            proposed_solution=candidate,
            tick=tick,
            origin="evolutionary",
            experimental_conditions={"mode": "autonomous_pattern_inference", "accuracy_prob": round(accuracy, 3)},
        )

    def autonomous_math_experiment(
        self,
        lead_id: str,
        group_ids: List[str],
        analytical_bias: float,
        innovation_rate: float,
        tick: int,
        rng: np.random.Generator,
        task_id: str = "math_log_01",
    ) -> Dict[str, Any]:
        """Bounded prime congruence search whose search horizon scales with analytical bias & group collaboration."""
        task = next((t for t in self.tasks if t["task_id"] == task_id), self.tasks[3])
        cond = task["conditions"]
        min_p = int(cond.get("min_p", 21))
        mod4 = cond.get("mod4")
        twin_prime = bool(cond.get("twin_prime", False))

        search_budget = int(12 + 45 * analytical_bias + 25 * innovation_rate + 18 * max(0, len(group_ids) - 1))
        found: Optional[int] = None
        for p in range(max(2, min_p), min_p + search_budget + 1):
            if self._is_prime(p):
                if (mod4 is None or p % 4 == int(mod4)) and (not twin_prime or self._is_prime(p + 2)):
                    found = p
                    break
        if found is None:
            # Fallback imperfect candidate (first prime > min_p matching mod4 without twin check)
            for p in range(max(2, min_p), min_p + search_budget + 20):
                if self._is_prime(p) and (mod4 is None or p % 4 == int(mod4)):
                    found = p
                    break
        candidate = int(found if found is not None else min_p + int(rng.integers(1, 15)))

        return self.submit_attempt(
            task_id=task["task_id"],
            discoverer_id=lead_id,
            discoverer_group=group_ids or [lead_id],
            proposed_solution=candidate,
            tick=tick,
            origin="evolutionary",
            experimental_conditions={"mode": "autonomous_prime_search", "search_budget": search_budget},
        )

    def autonomous_navigation_experiment(
        self,
        lead_id: str,
        lineage_id: str,
        group_ids: List[str],
        analytical_bias: float,
        exploration_tendency: float,
        tick: int,
        rng: np.random.Generator,
        task_id: str = "nav_puz_01",
    ) -> Dict[str, Any]:
        """
        Collaborative multi-step grid navigation experiment.
        Lineages accumulate partial obstacle-free prefixes across attempts and refine them
        with heuristic + exploratory moves until reaching the goal or hitting step limits.
        """
        task = next((t for t in self.tasks if t["task_id"] == task_id), self.tasks[1])
        cond = task["conditions"]
        grid_n = int(cond["grid"])
        start = list(cond["start"])
        goal = list(cond["goal"])
        obstacles = {tuple(p) for p in cond["obstacles"]}
        max_steps = int(cond["max_steps"])

        penalties = self.lineage_cell_penalties.setdefault(lineage_id, {})
        path = [list(start)]
        visited = {tuple(start)}
        collab_bonus = min(0.25, 0.08 * max(0, len(group_ids) - 1))
        heuristic_weight = min(0.95, 0.40 + 0.45 * analytical_bias + collab_bonus)

        iters = 0
        while len(path) - 1 < max_steps and path[-1] != goal and iters < max_steps * 4:
            iters += 1
            cx, cy = path[-1]
            candidates = []
            for dx, dy in ((1, 0), (0, 1), (-1, 0), (0, -1)):
                nx, ny = cx + dx, cy + dy
                if 0 <= nx < grid_n and 0 <= ny < grid_n and (nx, ny) not in obstacles and (nx, ny) not in visited:
                    dist_goal = abs(goal[0] - nx) + abs(goal[1] - ny) + penalties.get((nx, ny), 0.0)
                    candidates.append((dist_goal, [nx, ny]))
            if not candidates:
                if len(path) > 1:
                    cul = tuple(path.pop())
                    visited.add(cul)
                    continue
                break
            candidates.sort(key=lambda item: item[0])
            best_d = candidates[0][0]
            tied_best = [c[1] for c in candidates if c[0] == best_d]
            if len(candidates) > 1 and float(rng.random()) > heuristic_weight * (1.0 - 0.25 * exploration_tendency):
                chosen = candidates[int(rng.integers(0, len(candidates)))][1]
            else:
                chosen = tied_best[int(rng.integers(0, len(tied_best)))]
            path.append(chosen)
            visited.add(tuple(chosen))

        # Spatial shortcut pruning on completed paths
        if path[-1] == goal:
            idx_a = 0
            while idx_a < len(path) - 2:
                shortened = False
                for idx_b in range(len(path) - 1, idx_a + 1, -1):
                    if abs(path[idx_a][0] - path[idx_b][0]) + abs(path[idx_a][1] - path[idx_b][1]) == 1:
                        path = path[: idx_a + 1] + path[idx_b:]
                        shortened = True
                        break
                if not shortened:
                    idx_a += 1

        # Collaborative lineage feedback: if attempt failed to reach goal, deposit avoidance penalty
        # on the deceptive early branch so subsequent attempts pivot around obstacle traps.
        if path[-1] == goal:
            self.lineage_nav_progress[lineage_id] = [list(pt) for pt in path]
        else:
            for pt in path[2 : max(3, len(path) // 2 + 1)]:
                tpt = (pt[0], pt[1])
                penalties[tpt] = penalties.get(tpt, 0.0) + 3.0

        return self.submit_attempt(
            task_id=task["task_id"],
            discoverer_id=lead_id,
            discoverer_group=group_ids or [lead_id],
            proposed_solution=path,
            tick=tick,
            origin="evolutionary",
            experimental_conditions={
                "mode": "collaborative_navigation",
                "lineage_id": lineage_id,
                "group_size": len(group_ids),
                "heuristic_weight": round(heuristic_weight, 3),
            },
        )

    def autonomous_programming_experiment(
        self,
        lead_id: str,
        lineage_id: str,
        group_ids: List[str],
        analytical_bias: float,
        innovation_rate: float,
        tick: int,
        rng: np.random.Generator,
        task_id: str = "prog_ex_01",
    ) -> Dict[str, Any]:
        """
        Evolutionary code-gene assembly & isolated sandbox verification for programming_exercise.
        Organisms recombine candidate condition & accumulator expressions and verify in TerminalSandbox.
        """
        collab_boost = min(0.3, 0.1 * max(0, len(group_ids) - 1))
        skill = min(0.95, 0.45 * analytical_bias + 0.35 * innovation_rate + collab_boost)

        # Evolutionary code-gene variants (must genuinely pass TerminalSandbox assertions)
        cond_genes = [
            "i > 0 and (v - (running / i)) > threshold",
            "i > 0 and (v - (running / (i + 1))) > threshold",
            "i >= 0 and v > threshold",
            "i > 0 and (v - running) > threshold",
        ]
        # Higher analytical + collaborative skill biases toward well-formed baseline index checks,
        # while still permitting exploratory/faulty mutations
        if float(rng.random()) < skill:
            cond_expr = cond_genes[0]
        else:
            cond_expr = cond_genes[int(rng.integers(0, len(cond_genes)))]

        acc_genes = ["running += v", "running = running + v", "running = v"]
        acc_expr = acc_genes[0] if float(rng.random()) < (0.35 + 0.6 * skill) else acc_genes[int(rng.integers(0, len(acc_genes)))]

        candidate_code = (
            "def solve(values, threshold):\n"
            "    out = []\n"
            "    running = 0.0\n"
            "    for i, v in enumerate(values):\n"
            f"        if {cond_expr}:\n"
            "            out.append(i)\n"
            f"        {acc_expr}\n"
            "    return out\n"
        )

        return self.submit_attempt(
            task_id=task_id,
            discoverer_id=lead_id,
            discoverer_group=group_ids or [lead_id],
            proposed_solution=candidate_code,
            tick=tick,
            origin="evolutionary",
            experimental_conditions={
                "mode": "collaborative_programming",
                "lineage_id": lineage_id,
                "group_size": len(group_ids),
                "skill_score": round(skill, 3),
            },
        )

    @staticmethod
    def share_discovery_with_network(
        record: Dict[str, Any],
        sender: Any,
        peers: List[Any],
        comm: Any,
        tick: int,
    ) -> List[str]:
        """Propagate a verified discovery across the organism's social network."""
        if not record.get("verification_result") or not peers:
            return []
        peer_ids = [p.id for p in peers[:6] if getattr(p, "status", "active") != "deceased"]
        if not peer_ids:
            return []

        comm.send_message(
            tick=tick,
            sender_id=sender.id,
            receiver_ids=peer_ids,
            topic="knowledge_share",
            payload={
                "discovery_id": record["discovery_id"],
                "task_id": record["task_id"],
                "origin": record["origin"],
            },
            convention_token=sender.signal_tokens.get("knowledge_share", "sig_k_0"),
        )
        for peer in peers[:6]:
            if getattr(peer, "status", "active") == "deceased":
                continue
            key = (min(sender.id, peer.id), max(sender.id, peer.id))
            comm.social_edges[key] = min(10.0, comm.social_edges[key] + 0.35)
            if record["task_id"] not in peer.learning.knowledge_base["task_solutions"]:
                peer.learning.knowledge_base["task_solutions"][record["task_id"]] = record["proposed_solution"]

        share_event = {
            "tick": tick,
            "from_id": sender.id,
            "to_ids": peer_ids,
            "task_id": record["task_id"],
        }
        record.setdefault("sharing_history", []).append(share_event)
        return peer_ids
