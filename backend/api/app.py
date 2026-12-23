"""FastAPI application and WebSocket telemetry stream for PROJECT EVOLIFE."""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Dict, List, Optional
import httpx
from fastapi import FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.agents.console import CreatorConsole
from backend.agents.dev_agents import DevAgentOrchestrator
from backend.agents.permissions import PermissionGate
from backend.agents.voice import VoiceNarrator
from backend.api.local_access import DEV_ORIGINS, LocalAccessMiddleware
from backend.config import ROOT_DIR, get_llm_credentials, save_config
from backend.engine.simulation import SimulationEngine
from backend.engine.world import SELECTION_PRESSURES, WEATHERS
from backend.models import (
    ConsoleQueryRequest,
    CreateChallengeRequest,
    DeployRequest,
    DevAppRequest,
    EnvironmentPerturbRequest,
    OrganismTalkRequest,
    PlayerInteractRequest,
    PlayerMoveRequest,
    ResetRequest,
    SimulationTuneRequest,
    SoftwareInstallRequest,
    SpeedRequest,
    TerminalExecRequest,
    TerminalRenameRequest,
)


def create_app(sim: Optional[SimulationEngine] = None, auto_start: bool = False) -> FastAPI:
    engine = sim or SimulationEngine(auto_recover=True)
    permissions = PermissionGate(engine.config.security, engine.repo)
    dev_agents = DevAgentOrchestrator(engine.sandbox, engine.repo)
    console = CreatorConsole(engine, dev_agents)
    narrator = VoiceNarrator()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        if auto_start:
            engine.start_background()
        try:
            yield
        finally:
            engine.stop_thread()
            engine.save_checkpoint()
            engine.repo.close()

    app = FastAPI(title="PROJECT EVOLIFE — GENESIS 0.1", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=sorted(DEV_ORIGINS),
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(LocalAccessMiddleware)

    app.state.sim = engine
    app.state.permissions = permissions
    app.state.dev_agents = dev_agents
    app.state.console = console

    @app.get("/api/health")
    def health() -> Dict[str, Any]:
        return {
            "status": "ok",
            "version": "0.1.0",
            "tick": engine.world.tick,
            "running": engine.running,
            "alive": sum(1 for o in engine.organisms if o.status != "deceased"),
        }

    # --- Simulation Controls ---
    @app.get("/api/sim/status")
    def sim_status() -> Dict[str, Any]:
        return engine.dashboard_snapshot()

    @app.post("/api/sim/start")
    def sim_start() -> Dict[str, Any]:
        if engine.config.security.emergency_stop:
            raise HTTPException(status_code=423, detail="Emergency Stop is active. Clear Emergency Stop in Settings first.")
        engine.resume()
        return {"running": engine.running, "tick": engine.world.tick}

    @app.post("/api/sim/pause")
    def sim_pause() -> Dict[str, Any]:
        engine.pause()
        return {"running": engine.running, "tick": engine.world.tick}

    @app.post("/api/sim/step")
    def sim_step(steps: int = Query(default=1, ge=1, le=200)) -> Dict[str, Any]:
        if engine.config.security.emergency_stop:
            raise HTTPException(status_code=423, detail="Emergency Stop is active.")
        res = engine.step_ticks(steps)
        return {"stepped": steps, "last": res, "summary": engine.dashboard_snapshot()}

    @app.post("/api/sim/reset")
    def sim_reset(req: ResetRequest) -> Dict[str, Any]:
        was_running = engine.running
        engine.pause()
        engine.reset(seed=req.seed, initial_population=req.initial_population)
        if was_running:
            engine.resume()
        return {"reset": True, "seed": engine.seed, "summary": engine.dashboard_snapshot()}

    @app.post("/api/sim/speed")
    def sim_speed(req: SpeedRequest) -> Dict[str, Any]:
        engine.set_speed(req.tps)
        return {"tps": engine.tps}

    # --- World & Environment ---
    @app.get("/api/world/terrain")
    def world_terrain() -> Dict[str, Any]:
        with engine.lock:
            return engine.world.terrain_snapshot()

    @app.get("/api/world/dynamic")
    def world_dynamic() -> Dict[str, Any]:
        with engine.lock:
            snap = engine.world.dynamic_snapshot()
            snap["npc_chatter"] = list(engine.npc_chatter)[-12:]
            return snap

    @app.get("/api/world/city")
    def world_city() -> Dict[str, Any]:
        with engine.lock:
            return {
                **engine.world.city.city_snapshot(),
                **engine.world.city.dynamic_city_snapshot(),
                "npc_chatter": list(engine.npc_chatter)[-15:],
            }

    @app.post("/api/player/move")
    def player_move(req: PlayerMoveRequest) -> Dict[str, Any]:
        return {"player_avatar": engine.move_player(req.dx, req.dy, mode=req.mode)}

    @app.post("/api/player/interact")
    def player_interact(req: PlayerInteractRequest) -> Dict[str, Any]:
        return engine.interact_player(action=req.action, message=req.message)

    @app.post("/api/world/perturb")
    def world_perturb(req: EnvironmentPerturbRequest) -> Dict[str, Any]:
        with engine.lock:
            if req.weather and req.weather in WEATHERS:
                engine.world.weather = req.weather
            if req.selection_pressure and req.selection_pressure in SELECTION_PRESSURES:
                engine.world.selection_pressure = req.selection_pressure
            if req.resource_boost is not None:
                mult = max(0.1, min(3.0, float(req.resource_boost)))
                for r in engine.world.resources:
                    engine.world.resources[r] = engine.world.resources[r] * mult
            if req.hazard_kind:
                from backend.engine.world import ActiveHazard
                engine.world.hazards.append(
                    ActiveHazard(
                        id=f"hz_user_{engine.world.tick}",
                        kind=req.hazard_kind,
                        x=engine.world.width * 0.5,
                        y=engine.world.height * 0.5,
                        radius=10.0,
                        severity=0.035,
                        start_tick=engine.world.tick,
                        duration=45,
                    )
                )
            return engine.world.dynamic_snapshot()

    # --- Population & Organisms ---
    @app.get("/api/organisms")
    def list_organisms(
        status: Optional[str] = None,
        generation: Optional[int] = None,
        search: Optional[str] = None,
        sort_by: str = "age",
        offset: int = Query(default=0, ge=0),
        limit: int = Query(default=50, ge=1, le=500),
    ) -> Dict[str, Any]:
        with engine.lock:
            items = engine.organisms
            if status:
                items = [o for o in items if o.status == status]
            else:
                items = [o for o in items if o.status != "deceased"]
            if generation is not None:
                items = [o for o in items if o.generation == generation]
            if search:
                s = search.lower()
                items = [o for o in items if s in o.id.lower() or s in o.lineage_id.lower() or s in o.genetics.dominant_trait().lower()]

            key_map = {
                "age": lambda o: -o.age,
                "energy": lambda o: -o.energy,
                "generation": lambda o: -o.generation,
                "knowledge": lambda o: -o.knowledge_score,
                "fitness": lambda o: -o.fitness_estimate(),
            }
            items = sorted(items, key=key_map.get(sort_by, lambda o: -o.age))
            total = len(items)
            page = [o.to_summary() for o in items[offset : offset + limit]]
        return {"total": total, "offset": offset, "limit": limit, "items": page}

    @app.get("/api/organisms/{organism_id}")
    def get_organism(organism_id: str) -> Dict[str, Any]:
        with engine.lock:
            org = engine.sync_organism_detail(organism_id)
            if not org:
                raise HTTPException(status_code=404, detail=f"Organism '{organism_id}' not found")
            return org.to_detail(engine.comm)

    @app.post("/api/organisms/{organism_id}/narrate")
    def narrate_organism(organism_id: str) -> Dict[str, Any]:
        with engine.lock:
            org = engine.sync_organism_detail(organism_id)
            if not org:
                raise HTTPException(status_code=404, detail=f"Organism '{organism_id}' not found")
            tick = engine.world.tick
            season = engine.world.season
            weather = engine.world.weather
        return narrator.narrate_organism(org, tick, season, weather)

    @app.post("/api/organisms/{organism_id}/talk")
    def talk_organism(organism_id: str, req: OrganismTalkRequest) -> Dict[str, Any]:
        res = engine.talk_to_organism(organism_id, req.message)
        if not res:
            raise HTTPException(status_code=404, detail=f"Organism '{organism_id}' not found")
        return res

    # --- Evolution & Genetics ---
    @app.get("/api/evolution")
    def evolution_stats() -> Dict[str, Any]:
        with engine.lock:
            alive = [o for o in engine.organisms if o.status != "deceased"]
            return {
                "max_generation": engine.evolution.max_generation_reached,
                "total_births": engine.evolution.total_births,
                "total_deaths": engine.evolution.total_deaths,
                "generation_distribution": engine.evolution.generation_distribution(alive),
                "generation_history": sorted(engine.evolution.generation_history.values(), key=lambda x: x["generation"]),
                "recent_genealogy": [g.to_dict() for g in engine.evolution.genealogy[-50:]],
            }

    @app.get("/api/evolution/compare")
    def evolution_compare(gen_a: int = 0, gen_b: int = 1) -> Dict[str, Any]:
        with engine.lock:
            return engine.evolution.compare_generations(gen_a, gen_b)

    @app.get("/api/genetics")
    def genetics_analysis() -> Dict[str, Any]:
        from backend.engine.genetics import compute_genetic_diversity
        with engine.lock:
            alive = [o for o in engine.organisms if o.status != "deceased"]
            div = compute_genetic_diversity([o.genetics for o in alive])
            sample_scatter = [
                {
                    "id": o.id,
                    "generation": o.generation,
                    "movement_speed": o.genetics.movement_speed,
                    "energy_efficiency": o.genetics.energy_efficiency,
                    "cooperation_tendency": o.genetics.cooperation_tendency,
                    "risk_preference": o.genetics.risk_preference,
                    "learning_rate": o.genetics.learning_rate,
                    "fitness": o.fitness_estimate(),
                }
                for o in alive[:250]
            ]
        return {"diversity": div, "sample_scatter": sample_scatter}

    # --- Intelligence & Learning ---
    @app.get("/api/intelligence")
    def intelligence_metrics() -> Dict[str, Any]:
        import numpy as np
        with engine.lock:
            n = engine.buffers.count
            alive_idxs = np.where(engine.buffers.alive[:n] == 1)[0]
            if len(alive_idxs) > 0:
                avg_know = round(float(np.mean(engine.buffers.knowledge_score[alive_idxs])), 3)
                tu = np.maximum(1, np.minimum(40, engine.buffers.total_updates[alive_idxs]))
                avg_rew = round(float(np.mean(np.sum(engine.buffers.recent_rew_ring[alive_idxs], axis=1) / tu)), 4)
                total_mem = int(np.sum(engine.buffers.mem_count[alive_idxs]))
                total_q = int(np.sum(np.any(np.abs(engine.buffers.q_table[alive_idxs]) > 1e-6, axis=2)))
                top_order = alive_idxs[np.argsort(-engine.buffers.knowledge_score[alive_idxs])[:15]]
            else:
                avg_know, avg_rew, total_mem, total_q, top_order = 0.0, 0.0, 0, 0, []

            top_learners = []
            for idx_np in top_order:
                i = int(idx_np)
                o = engine.organisms[i]
                tu_i = max(1, min(40, int(engine.buffers.total_updates[i])))
                rew_i = float(np.sum(engine.buffers.recent_rew_ring[i]) / tu_i)
                top_learners.append(
                    {
                        "id": o.id,
                        "generation": o.generation,
                        "knowledge_score": round(float(engine.buffers.knowledge_score[i]), 3),
                        "learning_rate": o.genetics.learning_rate,
                        "memory_capacity": o.genetics.memory_capacity,
                        "memory_used": int(engine.buffers.mem_count[i]),
                        "recent_reward": round(rew_i, 4),
                        "tasks_solved": o.tasks_solved,
                    }
                )
            return {
                "avg_knowledge": avg_know,
                "avg_reward": avg_rew,
                "total_memories": total_mem,
                "total_q_states": total_q,
                "learning_curve": [
                    {"tick": m["tick"], "avg_knowledge": m["avg_knowledge"], "avg_reward": m["avg_reward"]}
                    for m in list(engine.tick_metrics)
                ],
                "top_learners": top_learners,
            }

    # --- Society & Communication ---
    @app.get("/api/society")
    def society_network() -> Dict[str, Any]:
        with engine.lock:
            return engine.comm.network_snapshot(max_edges=140)

    # --- Discoveries & Technology Lab ---
    @app.get("/api/discoveries")
    def list_discoveries() -> Dict[str, Any]:
        with engine.lock:
            return {
                "total_attempts": engine.lab.attempt_count,
                "verified_count": engine.lab.verified_count,
                "items": list(reversed(engine.lab.discoveries[-100:])),
            }

    @app.get("/api/lab/tasks")
    def list_lab_tasks() -> Dict[str, Any]:
        with engine.lock:
            return {"tasks": engine.lab.tasks}

    @app.post("/api/lab/challenges")
    def create_lab_challenge(req: CreateChallengeRequest) -> Dict[str, Any]:
        with engine.lock:
            chal = engine.lab.add_challenge(
                task_type=req.task_type,
                title=req.title,
                description=req.description,
                conditions=req.conditions,
                difficulty=req.difficulty,
                origin="user_guided",
                created_tick=engine.world.tick,
            )
        engine.repo.log_audit("TechLab", "create_challenge", True, {"task_id": chal["task_id"], "task_type": req.task_type})
        return chal

    @app.post("/api/lab/attempt")
    def submit_lab_attempt(payload: Dict[str, Any]) -> Dict[str, Any]:
        task_id = str(payload.get("task_id", ""))
        discoverer_id = str(payload.get("discoverer_id", "user_lab_operator"))
        solution = payload.get("proposed_solution")
        origin = str(payload.get("origin", "user_guided"))
        with engine.lock:
            rec = engine.lab.submit_attempt(
                task_id=task_id,
                discoverer_id=discoverer_id,
                proposed_solution=solution,
                tick=engine.world.tick,
                origin=origin,
            )
        return rec

    # --- Civilization Development Terminal & Dev Agents ---
    @app.get("/api/terminal/files")
    def terminal_files() -> Dict[str, Any]:
        return {
            "workspace": str(engine.sandbox.workspace_dir),
            "files": engine.sandbox.list_files(),
            "history": engine.sandbox.history[-20:],
        }

    @app.get("/api/terminal/file")
    def terminal_read_file(name: str) -> Dict[str, Any]:
        try:
            content = engine.sandbox.read_file(name)
            return {"name": name, "content": content}
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc))
        except Exception as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.post("/api/terminal/file/rename")
    def terminal_rename_file(req: TerminalRenameRequest) -> Dict[str, Any]:
        try:
            res = engine.sandbox.rename_file(req.old_name, req.new_name)
            engine.repo.log_audit("TerminalSandbox", "rename_file", True, res)
            return res
        except PermissionError as exc:
            engine.repo.log_audit("TerminalSandbox", "rename_file", False, {"old": req.old_name, "new": req.new_name, "error": str(exc)})
            raise HTTPException(status_code=403, detail=str(exc))
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except FileExistsError as exc:
            raise HTTPException(status_code=409, detail=str(exc))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.delete("/api/terminal/file")
    def terminal_delete_file(name: str) -> Dict[str, Any]:
        try:
            res = engine.sandbox.delete_file(name)
            engine.repo.log_audit("TerminalSandbox", "delete_file", True, res)
            return res
        except PermissionError as exc:
            engine.repo.log_audit("TerminalSandbox", "delete_file", False, {"name": name, "error": str(exc)})
            raise HTTPException(status_code=403, detail=str(exc))
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/terminal/exec")
    def terminal_exec(req: TerminalExecRequest) -> Dict[str, Any]:
        res = engine.sandbox.execute_python(req.code, filename=req.filename)
        engine.repo.log_audit("TerminalSandbox", "execute_python", res["ok"] and not res["blocked"], {"filename": req.filename, "exit_code": res["exit_code"]})
        return res

    @app.post("/api/dev/build-app")
    def dev_build_app(req: DevAppRequest) -> Dict[str, Any]:
        res = dev_agents.build_application(req.prompt, req.app_name)
        engine.repo.log_audit("DevAgents", "build_application", res["test_passed"], {"app_name": res["app_name"], "files": res["files"]})
        return res

    @app.get("/api/dev/history")
    def dev_build_history() -> Dict[str, Any]:
        return {"items": list(reversed(dev_agents.work_history[-25:]))}

    # --- Creator Console ---
    @app.post("/api/console/query")
    def console_query(req: ConsoleQueryRequest) -> Dict[str, Any]:
        res = console.handle_query(req.query)
        engine.repo.log_audit("CreatorConsole", "query", True, {"query": req.query, "agents": [t["agent"] for t in res["trace"]]})
        return res

    # --- Database & Checkpoints ---
    @app.get("/api/database")
    def database_info() -> Dict[str, Any]:
        return {
            "stats": engine.repo.database_stats(),
            "checkpoints": engine.repo.list_checkpoints(limit=25),
            "audit_logs": engine.repo.get_audit_logs(limit=30),
        }

    @app.post("/api/database/checkpoint")
    def create_checkpoint() -> Dict[str, Any]:
        cp_id = engine.save_checkpoint()
        return {"checkpoint_id": cp_id, "tick": engine.world.tick}

    @app.post("/api/database/prune")
    def prune_checkpoints(keep_latest: Optional[int] = Query(default=None, ge=2, le=500)) -> Dict[str, Any]:
        keep = keep_latest if keep_latest is not None else engine.config.simulation.max_checkpoints_retained
        deleted = engine.repo.prune_checkpoints(keep)
        engine.repo.log_audit("Database", "prune_checkpoints", True, {"keep_latest": keep, "deleted": deleted})
        return {"pruned": deleted, "keep_latest": keep}

    @app.post("/api/database/restore/{checkpoint_id}")
    def restore_checkpoint(checkpoint_id: int) -> Dict[str, Any]:
        was_running = engine.running
        engine.pause()
        ok = engine.recover_from_latest_checkpoint(checkpoint_id)
        if not ok:
            raise HTTPException(status_code=404, detail=f"Checkpoint {checkpoint_id} not found")
        if was_running:
            engine.resume()
        return {"restored": True, "checkpoint_id": checkpoint_id, "tick": engine.world.tick}

    # --- Settings, Permissions & Real-World Bridge ---
    @app.get("/api/settings")
    def get_settings() -> Dict[str, Any]:
        return {
            "config": engine.config.model_dump(),
            "llm": get_llm_credentials(),
        }

    @app.post("/api/settings/security")
    def update_security(payload: Dict[str, Any]) -> Dict[str, Any]:
        sec = engine.config.security
        for key in ("allow_outbound_network", "allow_software_install", "allow_external_file_writes", "allow_deployments"):
            if key in payload:
                setattr(sec, key, bool(payload[key]))
        if "network_allowlist" in payload and isinstance(payload["network_allowlist"], list):
            sec.network_allowlist = [str(x) for x in payload["network_allowlist"]]
        save_config(engine.config)
        engine.repo.log_audit("UserSettings", "update_security", True, sec.model_dump())
        return {"security": sec.model_dump()}

    @app.post("/api/settings/simulation")
    def update_simulation_params(req: SimulationTuneRequest) -> Dict[str, Any]:
        with engine.lock:
            if req.carrying_capacity is not None:
                engine.config.simulation.carrying_capacity = req.carrying_capacity
            if req.checkpoint_interval_ticks is not None:
                engine.config.simulation.checkpoint_interval_ticks = req.checkpoint_interval_ticks
            if req.max_checkpoints_retained is not None:
                engine.config.simulation.max_checkpoints_retained = req.max_checkpoints_retained
            if req.mutation_rate is not None:
                engine.config.genetics.mutation_rate = req.mutation_rate
            if req.exploration_epsilon_base is not None:
                engine.config.learning.exploration_epsilon_base = req.exploration_epsilon_base
            if req.resource_regrowth_rate is not None:
                engine.config.environment.resource_regrowth_rate = req.resource_regrowth_rate
            save_config(engine.config)
            engine.repo.log_audit("UserSettings", "update_simulation", True, req.model_dump(exclude_none=True))
            return {"config": engine.config.model_dump()}

    @app.post("/api/settings/emergency-stop")
    def emergency_stop(action: str = Query(default="trigger")) -> Dict[str, Any]:
        if action == "clear":
            return permissions.clear_emergency_stop()
        engine.pause()
        return permissions.trigger_emergency_stop()

    @app.post("/api/bridge/fetch")
    def bridge_fetch(payload: Dict[str, Any]) -> Dict[str, Any]:
        url = str(payload.get("url", ""))
        user_approved = bool(payload.get("user_approved", False))
        ok, reason = permissions.check_outbound_url(url, user_approved=user_approved)
        if not ok:
            raise HTTPException(status_code=403, detail=reason)
        try:
            resp = httpx.get(url, timeout=5.0, follow_redirects=False)
            return {"status_code": resp.status_code, "url": url, "preview": resp.text[:2000]}
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Outbound request failed: {exc}")

    @app.post("/api/bridge/install-package")
    def bridge_install_package(req: SoftwareInstallRequest) -> Dict[str, Any]:
        ok, reason = permissions.check_software_install(req.package_name, user_approved=req.user_approved)
        if not ok:
            raise HTTPException(status_code=403, detail=reason)
        if req.dry_run:
            return {"authorized": True, "dry_run": True, "package_name": req.package_name.strip(), "detail": "Validated & authorized (dry-run mode)."}
        import subprocess
        import sys
        proc = subprocess.run(
            [sys.executable, "-m", "pip", "install", "--dry-run", "--no-deps", req.package_name.strip()],
            capture_output=True,
            text=True,
            timeout=15,
        )
        return {
            "authorized": True,
            "dry_run": False,
            "package_name": req.package_name.strip(),
            "exit_code": proc.returncode,
            "output": (proc.stdout or proc.stderr)[:2000],
        }

    @app.post("/api/bridge/deploy")
    def bridge_deploy(req: DeployRequest) -> Dict[str, Any]:
        ok, reason = permissions.check_deployment(req.target, user_approved=req.user_approved)
        if not ok:
            raise HTTPException(status_code=403, detail=reason)
        import re
        safe_app = re.sub(r"[^a-zA-Z0-9_]", "_", req.app_name.strip().lower()) or "evolife_app"
        deploy_dir = ROOT_DIR / "data" / "deployments" / safe_app
        deploy_dir.mkdir(parents=True, exist_ok=True)
        staged = []
        for f in engine.sandbox.list_files():
            fname = f["name"]
            if fname.startswith(safe_app) or fname.startswith(f"test_{safe_app}"):
                content = engine.sandbox.read_file(fname)
                dest = deploy_dir / Path(fname).name
                dest.write_text(content, encoding="utf-8")
                staged.append(dest.name)
        return {"authorized": True, "app_name": safe_app, "target": req.target, "staged_files": staged, "deploy_dir": str(deploy_dir)}

    # --- WebSocket Real-Time Telemetry Stream ---
    @app.websocket("/ws/stream")
    async def ws_stream(websocket: WebSocket) -> None:
        await websocket.accept()
        try:
            # Send initial terrain mesh once on connect
            with engine.lock:
                terrain = engine.world.terrain_snapshot()
            await websocket.send_json({"type": "terrain", "terrain": terrain})

            render_interval = 1.0 / max(1.0, float(engine.config.simulation.max_render_fps))
            while True:
                frame = engine.frame_snapshot()
                await websocket.send_json(frame)
                await asyncio.sleep(render_interval)
        except WebSocketDisconnect:
            return
        except Exception:
            return

    # --- Serve built React frontend if present ---
    dist_dir = ROOT_DIR / "frontend" / "dist"
    if dist_dir.exists():
        assets_dir = dist_dir / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/{full_path:path}")
        def serve_spa(full_path: str):
            if full_path.startswith("api/") or full_path.startswith("ws/"):
                raise HTTPException(status_code=404, detail="Not found")
            target = dist_dir / full_path
            if full_path and target.is_file():
                return FileResponse(str(target))
            return FileResponse(str(dist_dir / "index.html"))

    return app
