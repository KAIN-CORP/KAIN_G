# PROJECT EVOLIFE — GENESIS 0.1

An extensible autonomous artificial-life research environment and Electron desktop application built with Python, FastAPI, WebSockets, SQLite, NumPy, React, TypeScript, and Three.js.

## Installation

### 1. Python Backend Dependencies
```bash
python -m pip install -r requirements.txt
```

### 2. Frontend & Electron Desktop Dependencies
On Windows PowerShell (using `npm.cmd` if PowerShell execution policy restricts `npm.ps1`):
```powershell
npm.cmd install
npm.cmd --prefix frontend install
npm.cmd --prefix frontend run build
```

## Running PROJECT EVOLIFE

### Option A: Launch the Electron Desktop Application (Recommended)
```powershell
npm.cmd run start:desktop
```
The Electron main process automatically starts the FastAPI simulation backend (`launch_evolife.py`), waits for `/api/health`, and opens the dark laboratory desktop window.

### Option B: Launch Backend + Browser Separately
```powershell
python launch_evolife.py --port 8765
# Then open http://127.0.0.1:8765 in a browser (or run `npm.cmd run dev:frontend` for Vite hot reload on :5173)
```

## Running Tests & Benchmarks
```powershell
python -m pytest tests/evolife -v
npm.cmd --prefix frontend run test
python scripts/benchmark.py
python scripts/smoke_desktop.py
```

## Packaging Desktop Installer (Windows)
```powershell
npm.cmd run pack:desktop
python scripts/smoke_packaged_desktop.py
```
Outputs NSIS installer (`dist-electron/PROJECT EVOLIFE Setup 0.1.0.exe`), portable executable (`dist-electron/PROJECT EVOLIFE 0.1.0.exe`), and unpacked executable (`dist-electron/win-unpacked/PROJECT EVOLIFE.exe`). Note: packaged builds still expect Python + backend dependencies on the target host (or `EVOLIFE_PYTHON` pointing to a Python environment).

## Preserved Legacy Prototype
The pre-existing `sim/` and `tests/test_phase*.py` files were preserved intact.
