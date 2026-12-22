"""Smoke-test a fresh production build with a disposable browser profile."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import sys
from playwright.sync_api import sync_playwright

dist = Path(__file__).resolve().parents[1] / "frontend" / "dist"
with ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=str(dist))) as server, sync_playwright() as p:
    Thread(target=server.serve_forever, daemon=True).start()
    browser = p.chromium.launch(channel="msedge", headless=True, args=["--enable-unsafe-swiftshader"])
    page = browser.new_page(viewport={"width": 1120, "height": 700})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda msg: print(msg.text[:200]) if msg.type == "error" else None)
    standalone = "--standalone" in sys.argv
    page.goto((dist.parents[1] / "Second Earth.html").as_uri() if standalone else f"http://127.0.0.1:{server.server_port}/echo.html")
    page.get_by_text("100×", exact=True).click()
    page.get_by_text("SIGNAL CONNECTED").wait_for(timeout=90000)
    assert page.locator("canvas").evaluate("c=>!!c.getContext('webgl2')")
    page.get_by_text("Meridian Avenue", exact=True).wait_for()
    page.wait_for_timeout(1300)
    if "--capture" in sys.argv:
        page.screenshot(path="avenue.png")
    page.get_by_text("Answer Mira", exact=True).click()
    page.get_by_text("Your story", exact=True).click()
    if "--capture" in sys.argv:
        page.screenshot(path="resident.png")
    page.get_by_text("Planet", exact=True).click()
    page.get_by_text("Street", exact=True).click()
    page.get_by_text("Protect forests", exact=True).click()
    page.get_by_label("Message").fill("goal learn guitar")
    page.get_by_label("Send").click()
    page.get_by_label("Message").fill("14 * 3")
    page.get_by_label("Send").click()
    page.reload()
    page.get_by_text("14 * 3 = 42", exact=True).wait_for()
    page.get_by_text("Forests policy", exact=False).wait_for()
    page.get_by_text("Plan next session").click()
    page.get_by_text("learn guitar · 3 min", exact=False).wait_for()
    page.get_by_label("Meet a resident").select_option("0")
    page.locator(".neighbors").get_by_text("You came back!", exact=False).wait_for()
    print(page.locator("body").inner_text()[:550])
    assert not errors, errors
    browser.close()
    server.shutdown()
