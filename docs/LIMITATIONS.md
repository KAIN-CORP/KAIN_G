# PROJECT EVOLIFE (GENESIS) — Known Scope & Documented Limitations

This document records verified system boundaries and honest scientific/engineering limitations of the current implementation.

1. **Population & Throughput Bounds**:
   - Tested and benchmarked up to `N = 5,000` active organisms (`~70 TPS` headless via Numba SoA kernel; `~66 TPS` while expanding `1,000 -> 2,221` organisms).
   - `frontend/src/components/World3D.tsx` caps `THREE.InstancedMesh` rendering at `MAX_INSTANCES = 5000` at up to `20 FPS`. Simulation capacity is bounded, not infinite.

2. **Cognitive & Behavioral Model**:
   - Organism decisions use discrete contextual tabular Q-learning (`243 contexts × 8 discrete behaviours`) blended with genetic priors and bounded episodic ring buffers (`8..96` entries).
   - Communication uses discrete topic tokens (`resource_beacon`, `hazard_warning`, `assist_request`, `cooperate_invite`, `knowledge_share`); there is no open-ended natural language generation by organisms and no claim of sentience or general intelligence.
   - `VoiceNarrator` (`backend/agents/voice.py`) is an observer-only narration layer (optional OpenAI-compatible API or deterministic fallback) that never selects organism actions.

3. **Virtual Laboratory & Dev-Agent Subsystem**:
   - Autonomous organism problem solving operates over parameterized search, collaborative grid navigation with lineage avoidance penalties, finite-difference sequence inference, bounded prime congruence search, and bounded code-gene assembly verified in `TerminalSandbox`.
   - `DevAgentOrchestrator` supports optional OpenAI-compatible LLM multi-file code synthesis (AST-checked and executed in `TerminalSandbox` with multi-file sibling imports) and falls back deterministically across five domain templates (`scientific_computing`, `data_analytics`, `ecosystem_telemetry`, `task_organizer`, `general_utility`).

4. **Security & External-World Boundaries**:
   - `TerminalSandbox` uses AST static filtering (on both target and staged sibling `.py` modules), stripped subprocess environment variables, and a per-execution wall-clock timeout (`terminal_timeout_seconds`, default 5s); it relies on OS process isolation rather than hardware virtualization/containers.
   - Outbound network requests (`/api/bridge/fetch`), software install dry-run checks (`/api/bridge/install-package`), and local staging deployments (`/api/bridge/deploy`) are disabled by default and gated by `PermissionGate` (`audit_logs` + `emergency_stop`).

5. **Database Backends & External Services**:
   - SQLite WAL (`data/evolife.sqlite`, schema `v4`) is active by default and verified end-to-end, including `v2 -> v4` migration of pre-existing data.
   - `PostgresEvolifeRepository` (`backend/db/postgres.py`, schema `v4`) implements the identical `BaseEvolifeRepository` contract and passes contract tests via `_FakePgConnection`; live PostgreSQL tests (`test_live_postgresql_roundtrip`) are explicitly skipped when `EVOLIFE_POSTGRES_DSN` is not set.
   - Live LLM API tests (`test_live_llm_voice_console_and_dev_agents`) are explicitly skipped when `OPENAI_API_KEY` is not set.

6. **Desktop Packaging**:
   - `npm.cmd run pack:desktop` produces Windows NSIS/portable/unpacked Electron binaries (`dist-electron/`), verified with `scripts/smoke_packaged_desktop.py`. Note: the packaged Electron executable spawns the local Python runtime (`EVOLIFE_PYTHON` or `python` on `PATH`) rather than bundling an embedded Python interpreter.
