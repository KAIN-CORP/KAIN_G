"""Packaged Electron standalone executable startup & integration verification."""
from __future__ import annotations

import os
import subprocess
import tempfile
import threading
import time
from pathlib import Path
import httpx

ROOT = Path(__file__).resolve().parent.parent
PACKAGED_EXE = ROOT / "dist-electron" / "win-unpacked" / "PROJECT EVOLIFE.exe"


def main() -> int:
    if not PACKAGED_EXE.exists():
        print(f"ERROR: Packaged executable not found at {PACKAGED_EXE}")
        return 1

    port = 8779
    with tempfile.TemporaryDirectory(prefix="evolife_packaged_data_") as tmp_data:
        env = dict(os.environ)
        env["EVOLIFE_PORT"] = str(port)
        env["EVOLIFE_DATA_DIR"] = tmp_data

        proc = subprocess.Popen(
            [str(PACKAGED_EXE), "--smoke-exit-ms=6000"],
            cwd=str(PACKAGED_EXE.parent),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )

        health_ok = False
        spa_ok = False

        def poll_backend():
            nonlocal health_ok, spa_ok
            for _ in range(50):
                if proc.poll() is not None:
                    break
                try:
                    r = httpx.get(f"http://127.0.0.1:{port}/api/health", timeout=1.0)
                    if r.status_code == 200:
                        health_ok = True
                        spa = httpx.get(f"http://127.0.0.1:{port}/", timeout=2.0)
                        if spa.status_code == 200 and "PROJECT EVOLIFE" in spa.text:
                            spa_ok = True
                        print("Packaged backend health OK:", r.json())
                        break
                except Exception:
                    pass
                time.sleep(0.35)

        t = threading.Thread(target=poll_backend, daemon=True)
        t.start()
        try:
            rc = proc.wait(timeout=45)
        except subprocess.TimeoutExpired:
            proc.kill()
            rc = -9
        t.join(timeout=2)
        out = proc.stdout.read() if proc.stdout else ""

        print("Packaged Electron exit code:", rc)
        if not health_ok or not spa_ok or rc != 0:
            print("Packaged startup output:\n", out)
            return 1
        print("PACKAGED DESKTOP SMOKE TEST PASSED")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
