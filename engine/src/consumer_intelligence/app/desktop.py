"""pywebview desktop launcher. The HTTP application remains loopback only."""

from pathlib import Path
import json
import sys
import threading
import time
import traceback
import urllib.request


def run():
    import os

    for stream in ("stdout", "stderr"):
        if getattr(sys, stream) is None:
            setattr(sys, stream, open(os.devnull, "w"))
    from consumer_intelligence.app.workspace import serve
    import webview

    from tempfile import TemporaryDirectory
    from contextlib import nullcontext

    folder = (
        TemporaryDirectory()
        if "--smoke" in sys.argv
        else nullcontext(Path.home() / ".consumer-studio")
    )
    with folder as root, serve(Path(root), 8766) as server:
        url = f"http://127.0.0.1:{server.server_port}"
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            for _ in range(30):
                try:
                    with urllib.request.urlopen(url + "/health", timeout=1) as r:
                        if json.load(r)["sqlite"]:
                            break
                except OSError:
                    pass
                time.sleep(0.2)
            else:
                raise RuntimeError("本地数据库未就绪，请检查个人目录空间和权限")
            if "--smoke" in sys.argv:
                import python_calamine  # ensure the optional Rust reader is bundled
                from consumer_intelligence.app.paths import ROOT
                from consumer_intelligence.prompt_registry import PromptSpec

                PromptSpec.load(ROOT / "config/prompts/sentiment.v1.2.json")

                for path in (
                    "/home.js",
                    "/sentiment.js",
                    "/draft-store.js",
                    "/volume.js",
                    "/radar.js",
                    "/radar.css",
                    "/lab",
                    "/echarts.min.js",
                    "/collector.zip",
                ):
                    with urllib.request.urlopen(url + path, timeout=20) as r:
                        if r.status != 200 or not r.read(1):
                            raise RuntimeError("缺少资源 " + path)
                request = urllib.request.Request(
                    url + "/upload",
                    data=b'{"demo":"tracker"}',
                    headers={"Content-Type": "application/json", "Origin": url},
                )
                with urllib.request.urlopen(request, timeout=30) as r:
                    if not json.load(r)["sid"]:
                        raise RuntimeError("模拟季报导入失败")
                return
            webview.settings["ALLOW_DOWNLOADS"] = True
            webview.create_window(
                "Consumer Intelligence Studio", url, width=1280, height=840
            )
            webview.start(private_mode=False)
        finally:
            server.shutdown()


if __name__ == "__main__":
    import multiprocessing

    multiprocessing.freeze_support()
    try:
        run()
    except Exception:
        log = Path.home() / "Studio-startup.log"
        log.write_text(traceback.format_exc(), encoding="utf8")
        if "--smoke" not in sys.argv:
            import tkinter.messagebox

            tkinter.messagebox.showerror(
                "Studio",
                f"无法启动。请检查本机目录权限与系统 WebView。诊断文件位于 {log}",
            )
        sys.exit(1)
