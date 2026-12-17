"""Local media smoke test. Uses a generated two-second video with a known text label."""

from pathlib import Path
import subprocess, shutil, threading, json
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright
from workspace import serve

with TemporaryDirectory() as tmp, serve(
    Path(tmp), 0
) as server, sync_playwright() as pw:
    threading.Thread(target=server.serve_forever, daemon=True).start()
    browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
    page = browser.new_page(viewport={"width": 700, "height": 145})
    page.set_default_timeout(20000)
    page.set_content(
        '<div style="font:64px sans-serif;text-align:center;padding:20px">GOLD 2025</div>'
    )
    still = Path(tmp) / "sample.png"
    movie = Path(tmp) / "sample.webm"
    page.screenshot(path=still)
    subprocess.run(
        [
            "ffmpeg",
            "-loglevel",
            "error",
            "-loop",
            "1",
            "-i",
            str(still),
            "-t",
            "2",
            "-r",
            "4",
            "-c:v",
            "libvpx",
            "-threads",
            "1",
            str(movie),
        ],
        check=True,
    )
    page.goto(f"http://127.0.0.1:{server.server_port}/lab")
    page.get_by_text("媒体 OCR", exact=True).click()
    page.fill("#frames", "2")
    for f, n in [(still, 1), (movie, 2)]:
        page.set_input_files("#mediaFile", f)
        page.click("#readMedia")
        page.wait_for_function("!document.querySelector('#readMedia').disabled")
        print(page.inner_text("#mediaStatus"))
        assert page.locator("#mediaRows textarea").count() == n
        with page.expect_download() as d:
            page.click("#saveMedia")
        output = json.loads(d.value.path().read_text())
        print(output)
        assert len(output["frames"]) == n and "GOLD 2025" in output["content"]
    browser.close()
    server.shutdown()
