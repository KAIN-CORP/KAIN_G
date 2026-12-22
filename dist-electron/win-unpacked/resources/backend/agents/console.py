"""Creator Console natural-language command interpreter with transparent agent/tool audit trail."""
from __future__ import annotations

import json
import re
from typing import Any, Dict, List

from backend.agents.dev_agents import DevAgentOrchestrator
from backend.agents.llm_client import call_llm_chat, llm_is_configured
from backend.engine.simulation import SimulationEngine


class CreatorConsole:
    """Interprets natural-language commands against the live SimulationEngine and Lab."""

    def __init__(self, sim: SimulationEngine, dev_agents: DevAgentOrchestrator):
        self.sim = sim
        self.dev_agents = dev_agents

    def handle_query(self, query: str) -> Dict[str, Any]:
        q = query.strip()
        low = q.lower()
        trace: List[Dict[str, str]] = []

        # 1. Oldest organism
        if "oldest" in low:
            with self.sim.lock:
                alive = [o for o in self.sim.organisms if o.status != "deceased"]
                if not alive:
                    return {
                        "query": q,
                        "answer": "No living organisms remain in the ecosystem.",
                        "data": None,
                        "trace": [{"agent": "PopulationInspector", "tool": "organism_scan", "summary": "Checked 0 living organisms."}],
                    }
                oldest = max(alive, key=lambda o: o.age)
                self.sim.sync_organism_detail(oldest.id)
                detail = oldest.to_detail(self.sim.comm)
            trace.append({"agent": "CreatorOrchestrator", "tool": "intent_router", "summary": "Matched intent: query_oldest_organism"})
            trace.append({"agent": "PopulationInspector", "tool": "organism_scan", "summary": f"Inspected {len(alive)} living organisms; oldest is {oldest.id} (age {oldest.age} ticks)."})
            return {
                "query": q,
                "answer": (
                    f"Oldest living organism is `{oldest.id}` (Gen {oldest.generation}, age {oldest.age} ticks, "
                    f"lineage `{oldest.lineage_id}`, energy {oldest.energy:.2f}, health {oldest.health:.2f}, "
                    f"dominant trait `{oldest.genetics.dominant_trait()}`)."
                ),
                "data": {"organism": detail},
                "trace": trace,
            }

        # 1b. Fittest / strongest organism
        if "fittest" in low or ("best" in low and "organism" in low) or "strongest" in low:
            with self.sim.lock:
                self.sim.sync_all_organisms(include_learning=False)
                alive = [o for o in self.sim.organisms if o.status != "deceased"]
                if not alive:
                    return {
                        "query": q,
                        "answer": "No living organisms remain in the ecosystem.",
                        "data": None,
                        "trace": [{"agent": "PopulationInspector", "tool": "fitness_scan", "summary": "Checked 0 living organisms."}],
                    }
                fittest = max(alive, key=lambda o: o.fitness_estimate())
                self.sim.sync_organism_detail(fittest.id)
                detail = fittest.to_detail(self.sim.comm)
            trace.append({"agent": "CreatorOrchestrator", "tool": "intent_router", "summary": "Matched intent: query_fittest_organism"})
            trace.append({"agent": "PopulationInspector", "tool": "fitness_scan", "summary": f"Ranked {len(alive)} organisms; fittest is {fittest.id} (fitness={detail['fitness_estimate']:.3f})."})
            return {
                "query": q,
                "answer": (
                    f"Fittest living organism is `{fittest.id}` (Gen {fittest.generation}, fitness {detail['fitness_estimate']:.3f}, "
                    f"knowledge {fittest.knowledge_score:.2f}, offspring {fittest.offspring_count}, "
                    f"dominant trait `{fittest.genetics.dominant_trait()}`)."
                ),
                "data": {"organism": detail},
                "trace": trace,
            }

        # 2. Compare generations
        gen_nums = [int(m) for m in re.findall(r"\b(\d+)\b", low)]
        if "compare" in low and ("generation" in low or "gen" in low) and len(gen_nums) >= 2:
            g1, g2 = gen_nums[0], gen_nums[1]
            with self.sim.lock:
                comp = self.sim.evolution.compare_generations(g1, g2)
            trace.append({"agent": "CreatorOrchestrator", "tool": "intent_router", "summary": f"Matched intent: compare_generations({g1}, {g2})"})
            trace.append({"agent": "EvolutionAnalyst", "tool": "generation_history_lookup", "summary": f"Retrieved stored statistics for generations {g1} and {g2}."})
            if not comp.get("available"):
                known = comp.get("known_generations", [])
                return {
                    "query": q,
                    "answer": f"Generations {g1} and/or {g2} do not yet have recorded population snapshots. Available generations: {known}.",
                    "data": comp,
                    "trace": trace,
                }
            top_shifts = sorted(comp["trait_deltas"].items(), key=lambda kv: -abs(kv[1]))[:4]
            shift_txt = ", ".join(f"{k}: {v:+.4f}" for k, v in top_shifts)
            return {
                "query": q,
                "answer": f"Comparison Gen {g1} vs Gen {g2} — largest mean trait shifts: {shift_txt}.",
                "data": comp,
                "trace": trace,
            }

        # 3. Most successful resource-gathering strategy
        if ("resource" in low or "gathering" in low or "strategy" in low) and ("best" in low or "successful" in low or "most" in low):
            with self.sim.lock:
                alive = [o for o in self.sim.organisms if o.status != "deceased"]
                top = sorted(alive, key=lambda o: o.resources_gathered, reverse=True)[:5]
                summary_rows = [
                    {
                        "id": o.id,
                        "generation": o.generation,
                        "resources_gathered": round(o.resources_gathered, 2),
                        "preferred_resource": max(o.genetics.resource_preference.items(), key=lambda kv: kv[1])[0],
                        "energy_efficiency": o.genetics.energy_efficiency,
                        "movement_speed": o.genetics.movement_speed,
                        "knowledge_score": o.knowledge_score,
                    }
                    for o in top
                ]
            trace.append({"agent": "CreatorOrchestrator", "tool": "intent_router", "summary": "Matched intent: top_resource_strategy"})
            trace.append({"agent": "EcologyAnalyst", "tool": "foraging_leaderboard", "summary": f"Ranked top {len(summary_rows)} gatherers across {len(alive)} organisms."})
            if not summary_rows:
                return {"query": q, "answer": "No living organisms available.", "data": None, "trace": trace}
            best = summary_rows[0]
            return {
                "query": q,
                "answer": (
                    f"Top gatherer `{best['id']}` (Gen {best['generation']}) harvested {best['resources_gathered']} units, "
                    f"specializing in `{best['preferred_resource']}` with energy_efficiency={best['energy_efficiency']:.2f} "
                    f"and knowledge_score={best['knowledge_score']:.2f}."
                ),
                "data": {"top_gatherers": summary_rows},
                "trace": trace,
            }

        # 4. Give a new mathematical / pattern / lab challenge
        if ("challenge" in low or "puzzle" in low or "task" in low) and ("give" in low or "new" in low or "create" in low or "add" in low):
            with self.sim.lock:
                if "pattern" in low or "sequence" in low:
                    a = 1 + (self.sim.world.tick % 5)
                    b = 2 + (len(self.sim.lab.tasks) % 4)
                    seq = [a * (n * n) + b * n for n in range(1, 7)]
                    exp = [a * (n * n) + b * n for n in range(7, 9)]
                    chal = self.sim.lab.add_challenge(
                        task_type="pattern_recognition",
                        title=f"Dynamic Quadratic Sequence #{len(self.sim.lab.tasks) + 1}",
                        description=f"Predict the next 2 numbers in the sequence: {seq}.",
                        conditions={"sequence": seq, "expected": exp},
                        difficulty=2,
                        origin="user_guided",
                        created_tick=self.sim.world.tick,
                    )
                else:
                    # Generate deterministic new modular math challenge
                    base = 30 + (self.sim.world.tick % 40)
                    p = base + 1
                    while True:
                        if p > 1 and all(p % d != 0 for d in range(2, int(p ** 0.5) + 1)) and (p % 4 == 1):
                            break
                        p += 1
                    chal = self.sim.lab.add_challenge(
                        task_type="math_logic",
                        title=f"Dynamic Prime Congruence #{len(self.sim.lab.tasks) + 1}",
                        description=f"Find the smallest prime p > {base} such that p % 4 == 1.",
                        conditions={"min_p": base + 1, "mod4": 1, "target": p},
                        difficulty=3,
                        origin="user_guided",
                        created_tick=self.sim.world.tick,
                    )
            trace.append({"agent": "CreatorOrchestrator", "tool": "intent_router", "summary": "Matched intent: create_lab_challenge"})
            trace.append({"agent": "LabDirector", "tool": "virtual_lab.add_challenge", "summary": f"Registered challenge {chal['task_id']} in Technology Lab."})
            return {
                "query": q,
                "answer": f"Created new challenge `{chal['title']}` (`{chal['task_id']}`): {chal['description']}",
                "data": {"challenge": chal},
                "trace": trace,
            }

        # 5. Discoveries query
        if "discover" in low:
            with self.sim.lock:
                all_d = list(self.sim.lab.discoveries)
                verified = [d for d in all_d if d["verification_result"]]
            trace.append({"agent": "CreatorOrchestrator", "tool": "intent_router", "summary": "Matched intent: query_discoveries"})
            trace.append({"agent": "DiscoveryArchivist", "tool": "discovery_registry_scan", "summary": f"Found {len(verified)} verified discoveries out of {len(all_d)} total attempts."})
            return {
                "query": q,
                "answer": f"Discovery Registry holds {len(verified)} verified discoveries out of {len(all_d)} total laboratory attempts.",
                "data": {"verified": verified[-10:], "total_attempts": len(all_d)},
                "trace": trace,
            }

        # 5b. Lineage leaderboard
        if "lineage" in low or "family" in low:
            from collections import Counter
            with self.sim.lock:
                alive = [o for o in self.sim.organisms if o.status != "deceased"]
                counts = Counter(o.lineage_id for o in alive)
                top_lin = counts.most_common(6)
            trace.append({"agent": "CreatorOrchestrator", "tool": "intent_router", "summary": "Matched intent: query_lineages"})
            trace.append({"agent": "EvolutionAnalyst", "tool": "lineage_census", "summary": f"Aggregated {len(counts)} active lineages across {len(alive)} organisms."})
            summary_txt = ", ".join(f"{lid} ({cnt})" for lid, cnt in top_lin) or "none"
            return {
                "query": q,
                "answer": f"Top active lineages across {len(alive)} living organisms: {summary_txt}.",
                "data": {"top_lineages": [{"lineage_id": lid, "count": cnt} for lid, cnt in top_lin]},
                "trace": trace,
            }

        # 5c. Social network & communication query
        if "social" in low or "network" in low or "group" in low or "communicat" in low:
            with self.sim.lock:
                net = self.sim.comm.network_snapshot(max_edges=25)
            trace.append({"agent": "CreatorOrchestrator", "tool": "intent_router", "summary": "Matched intent: query_social_network"})
            trace.append({"agent": "SociologyAnalyst", "tool": "communication_snapshot", "summary": f"Scanned {net['active_edge_count']} social edges and {len(net['active_groups'])} cooperative groups."})
            return {
                "query": q,
                "answer": (
                    f"Social network currently tracks {net['active_edge_count']} affinity edges, "
                    f"{len(net['active_groups'])} active cooperative groups, and {net['total_messages']} structured messages."
                ),
                "data": net,
                "trace": trace,
            }

        # 5d. Environmental perturbation via console
        if any(w in low for w in ("trigger ", "set weather", "set pressure", "selection pressure")):
            from backend.engine.world import SELECTION_PRESSURES, WEATHERS
            changed: List[str] = []
            with self.sim.lock:
                for w in WEATHERS:
                    if w in low:
                        self.sim.world.weather = w
                        changed.append(f"weather={w}")
                for p in SELECTION_PRESSURES:
                    if p in low or p.replace("_", " ") in low:
                        self.sim.world.selection_pressure = p
                        changed.append(f"selection_pressure={p}")
            if changed:
                trace.append({"agent": "CreatorOrchestrator", "tool": "intent_router", "summary": "Matched intent: environment_perturb"})
                trace.append({"agent": "EnvironmentController", "tool": "world.perturb", "summary": f"Applied {', '.join(changed)}."})
                return {
                    "query": q,
                    "answer": f"Updated ecosystem environment: {', '.join(changed)}.",
                    "data": {"applied": changed},
                    "trace": trace,
                }

        # 6. Build an application via Dev Agent subsystem
        if "build" in low and ("app" in low or "application" in low or "program" in low):
            result = self.dev_agents.build_application(prompt=q, app_name="console_requested_app")
            trace.append({"agent": "CreatorOrchestrator", "tool": "intent_router", "summary": "Matched intent: dev_agent_build_application"})
            trace.extend(result["trace"])
            return {
                "query": q,
                "answer": (
                    f"Development Agents generated `{result['app_name']}` in isolated lab workspace "
                    f"(files: {', '.join(result['files'])}; isolated test suite passed={result['test_passed']})."
                ),
                "data": result,
                "trace": trace,
            }

        # 7. Grounded LLM reasoning (if configured) with deterministic ecosystem summary fallback
        snap = self.sim.dashboard_snapshot()
        if llm_is_configured():
            compact_ctx = {
                "tick": snap["tick"],
                "day": snap["day"],
                "season": snap["season"],
                "weather": snap["weather"],
                "selection_pressure": snap["selection_pressure"],
                "population": snap["population"],
                "genetics_diversity": snap["genetics"]["diversity_index"],
                "learning": snap["learning"],
                "society": snap["society"],
                "discoveries": {
                    "total_attempts": snap["discoveries"]["total_attempts"],
                    "verified_count": snap["discoveries"]["verified_count"],
                },
                "resources": snap["resources"],
                "spatial": snap["spatial"],
            }
            llm_res = call_llm_chat(
                system_prompt=(
                    "You are the PROJECT EVOLIFE Creator Console analyst. Answer the user's question in 2-4 concise "
                    "sentences using ONLY the provided live telemetry JSON. Never invent metrics or claim sentience."
                ),
                user_prompt=f"Question: {q}\nLive telemetry:\n{json.dumps(compact_ctx)}",
                max_tokens=220,
                temperature=0.2,
                timeout=8.0,
            )
            if llm_res:
                trace.append({"agent": "CreatorOrchestrator", "tool": f"llm_analyst:{llm_res['model']}", "summary": "Synthesized grounded response from live telemetry."})
                return {
                    "query": q,
                    "answer": llm_res["text"],
                    "data": {"snapshot": snap, "mode": "llm"},
                    "trace": trace,
                }

        trace.append({"agent": "CreatorOrchestrator", "tool": "dashboard_snapshot", "summary": "Returned current ecosystem telemetry summary (deterministic fallback)."})
        return {
            "query": q,
            "answer": (
                f"Tick {snap['tick']} (Day {snap['day']}, {snap['season']}, weather={snap['weather']}): "
                f"{snap['population']['alive']} living organisms, max generation {snap['population']['max_generation']}, "
                f"genetic diversity={snap['genetics']['diversity_index']}, verified discoveries={snap['discoveries']['verified_count']}."
            ),
            "data": {"snapshot": snap, "mode": "deterministic_fallback"},
            "trace": trace,
        }
