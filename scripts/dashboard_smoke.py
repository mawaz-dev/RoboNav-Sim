"""Optional real Chromium smoke check and screenshot of the local dashboard.

Install playwright and Chromium, or set CHROMIUM_PATH to an installed executable.
"""
import os
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright, expect
from robonav.dashboard import make_server


def main():
    output = Path("artifacts/dashboard")
    output.mkdir(parents=True, exist_ok=True)
    with make_server(0) as server, sync_playwright() as playwright:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            browser = playwright.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH") or None,
                                                 args=["--no-sandbox"])
            page = browser.new_page(viewport={"width": 1280, "height": 900})
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(f"http://127.0.0.1:{server.server_port}")
            expect(page.locator("#status")).to_have_text("Reached goal")
            expect(page.locator("#steps")).to_have_text("25")
            page.screenshot(path=str(output / "dashboard.png"), full_page=True)
            page.select_option("#preset", "weighted")
            page.select_option("#algorithm", "bfs")
            page.click("#run")
            expect(page.locator("#cost")).to_have_text("7")
            page.select_option("#algorithm", "astar")
            page.click("#run")
            expect(page.locator("#cost")).to_have_text("5")
            page.select_option("#preset", "blocked")
            page.click("#run")
            expect(page.locator("#status")).to_have_text("Unreachable")
            page.fill("#map", "S?G")
            page.click("#run")
            expect(page.locator("#error")).to_be_visible()
            assert not errors, errors
            page.set_viewport_size({"width": 390, "height": 844})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            browser.close()
        finally:
            server.shutdown()
            worker.join()


if __name__ == "__main__":
    main()
