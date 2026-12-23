# KAIN_G · Project EVOLIFE

An artificial life research environment with a Python simulation backend, a React and TypeScript interface, and an Electron desktop shell. The project also includes the standalone Second Earth experience.

## Play Second Earth

Open [Second Earth.html](Second%20Earth.html) in a WebGL 2 browser. The standalone game is self-contained and works offline. The Python lab, Electron, accounts and API keys are unnecessary for this mode.

1. Start with seed 42. Select **100×** to accelerate deep time. Pause to inspect a transition. The HUD's year is a simulation step.
2. Use **World** to change temperature, rain, nutrients, disasters and population pressure globally or by quadrant. Zero nutrients removes the local resource. Introducing a later group early changes the natural sequence. Extreme interventions can stop progress.
3. Drag to orbit, scroll to zoom, fly with WASD and change altitude with Q/E. Select a creature, plant or settlement to follow it. **Life** traces parent branches. After tools appear, choose a mind to see changes in awareness.
4. At first contact the game returns to 1× and opens Meridian Avenue. Answer Mira or click a resident. The **Planet** and **Street** buttons switch views. Residents have scripted and adaptive behavior. Awareness levels describe simulation state.
5. Type `teach rainbows form in water droplets` into Contact. Later transmissions recall what you wrote. Try `world report`, `protect forests`, `expand farms`, `goal learn guitar`, `next`, `study 45 physics`, `split 27.50 3` or `14 * 3`. The terminal uses local code and stores messages in plain text. Keep personal secrets out of the conversation.
6. **Save** creates a manual checkpoint. **Load** restores it and pauses. Autosave is separate. Keep the standalone file in one location and use the same browser profile. Browser data removal or private browsing may discard saves.

### Build and test the standalone game

Use Node.js 24 and npm. Run these commands from the project root in PowerShell.

```powershell
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run standalone
npm.cmd --prefix frontend run build
npm.cmd --prefix frontend run test
node --version
Set-Location frontend
node acceptance.mjs 100
node soak.mjs 1800
Set-Location ..
```

The optional browser test requires Python, Playwright for Python and Microsoft Edge. It runs in a disposable profile, never in the player's profile.

```powershell
python -m pip install playwright
python scripts/smoke_echo.py --standalone --fps --soak
```

Omit `--soak` for a short run. Omit `--standalone` to check the built web page served from localhost. See [architecture](ARCHITECTURE.md) and [priorities](NEXT.md). The instructions below apply to the full EVOLIFE workspace.

## Getting started

Install Python, Node.js and npm. From the repository root on Windows PowerShell run

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
npm.cmd install
npm.cmd --prefix frontend install
npm.cmd --prefix frontend run build
npm.cmd run start:desktop
```

To run the backend separately, use `python launch_evolife.py --port 8765` and open `http://127.0.0.1:8765`. Second Earth can also be opened from `Second Earth.html`.

## Project map

- `backend/` contains the API and simulation engine.
- `frontend/` contains the web interface and Second Earth renderer.
- `electron/` contains the desktop shell.
- `sim/` preserves the earlier simulation prototype.

See [architecture](ARCHITECTURE.md) and [the EVOLIFE guide](README_EVOLIFE.md) for packaging, simulation details and limitations.

## Configuration

Host code execution is disabled by default. The terminal's syntax checks do not provide operating system isolation. Enable `security.allow_terminal_execution` in local configuration only in a disposable, isolated environment.

Copy `.env.example` to `.env` only if you need its optional settings. Keep API keys out of Git. Some narration features use external providers when configured.

## Project information

See [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md).

## License

No project license has been specified yet. Check with the maintainers before reusing or distributing the project.
