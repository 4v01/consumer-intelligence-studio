"""Run the extension code against synthetic visible DOM and a local OCR worker."""

import functools
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import threading
from zipfile import ZipFile
from playwright.sync_api import sync_playwright
from build_kit import KIT


def run():
    with TemporaryDirectory() as tmp, ZipFile(KIT) as kit, sync_playwright() as pw:
        kit.extractall(tmp)
        ext = Path(tmp) / "collector"
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        page = browser.new_page()
        page.set_default_timeout(5000)
        key = "1" * 24
        url = "https://www.xiaohongshu.com/explore/" + key + "?ignored=1"
        search = (
            '<section class="note-item"><a class="cover" href="'
            + url
            + '"><img style="width:250px;height:334px"></a><span class="time">10-20</span><div>昵称 7</div></section>'
        )
        page.route(
            url,
            lambda route: route.fulfill(
                body=search, content_type="text/html;charset=utf-8"
            ),
        )
        page.goto(url)
        page.add_script_tag(path=str(ext / "read.js"))
        batch = page.evaluate("readCards()")
        note = batch["rows"][0]
        assert (
            note["content"] == ""
            and note["date_raw"] == "10-20"
            and note["pub_time"] == ""
        )
        assert "ignored" not in str(batch)
        assert page.evaluate("id=>readCards('cover',id)", key)["w"] == 250
        page.evaluate(
            """()=>document.body.innerHTML='<div id="noteContainer"><div class="note-content"><div id="detail-desc">想找活动 <a>#新品</a></div><span class="date">编辑于 2025-10-21</span></div><span class="date">2025-09-01</span></div>'"""
        )
        detail = page.evaluate("readCards('detail')")
        assert (
            detail["rows"][0]["tags"] == ["#新品"] and not detail["rows"][0]["pub_time"]
        )
        page.evaluate(
            """()=>document.querySelector('.date').innerText='2025年10月20日'"""
        )
        detail = page.evaluate("readCards('detail')")
        assert detail["rows"][0]["pub_time"] == "2025-10-20"
        with ThreadingHTTPServer(
            ("127.0.0.1", 0),
            functools.partial(SimpleHTTPRequestHandler, directory=str(ext)),
        ) as srv:
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            page.add_init_script(
                """window.chrome={runtime:{getURL:file=>new URL(file,location.href).href},tabs:{query:async()=>[{}]},storage:{session:{get:async()=>({}),set:async()=>{}}}}"""
            )
            page.goto(f"http://127.0.0.1:{srv.server_port}/popup.html")
            page.evaluate("s=>{batch=s;render()}", batch)
            page.get_by_text("手填封面").click()
            page.locator("textarea").fill("求折扣")
            page.get_by_text("确认封面文字").click()
            page.evaluate("d=>mergeNote(batch,d)", detail)
            updated = page.evaluate("batch.rows[0]")
            assert (
                updated["cover_text"] == "求折扣"
                and updated["headline"] == ""
                and updated["content"] == "想找活动 #新品\n求折扣"
            )
            text = page.evaluate(
                """async()=>{const c=document.createElement('canvas');c.width=500;c.height=650;let ctx=c.getContext('2d');ctx.fillStyle='#fffaf0';ctx.fillRect(0,0,500,650);ctx.font='bold 48px "Noto Sans CJK SC"';ctx.fillStyle='#462714';ctx.fillText('求周大福',55,290);ctx.fillText('soinlove折扣',55,365);return await Promise.race([recognizeCover(c),new Promise(r=>setTimeout(()=>r('TIMEOUT'),15000))])}"""
            )
            print("synthetic OCR:", text)
            assert "soinlove" in text.lower() and "折扣" in text.replace(" ", "")
            srv.shutdown()
        browser.close()


if __name__ == "__main__":
    run()
