# PROJECT EVOLIFE — Development Log

## 2026-12-07 — GENESIS 0.1 Deliverable Build
- Inspected existing workspace (`sim/`, `tests/test_phase*.py`, `run_sim.py`, `data/`). Preserved all existing Genesis prototype files intact.
- Installed Python dependencies (`fastapi`, `uvicorn`, `pytest`, `websockets`, `httpx`) alongside existing `numpy`, `pydantic`, `torch`.
- Installed Node dependencies (`electron` at root; `react`, `react-dom`, `three`, `lucide-react`, `typescript`, `vite` in `frontend/`).
- Implemented modular backend:
  - `backend/config.py`, `backend/models.py`, `config/simulation.json`
  - `backend/engine/`: `spatial.py`, `world.py`, `genetics.py`, `learning.py`, `communication.py`, `organism.py`, `evolution.py`, `simulation.py`
  - `backend/db/`: `migrations.py`, `repository.py`
  - `backend/lab/`: `terminal_sandbox.py`, `tasks.py`
  - `backend/agents/`: `permissions.py`, `dev_agents.py`, `console.py`
  - `backend/api/app.py` + `launch_evolife.py`
- Built React + TypeScript + Three.js desktop frontend (`frontend/src/`) covering all 11 navigation tabs, 1,000+ instanced LOD 3D ecosystem, Creator Console, and Organism Inspector.
- Packaged Electron wrapper (`electron/main.js`, `electron/preload.js`).
- Added automated `pytest` suite (`tests/evolife/`), multi-scale benchmark (`scripts/benchmark.py`), and Electron desktop smoke test (`scripts/smoke_desktop.py`).

## 2026-12-08 — PROJECT GENESIS Milestone Completion & Verification Pass
- **Engine & SoA Kernel Integrity (`backend/engine/batch_kernel.py`, `simulation.py`)**:
  - Added vectorized SoA `inherit_learning` on reproduction so offspring inherit attenuated Q-tables, resource spots, and strategy counts without stalling tick throughput.
  - Populated real CSR spatial occupancy metrics (`occupied_cells`, `avg_per_occupied_cell`) in `dashboard_snapshot()`.
  - Fixed `gather` fallback terrain elevation `z` updates, spatial peer selection for `communicate` (`out_comm_peer`), mutual Q-imitation & `resources_gathered` accounting during `cooperate`, and `tasks_solved` synchronization in `knowledge_score`.
  - Persisted and restored active `world.hazards` and `VirtualLab` lineage navigation progress/penalties across checkpoints.
- **Database Schema v3 (`backend/db/migrations.py`, `repository.py`, `postgres.py`)**:
  - Migrated `organisms`, `generation_stats`, and `tick_metrics` to `(run_id, ...)` composite primary keys so `reset()` and multi-run checkpoints never collide or overwrite prior runs.
  - Fixed `load_latest_checkpoint()` to return the most recent 400 `tick_metrics` in chronological order.
- **Virtual Lab, Dev Agents, Console & Grounded Voice (`backend/lab/tasks.py`, `backend/agents/`)**:
  - Replaced hardcoded `pattern_recognition` / `math_logic` / `programming_exercise` checks with general finite-difference extrapolation, dynamic prime congruence solving, and `test_cases`-driven sandbox harnesses.
  - Added `autonomous_pattern_experiment()` and `autonomous_math_experiment()` plus `pick_autonomous_task()` so organisms autonomously attempt user-created challenges too.
  - Added `backend/agents/voice.py` (`VoiceNarrator`) + `POST /api/organisms/{id}/narrate` (telemetry-grounded, deterministic fallback without API keys).
  - Expanded `DevAgentOrchestrator` across 5 verified application domains and `CreatorConsole` across fittest/lineage/social/environment-perturb/pattern-challenge intents.
- **3D Frontend & UI Views (`frontend/src/`)**:
  - Fixed `World3D.tsx` LOD raycasting index mapping (`highToOrgIdxRef` / `lodToOrgIdxRef`) and aligned habitat/hazard rings to sampled terrain elevation.
  - Upgraded `OrganismInspector.tsx`, `TechLabView.tsx`, `SettingsView.tsx`, and `vite.config.ts` manual vendor chunking.
- **Verified Benchmarks & Test Suite**:
  - `pytest tests/evolife -v`: 27/27 passed.
  - `scripts/benchmark.py`: N=250 (239.5 TPS), N=1000->2221 (66.4 TPS), N=2500 (232.3 TPS), N=5000 (70.3 TPS).
  - `npm.cmd --prefix frontend run build` & `scripts/smoke_desktop.py`: passed cleanly.

## 2026-12-08 — Priority 1–6 Completion & Verification
- **Priority 1 (Persistence v4 & Retention)**: Added `v4` SQLite/PostgreSQL migrations (`lab_tasks`, `dev_history`), configurable `max_checkpoints_retained` + safe `prune_checkpoints()`, `save_dev_build`/`list_dev_builds`, and verified `v2 -> v4` migration of pre-existing `data/evolife.sqlite` (preserving all 22 checkpoints).
- **Priority 2 (Sandbox Multi-File Imports, File Ops, LLM Agents, PermissionGate)**: Implemented workspace-relative sibling `.py` staging & AST validation in `TerminalSandbox`, `rename_file`/`delete_file` with strict path traversal rejection, shared `backend/agents/llm_client.py` supporting optional LLM synthesis in `DevAgentOrchestrator` & `CreatorConsole` with deterministic fallbacks, and wired `PermissionGate` into `/api/bridge/install-package` & `/api/bridge/deploy`.
- **Priority 3 (Frontend Completion & Electron Packaging)**: Added terrain & selection refresh on reset/restore, custom seed/population reset controls, global error notifications (`[data-testid="error-banner"]`), `InstancedMesh.computeBoundingSphere()` raycast fix, lazy route chunking (`three-vendor`, `three-controls`, `react-vendor`, per-view chunks), and `electron-builder` NSIS/portable/unpacked packaging (`dist-electron/`) verified via `scripts/smoke_packaged_desktop.py`.
- **Priority 4 & 5 (Real Integration Tests & Legacy Audit)**: Added Vitest React tests, Playwright real-browser WebGL/WebSocket E2E tests, explicit skip-guarded live PostgreSQL & LLM tests, and `docs/LEGACY_AUDIT.md`.
