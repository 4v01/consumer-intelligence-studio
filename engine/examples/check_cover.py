"""Run the extension code against synthetic visible DOM and a local OCR worker."""

import functools
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import threading
from zipfile import ZipFile
from playwright.sync_api import sync_playwright
from io import BytesIO
from build_kit import extension


def run():
    with TemporaryDirectory() as tmp, ZipFile(BytesIO(extension())) as kit, sync_playwright() as pw:
        kit.extractall(tmp)
        ext = Path(tmp)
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
        for name, expected in [
            ("SOINLOVE", "品牌同名"),
            ("周大福小金（示例路北段）", "疑似门店销售"),
            ("周大福爱好者", "未见账号线索"),
        ]:
            signal = page.evaluate(
                """name=>{
              let box=document.querySelector('.author-wrapper');
              if(!box){box=document.createElement('div');box.className='author-wrapper';box.innerHTML='<span class="name"></span>';document.querySelector('section').append(box)}
              box.querySelector('span').innerText=name;
              return readCards().rows[0];
            }""",
                name,
            )
            assert signal["account_signal"] == expected and name not in str(signal)
        page.evaluate(
            """()=>{document.querySelector('section').insertAdjacentHTML('beforeend','<a href="/user/profile/bbbbbbbbbbbbbbbbbbbbbbbb">用户</a>');}"""
        )
        assert "transientAuthor" not in page.evaluate("readCards('discover').rows[0]")
        assert (
            page.evaluate("readCards('discover','',true).rows[0].transientAuthor")
            == "b" * 24
        )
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
            page.add_init_script("""{
              let saved={},active=2;
              const c=document.createElement("canvas"); c.width=500;c.height=650;
              const g=c.getContext("2d");g.fillStyle="white";g.fillRect(0,0,500,650);g.fillStyle="black";g.font='bold 48px "Noto Sans CJK SC"';
              g.fillText("求周大福",55,290);g.fillText("soinlove折扣",55,365);
              window.testApi={
                tabs:{query:async()=>[{id:active}],getCurrent:async()=>({id:2,windowId:1}),
                  update:async id=>({id:active=id,windowId:1}),captureVisibleTab:async()=>c.toDataURL()},
                storage:{local:{set:async obj=>saved=structuredClone(obj),get:async()=>structuredClone(saved)}},
                scripting:{executeScript:async({func,args})=>{
                const result=func.name==="inspect"?{path:"/search_result",keyword:"fixture"}:
                  args[0]==="discover"?{diag:{matched_links:1},rows:[{id:"a".repeat(24),headline:"",body:"#新品",content:"#新品",visit:"https://www.xiaohongshu.com/explore/"+"a".repeat(24)}]}:
                  args[0]==="center"?{y:0}:{x:0,y:0,w:250,h:325,vw:250,vh:325};
                return [{result}]}},
                runtime:{getURL:file=>new URL(file,location.href).href}
              }
            }""")
            page.route(
                "**/batch.html*",
                lambda r: r.fulfill(
                    body=(ext / "batch.html")
                    .read_text()
                    .replace(
                        '<script src="read.js">',
                        '<script>window.chrome=testApi</script><script src="read.js">',
                    ),
                    content_type="text/html;charset=utf-8",
                ),
            )
            page.goto(f"http://127.0.0.1:{srv.server_port}/batch.html#1")
            page.evaluate(
                """async()=>{job={ocrMode:"empty",keyword:"fixture",limit:1,scrolls:0,targets:[],exclude:[],unmatched:[],rows:[],threads:[],diag:{},discovering:true};await discover();}"""
            )
            candidate = page.evaluate("job.rows[0]")
            assert (
                "soinlove" in candidate["cover_candidate"].lower()
                and candidate["content"] == "#新品"
            ), candidate
            page.locator("#covers textarea").fill("求周大福 soinlove折扣")
            page.get_by_text("确认采用", exact=True).click()
            page.wait_for_function("job.diag.ocr_confirmed===1")
            assert page.evaluate(
                "job.rows[0].content.includes('折扣') && job.diag.tags_only===0"
            )
            print("Batch OCR and confirmation OK")
            srv.shutdown()
        browser.close()


if __name__ == "__main__":
    run()
