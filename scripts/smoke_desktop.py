"""Desktop & Electron end-to-end smoke test for PROJECT EVOLIFE."""
from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path
import httpx

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    port = 8777
    proc = subprocess.Popen(
        [sys.executable, "launch_evolife.py", "--port", str(port)],
        cwd=str(ROOT),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        # Wait for backend health
        ready = False
        for _ in range(40):
            try:
                r = httpx.get(f"http://127.0.0.1:{port}/api/health", timeout=1.0)
                if r.status_code == 200:
                    ready = True
                    print("Backend health OK:", r.json())
                    break
            except Exception:
                pass
            time.sleep(0.4)
        if not ready:
            print("ERROR: Backend did not become healthy")
            return 1

        # Verify served SPA HTML
        spa = httpx.get(f"http://127.0.0.1:{port}/", timeout=2.0)
        assert spa.status_code == 200 and "PROJECT EVOLIFE" in spa.text, "Built SPA not served cleanly"
        print("Built frontend SPA served OK")

        # Smoke test Electron window launch against the running backend
        electron_exe = ROOT / "node_modules" / "electron" / "dist" / "electron.exe"
        electron_bin = electron_exe if electron_exe.exists() else (ROOT / "node_modules" / ".bin" / "electron.cmd")
        if not electron_bin.exists():
            print("ERROR: electron binary missing")
            return 1
        env = dict(**__import__("os").environ, EVOLIFE_PORT=str(port))
        el = subprocess.run(
            [str(electron_bin), ".", "--smoke-exit-ms=3000"],
            cwd=str(ROOT),
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=25,
        )
        print("Electron exit code:", el.returncode)
        if el.returncode != 0:
            print(el.stdout, el.stderr)
            return el.returncode
        print("DESKTOP SMOKE TEST PASSED")
        return 0
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


if __name__ == "__main__":
    raise SystemExit(main())
