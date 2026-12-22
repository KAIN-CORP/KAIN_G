# PROJECT EVOLIFE — GENESIS 0.1 Architecture

## Design Principles
1. **Engine Independence**: `backend/engine/` has zero dependency on React, Electron, or FastAPI. The simulation loop continues running in a background thread even if the visualization disconnects.
2. **Epistemic Honesty**:
   - Random genetic mutations are unbiased perturbations with context-dependent metabolic and risk trade-offs; they are never assumed beneficial.
   - Inherited traits (`Genome`) are strictly separated from acquired `LearningModule` state (episodic memory + contextual TD Q-learning + social imitation + SoA cultural inheritance).
   - Structured signals (`CommunicationNetwork`) are logged as discrete topics/tokens without claiming emergent natural language or sentience.
   - Grounded `VoiceNarrator` (`backend/agents/voice.py`) narrates observed telemetry and episodic memories only (with optional LLM refinement or deterministic fallback) and never decides organism actions.
   - Virtual Lab discoveries (`VirtualLab`) only pass verification via deterministic checks or isolated sandbox test harnesses, and carry `origin` tags (`evolutionary` vs `user_guided` vs `user_guided_dev_agent`).
3. **Scaling & Performance**:
   - `SpatialHashGrid` and Numba CSR `_build_spatial_csr` enable $O(1)$ spatial neighborhood queries for $N = 1,000\text{--}5,000$ organisms.
   - Vectorized NumPy grids handle terrain, resource regrowth, and environmental hazards; `_batch_step_kernel` executes kinematics, metabolism, Q-learning, and memory updates at 66--239 TPS across $N = 250\text{--}5,000$.
   - WebSocket streaming decouples render rate (`max_render_fps=20`) from simulation TPS and uses compact array frames + `THREE.InstancedMesh` with exact `highToOrgIdx` / `lodToOrgIdx` raycast mapping.
4. **Persistence & Migration**:
   - SQLite WAL-mode repository (`backend/db/repository.py`) and PostgreSQL adapter (`backend/db/postgres.py`) share `BaseEvolifeRepository` with versioned `schema_migrations` (`v1`, `v2`, `v3` run-isolated composite primary keys), preserving active world hazards, lineage navigation state, and rolling `tick_metrics`.
5. **Security Boundary**:
   - `TerminalSandbox` executes code inside isolated temporary directories with stripped env secrets, AST import/builtin guardrails, and strict execution timeouts.
   - `PermissionGate` disables outbound network, software installs, external file writes, and deployments by default, enforces an allowlist, logs every decision to `audit_logs`, and provides an instant Emergency Stop.
