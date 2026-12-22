"""Playwright real-browser E2E tests verifying React UI, WebSocket updates, Three.js raycast selection, reset, and error banners."""
from __future__ import annotations

import socket
import threading
import time
from pathlib import Path
import pytest
import uvicorn

from backend.api.app import create_app
from backend.config import ROOT_DIR, load_config
from backend.db.repository import EvolifeRepository
from backend.engine.simulation import SimulationEngine


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def test_playwright_end_to_end_ui_websocket_and_threejs_selection(tmp_path: Path, monkeypatch):
    dist_index = ROOT_DIR / "frontend" / "dist" / "index.html"
    if not dist_index.exists():
        pytest.skip("Built frontend/dist missing; run npm run build:frontend first.")

    from playwright.sync_api import sync_playwright

    monkeypatch.setattr("backend.api.app.save_config", lambda *_args, **_kwargs: None)
    cfg = load_config()
    cfg.database.sqlite_path = str(tmp_path / "pw_e2e.sqlite")
    cfg.simulation.initial_population = 80
    cfg.simulation.checkpoint_interval_ticks = 500
    cfg.security.emergency_stop = False

    repo = EvolifeRepository(cfg.resolved_sqlite_path())
    sim = SimulationEngine(config=cfg, repo=repo, auto_recover=False)
    app = create_app(sim=sim, auto_start=True)

    port = _free_port()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    try:
        # Wait for server listening
        for _ in range(40):
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.3):
                    break
            except OSError:
                time.sleep(0.15)

        with sync_playwright() as p:
            try:
                browser = p.chromium.launch(headless=True)
            except Exception:
                browser = p.chromium.launch(headless=True, channel="msedge")
            page = browser.new_page(viewport={"width": 1440, "height": 900})
            page.goto(f"http://127.0.0.1:{port}/", wait_until="domcontentloaded")

            # 1. Verify WebSocket connects live and WebGL canvas renders organisms
            page.get_by_text("WS LIVE").wait_for(timeout=10000)
            page.wait_for_function(
                "() => window.__evolifeWorld3D && window.__evolifeWorld3D.getRenderedCount() > 0",
                timeout=10000,
            )

            # 2. Three.js real canvas click -> raycast selects organism -> Inspector & Voice Narration
            pt = page.evaluate("() => window.__evolifeWorld3D.getAnyVisibleOrganismScreenPoint()")
            assert pt is not None, "Expected at least one organism projected inside viewport"
            page.mouse.click(pt["clientX"], pt["clientY"])
            page.get_by_text("Narrate Grounded State").wait_for(timeout=8000)
            page.get_by_text("Narrate Grounded State").click()
            page.get_by_text("VOICE LAYER").wait_for(timeout=8000)

            # 3. Custom seed & population reset refreshes terrain and clears selected organism
            page.get_by_label("Custom Reset Options").click()
            page.get_by_label("Reset Seed").fill("123")
            page.get_by_label("Reset Population").fill("55")
            page.get_by_text("Apply Reset").click()
            page.wait_for_function(
                "() => !document.body.innerText.includes('Narrate Grounded State')",
                timeout=8000,
            )

            # 4. Emergency Stop triggers and surfaces visible error banner when Start is clicked
            page.get_by_role("button", name="Pause").click()
            page.get_by_role("button", name="Emergency Stop").click()
            page.get_by_text("STOPPED (Clear in Settings)").wait_for(timeout=5000)
            page.get_by_role("button", name="Start").click()
            banner = page.get_by_test_id("error-banner")
            banner.wait_for(timeout=5000)
            assert "Emergency Stop" in banner.inner_text()

            # Clear Emergency Stop in Settings view
            page.get_by_role("button", name="Settings", exact=True).click()
            page.get_by_role("button", name="Clear Emergency Stop").click()
            page.get_by_role("button", name="Trigger Emergency Stop").wait_for(timeout=5000)

            # 5. Terminal view: execute, rename, delete
            page.get_by_role("button", name="Terminal", exact=True).click()
            page.get_by_label("Filename").fill("pw_test.py")
            page.get_by_role("button", name="Execute Isolated").click()
            page.get_by_text("EXIT 0").wait_for(timeout=8000)
            page.get_by_label("Rename Target").fill("pw_renamed.py")
            page.get_by_role("button", name="Rename").click()
            page.get_by_label("Delete pw_renamed.py").wait_for(timeout=5000)
            page.get_by_label("Delete pw_renamed.py").click()

            browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        sim.stop_thread()
        repo.close()
