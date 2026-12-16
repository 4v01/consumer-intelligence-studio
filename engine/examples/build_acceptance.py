"""Package the output of check_intake.py into a single offline inspection page."""

from base64 import b64encode
from pathlib import Path
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "build/acceptance"
DEST = ROOT.parent / "delivery"


def encoded(blob):
    return b64encode(blob).decode("ascii")


def build():
    buf = BytesIO()
    with ZipFile(buf, "w", compression=ZIP_DEFLATED) as z:
        for p in sorted((ROOT / "examples/collector").iterdir()):
            if p.is_file():
                z.write(p, p.name)
    gallery = [
        (
            "collect",
            "采集核对",
            "两条模拟搜索卡片。实际云端匿名访问小红书未取得笔记，抖音返回验证码。尚未验证真实平台采集成功率。",
        ),
        (
            "warehouse",
            "仓库回放",
            "来自 2024 年 iPhone 16 历史工作簿。小红书 106 条，抖音 315 条，共 421 个独立作品编号。",
        ),
        (
            "review",
            "人工复核",
            "模拟案例。上条已判正面，本条对工费不满。划选连续原文作为证据后，记录复核人和理由。",
        ),
        (
            "complete",
            "版本交付",
            "模拟案例。两条均已复核，无排除项。下一页可实际操作这份报告的看板。",
        ),
    ]
    page = """<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Studio · 双平台采集与复核验收</title>
<style>
*{box-sizing:border-box}body{margin:auto;max-width:1460px;background:#f4f5f0;color:#193e35;font:15px/1.6 system-ui;padding:28px}
header,nav{display:flex;align-items:center;gap:10px;flex-wrap:wrap}header{justify-content:space-between}b{letter-spacing:2px;color:#886737;font-size:12px}h1{font-size:clamp(20px,3vw,30px);margin:4px 0 14px}button,a{display:inline-block;font:inherit;cursor:pointer;background:#fff;border:1px solid #d0dbd4;border-radius:9px;padding:8px 14px;color:inherit;text-decoration:none}button[aria-pressed=true],a:hover{color:white;background:#174a3e}small{color:#527067}p{margin:15px 0}img,iframe{width:100%;display:block;border-radius:14px;border:1px solid #d8dfd7}img{cursor:zoom-in;max-width:1100px;margin:auto}img.zoom{max-width:none;min-width:1360px;cursor:zoom-out}iframe{height:80vh;background:white}[hidden]{display:none}section{overflow:auto}footer{margin-top:18px} @media(max-width:650px){body{padding:14px}button,a{padding:6px 10px;font-size:13px}}</style>
<header><div><b>STUDIO　 /　 ACCEPTANCE</b><h1>从作品采集到人工复核</h1></div><div>
"""
    page += f'<a download="Studio-Collector.zip" href="data:application/zip;base64,{encoded(buf.getvalue())}">扩展 ZIP ↓</a> <a download="SOINLOVE-demo.pptx" href="data:application/octet-stream;base64,{encoded((OUT/"review.pptx").read_bytes())}">模拟 PPTX ↓</a></div></header><nav>'
    for i, title in enumerate([g[1] for g in gallery] + ["交互看板"]):
        page += f'<button onclick="selectTab({i})">0{i+1}　{title}</button>'
    page += "</nav>"
    for name, title, note in gallery:
        page += f'<section hidden><p><b>快照</b>　{note}</p><img alt="{title}" onclick="this.classList.toggle(\'zoom\')" src="data:image/png;base64,{encoded((OUT/(name+".png")).read_bytes())}"></section>'
    page += (
        '''<section hidden><p><b>交互演示</b>　两条模拟记录，正负各一条。可切换平台和查看原文。Python 回算需要本机服务。</p>
<iframe title="模拟报告" sandbox="allow-scripts allow-downloads"></iframe></section>
<footer><small>前四页是浏览器实测快照，可点图放大。第五页为交互看板。全部内容可离线查看。</small></footer>
<script>
function selectTab(n){
document.querySelectorAll('button').forEach((b,i)=>b.setAttribute('aria-pressed',i===n))
document.querySelectorAll('section').forEach((s,i)=>s.hidden=i!==n)
const f=document.querySelector('iframe')
if(n===4&&!f.srcdoc)f.srcdoc=new TextDecoder().decode(Uint8Array.from(atob("'''
        + encoded((OUT / "dashboard.html").read_bytes())
        + """"),c=>c.charCodeAt(0)))
}
selectTab(0)</script></html>"""
    )
    (DEST / "Studio_Acceptance.html").write_text(page, encoding="utf8")


if __name__ == "__main__":
    build()
