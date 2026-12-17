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
            context = browser.new_context(viewport={"width": 1280, "height": 1040},
                                          record_video_dir="artifacts/dashboard-recordings",
                                          record_video_size={"width": 960, "height": 780})
            page = context.new_page()
            video = page.video
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(f"http://127.0.0.1:{server.server_port}")
            expect(page.locator("#status")).to_have_text("Reached goal")
            expect(page.locator("#steps")).to_have_text("25")
            page.screenshot(path=str(output / "dashboard.png"), full_page=True)
            page.wait_for_timeout(600)  # Hold the initial result in the walkthrough.
            page.locator("#timeline").fill("0")
            expect(page.locator("#step-label")).to_have_text("Step 0 / 25")
            page.click("#next")
            expect(page.locator("#step-label")).to_have_text("Step 1 / 25")
            expect(page.locator("#step-cost")).to_have_text("Cost 1")
            page.click("#previous")
            expect(page.locator("#step-label")).to_have_text("Step 0 / 25")
            page.select_option("#speed", "100")
            page.click("#play")
            expect(page.locator("#step-label")).to_have_text("Step 25 / 25", timeout=7000)
            expect(page.locator("#play")).to_have_text("Play")
            page.select_option("#preset", "weighted")
            page.select_option("#algorithm", "bfs")
            page.click("#run")
            expect(page.locator("#cost")).to_have_text("7")
            page.select_option("#algorithm", "astar")
            page.click("#run")
            expect(page.locator("#cost")).to_have_text("5")
            page.click("#compare")
            expect(page.locator("#comparison-rows tr")).to_have_count(3)
            expect(page.locator("#comparison-rows tr").first).to_contain_text("7")
            page.get_by_role("button", name="View Breadth-first search route").click()
            expect(page.locator("#cost")).to_have_text("7")
            page.get_by_role("button", name="View A* search route").click()
            expect(page.locator("#cost")).to_have_text("5")
            page.locator("#timeline").fill("2")
            expect(page.locator("#step-label")).to_have_text("Step 2 / 5")
            expect(page.locator("#step-cost")).to_have_text("Cost 2")
            page.screenshot(path=str(output / "dashboard-comparison.png"), full_page=True)
            page.wait_for_timeout(900)  # Hold the comparison for the recording.
            page.select_option("#preset", "blocked")
            page.click("#run")
            expect(page.locator("#status")).to_have_text("Unreachable")
            page.fill("#map", "S?G")
            page.click("#run")
            expect(page.locator("#error")).to_be_visible()
            assert not errors, errors
            page.set_viewport_size({"width": 390, "height": 844})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            expect(page.locator("#comparison")).to_be_hidden()
            context.close()
            video.save_as(str(output / "dashboard-walkthrough.webm"))
            video.delete()
            browser.close()
        finally:
            server.shutdown()
            worker.join()


if __name__ == "__main__":
    main()
