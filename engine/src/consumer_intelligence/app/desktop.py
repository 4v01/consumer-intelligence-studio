"""pywebview desktop launcher. The HTTP application remains loopback only."""

from pathlib import Path
import json
import sys
import threading
import time
import traceback
import urllib.request


def run():
    from consumer_intelligence.app.workspace import serve
    import webview

    with serve(Path.home() / ".consumer-studio", 8766) as server:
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
                with urllib.request.urlopen(url + "/home.js", timeout=5) as r:
                    assert r.status == 200
                return
            webview.settings["ALLOW_DOWNLOADS"] = True
            webview.create_window(
                "Consumer Intelligence Studio", url, width=1280, height=840
            )
            webview.start()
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
