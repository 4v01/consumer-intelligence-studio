"""Offline two-page batch test. Browser APIs and social pages are simulated."""

import json
import shutil
from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path(__file__).parent / "collector"
(root.parents[1] / "build").mkdir(exist_ok=True)
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
    page = browser.new_page(viewport={"width": 1080, "height": 900})
    page.set_default_timeout(5000)

    def handle(route):
        path = route.request.url.split("/")[-1].split("#")[0]
        if path in (
            "batch.html",
            "batch.js",
            "merge.js",
            "read.js",
            "comments.js",
            "batch-ocr.js",
            "ocr.js",
        ):
            route.fulfill(path=root / path)
        else:
            route.fulfill(body="<html><body></body></html>", content_type="text/html")

    page.route("**/*", handle)
    page.add_init_script("""{
    let storage={}, blocked=true;
    const source=document.createElement('iframe');
    window.chrome={
        storage:{local:{get:async()=>structuredClone(storage),set:async value=>{storage=structuredClone(value)}}},
        scripting:{executeScript:async({func,args})=>[{result:source.contentWindow.eval('('+func.toString()+')')(...args)}]},
        tabs:{update:async(id,{url})=>{
            const w=source.contentWindow;
            w.history.replaceState({},'',url);
            w.document.body.innerHTML='<section class="note-content"><div id="detail-desc">笔记正文 #测试</div><time>10-20</time></section><div class="comment-item" id="comment-123"><span class="content">评论</span><time>昨天</time></div>';
            if(blocked && url.includes('bbbb')){blocked=false;w.document.title='安全验证'}
        }}
    };
    window.prepare=async()=>{
        source.src='/search_result?keyword=fixture';
        await new Promise(r=>{source.onload=r;document.body.append(source)});
        const w=source.contentWindow;
        w.document.body.innerHTML=['a','b'].map(x=>'<article><a href="/explore/'+x.repeat(24)+'?temporary=secret"><h2>示例作品 '+x+'</h2></a></article>').join('');
        source.style.position='absolute';source.style.left='-9999px';
    };
    const timer=window.setTimeout;
    window.setTimeout=(cb,ms,...args)=>timer(cb,ms<20000?10:ms,...args);
    }""")
    page.goto("https://www.xiaohongshu.com/batch.html#1")
    page.evaluate("prepare()")
    page.fill("#limit", "2")
    page.click("#start")
    page.wait_for_function(
        "document.querySelector('#status').textContent.includes('已停止')"
    )
    assert page.evaluate("job.rows.filter(r=>r.complete).length") == 1
    page.evaluate("document.querySelector('iframe').contentDocument.title=''")
    page.click("#resume")
    page.wait_for_function(
        "document.querySelector('#status').textContent.includes('本轮结束')"
    )
    page.screenshot(path=str(root.parents[1] / "build" / "batch.png"), full_page=True)
    with page.expect_download() as dl:
        page.click("#save")
    raw = dl.value.path().read_text()
    assert "secret" not in raw
    output = json.loads(raw)
    assert len(output["threads"]) == 2
    assert all(
        len(t["rows"]) == 1 and t["rows"][0]["date_raw"] == "昨天"
        for t in output["threads"]
    )
    assert all(row["body"] and row["tags"] for row in output["rows"])
    print(
        "Batch checkpoint, stop, resume, detail, comment deduplication and export passed"
    )
    page.on("dialog", lambda dialog: dialog.accept())
    page.locator("summary").click()
    old = dict(
        schema="studio.capture.2",
        platform="小红书",
        rows=[
            dict(url="https://www.xiaohongshu.com/explore/" + char * 24)
            for char in ("a", "c")
        ],
    )
    page.locator("#old").set_input_files(
        dict(
            name="old.json",
            mimeType="application/json",
            buffer=json.dumps(old).encode(),
        )
    )
    page.fill("#scrolls", "0")
    for skip, expected in [(False, "a"), (True, "b")]:
        page.evaluate("prepare()")
        page.locator("#skipOld").set_checked(skip)
        page.click("#start")
        page.wait_for_function(
            "arg=>job.rows.length===1 && job.rows[0].complete && job.rows[0].id===arg && !running",
            arg=expected * 24,
        )
        assert page.evaluate("job.unmatched") == ([] if skip else ["c" * 24])
    print("History filters passed")
    browser.close()
