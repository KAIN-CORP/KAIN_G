# Genesis Simulation

A multi-phase artificial life simulation: evolving neural nets decide actions, SQLite memory stores experience, and an LLM voices (never decides) first-person narration.

## Run
```bash
python run_sim.py 500 42
```
Outputs: `logs/run_log.json`, `logs/signals.json`, `data/god_state.json`, `data/memory/*.sqlite`.

## Dashboard (God channel)
```bash
RUN_SIM=1 SIM_TICKS=500 python -m sim.dashboard
# open http://127.0.0.1:5000
```

## Tests
```bash
python tests/test_phase0.py  # etc.
```

## LLM
Set `OPENAI_API_KEY` (and optionally `OPENAI_BASE_URL`, `OPENAI_MODEL`) in `.env` or environment. Without a key, voice layer uses deterministic fallback narration.

## Architecture
- `sim/world.py` terrain, biomes, climate, weather, day/night, seasons, hazards, resources
- `sim/neural.py` small genetic neural net
- `sim/creature.py` instinct/net/voice tiers
- `sim/memory.py` per-individual SQLite memory
- `sim/population.py` reproduction, evolution, tiers
- `sim/communication.py` emergent signals
- `sim/discovery.py` combinable objects, shared writing
- `sim/llm_voice.py` LLM narration + self-concept
- `sim/god.py` God channel, miracles, prayers, myths
- `sim/actions.py` bounded real-world actions
- `sim/genesis_creatures.py` Phase 12 creature design
- `sim/dashboard.py` Flask dashboard