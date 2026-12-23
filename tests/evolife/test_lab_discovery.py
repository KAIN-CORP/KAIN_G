"""Tests for Virtual Laboratory tasks and strict Discovery verification."""
from __future__ import annotations

from pathlib import Path
import numpy as np
from backend.engine.communication import CommunicationNetwork
from backend.engine.genetics import Genome
from backend.engine.organism import Organism
from backend.lab.tasks import VirtualLab
from backend.config import SecurityParams
from backend.lab.terminal_sandbox import TerminalSandbox


def test_discovery_verification_rejects_invalid_and_accepts_valid(tmp_path: Path):
    sb = TerminalSandbox(workspace_dir=tmp_path, security=SecurityParams(allow_terminal_execution=True))
    lab = VirtualLab(sb)

    bad = lab.submit_attempt("res_opt_01", "org_1", [0.8, 0.1, 0.1], tick=5)
    assert bad["verification_result"] is False
    assert lab.verified_count == 0

    good = lab.submit_attempt("res_opt_01", "org_1", [0.0, 1.0, 0.0], tick=6)
    assert good["verification_result"] is True
    assert lab.verified_count == 1

    math_bad = lab.submit_attempt("math_log_01", "org_2", 43, tick=7)
    assert math_bad["verification_result"] is False

    math_good = lab.submit_attempt("math_log_01", "org_2", 59, tick=8)
    assert math_good["verification_result"] is True


def test_programming_exercise_verified_in_isolated_sandbox(tmp_path: Path):
    sb = TerminalSandbox(workspace_dir=tmp_path, security=SecurityParams(allow_terminal_execution=True))
    lab = VirtualLab(sb)
    code = (
        "def solve(values, threshold):\n"
        "    out = []\n"
        "    running = 0.0\n"
        "    for i, v in enumerate(values):\n"
        "        if i > 0 and (v - (running / i)) > threshold:\n"
        "            out.append(i)\n"
        "        running += v\n"
        "    return out\n"
    )
    rec = lab.submit_attempt("prog_ex_01", "org_coder", code, tick=12, origin="user_guided")
    assert rec["verification_result"] is True


def test_collaborative_lineage_navigation_programming_and_social_sharing(tmp_path: Path):
    rng = np.random.default_rng(77)
    sb = TerminalSandbox(workspace_dir=tmp_path, security=SecurityParams(allow_terminal_execution=True))
    lab = VirtualLab(sb)
    comm = CommunicationNetwork()

    lead = Organism(Genome(exploration_tendency=0.4, problem_solving_strategy={"trial_persistence": 0.8, "imitation_weight": 0.6, "innovation_rate": 0.95, "analytical_bias": 0.95}), x=10.0, y=10.0, lineage_id="lin_alpha", organism_id="org_lead")
    peer1 = Organism(Genome.random(rng), x=11.0, y=10.5, lineage_id="lin_alpha", organism_id="org_peer1")
    peer2 = Organism(Genome.random(rng), x=11.5, y=11.0, lineage_id="lin_alpha", organism_id="org_peer2")

    # Collaborative navigation across attempts
    nav_verified = None
    for step in range(10):
        rec = lab.autonomous_navigation_experiment(
            lead_id=lead.id,
            lineage_id=lead.lineage_id,
            group_ids=[lead.id, peer1.id, peer2.id],
            analytical_bias=0.95,
            exploration_tendency=0.25,
            tick=20 + step,
            rng=rng,
        )
        if rec["verification_result"]:
            nav_verified = rec
            break

    assert nav_verified is not None
    assert nav_verified["origin"] == "evolutionary"
    assert len(nav_verified["discoverer_group"]) == 3

    # Share verified discovery over social network
    shared_to = lab.share_discovery_with_network(nav_verified, lead, [peer1, peer2], comm, tick=35)
    assert set(shared_to) == {peer1.id, peer2.id}
    assert len(nav_verified["sharing_history"]) == 1
    assert "nav_puz_01" in peer1.learning.knowledge_base["task_solutions"]
    assert comm.total_messages >= 1

    # Collaborative programming puzzle verified in isolated TerminalSandbox
    prog_verified = None
    for step in range(8):
        rec = lab.autonomous_programming_experiment(
            lead_id=lead.id,
            lineage_id=lead.lineage_id,
            group_ids=[lead.id, peer1.id, peer2.id],
            analytical_bias=0.95,
            innovation_rate=0.95,
            tick=40 + step,
            rng=rng,
        )
        if rec["verification_result"]:
            prog_verified = rec
            break

    assert prog_verified is not None
    assert prog_verified["origin"] == "evolutionary"
    assert "All hidden assertions passed" in prog_verified["verification_details"]


def test_dynamic_challenges_and_autonomous_pattern_math(tmp_path: Path):
    rng = np.random.default_rng(123)
    sb = TerminalSandbox(workspace_dir=tmp_path, security=SecurityParams(allow_terminal_execution=True))
    lab = VirtualLab(sb)

    # Dynamic pattern_recognition (cubic: n^3)
    pat_chal = lab.add_challenge(
        task_type="pattern_recognition",
        title="Cubic sequence",
        description="Predict next 2 cubes",
        conditions={"sequence": [1, 8, 27, 64, 125]},
        difficulty=3,
    )
    assert lab.submit_attempt(pat_chal["task_id"], "tester", [200, 300], tick=1)["verification_result"] is False
    assert lab.submit_attempt(pat_chal["task_id"], "tester", [216, 343], tick=2)["verification_result"] is True

    # Dynamic math_logic without hardcoded target
    math_chal = lab.add_challenge(
        task_type="math_logic",
        title="Prime > 30 mod 4 == 1",
        description="Smallest prime > 30 with p % 4 == 1",
        conditions={"min_p": 31, "mod4": 1, "twin_prime": False},
        difficulty=2,
    )
    assert lab.submit_attempt(math_chal["task_id"], "tester", 31, tick=3)["verification_result"] is False
    assert lab.submit_attempt(math_chal["task_id"], "tester", 37, tick=4)["verification_result"] is True

    # Custom programming_exercise with test_cases
    prog_chal = lab.add_challenge(
        task_type="programming_exercise",
        title="Sum positive",
        description="Implement sum_pos(nums)",
        conditions={
            "function_name": "sum_pos",
            "test_cases": [{"args": [[-2, 3, 5, -1]], "expected": 8}, {"args": [[]], "expected": 0}],
        },
        difficulty=2,
    )
    good_code = "def sum_pos(nums):\n    return sum(x for x in nums if x > 0)\n"
    assert lab.submit_attempt(prog_chal["task_id"], "tester", good_code, tick=5)["verification_result"] is True

    # Autonomous pattern & math solvers
    pat_ok = any(
        lab.autonomous_pattern_experiment("org_p", ["org_p", "org_q"], 0.95, 0.9, 10 + k, rng, task_id=pat_chal["task_id"])["verification_result"]
        for k in range(8)
    )
    assert pat_ok
    math_rec = lab.autonomous_math_experiment("org_m", ["org_m", "org_n"], 0.9, 0.9, 20, rng, task_id=math_chal["task_id"])
    assert math_rec["verification_result"] is True
