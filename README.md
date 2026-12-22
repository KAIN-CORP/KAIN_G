# KAIN_G · Project EVOLIFE

An artificial life research environment with a Python simulation backend, a React and TypeScript interface, and an Electron desktop shell. The project also includes the standalone Second Earth experience.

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

Copy `.env.example` to `.env` only if you need its optional settings. Keep API keys out of Git. Some narration features use external providers when configured.

## Project information

See [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md).

## License

No project license has been specified yet. Check with the maintainers before reusing or distributing the project.
