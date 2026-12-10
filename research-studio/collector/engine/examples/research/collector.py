"""Read rendered search cards and article fields from a dedicated browser profile."""
import os
import re
import shutil
import time
from pathlib import Path
from urllib.parse import quote, urlsplit
from playwright.sync_api import sync_playwright, TimeoutError as BrowserTimeout

PLATFORMS = {
    "小红书": ("xiaohongshu.com", "https://www.xiaohongshu.com/search_result?keyword=", r"/(?:explore|search_result|discovery/item)/([a-fA-F0-9]{24})(?:/|$)"),
    "抖音": ("douyin.com", "https://www.douyin.com/search/", r"/(?:video|note)/([0-9]{12,22})(?:/|$)"),
}

def identity(platform, url):
    u = urlsplit(url)
    domain, _, pattern = PLATFORMS[platform]
    if u.scheme != "https" or not (u.hostname == domain or (u.hostname or "").endswith("." + domain)):
        return None
    m = re.fullmatch(pattern, u.path)
    return m.group(1) if m else None

def count(value):
    if value is None:
        return None
    m = re.fullmatch(r"(\d+(?:\.\d+)?)(万|亿|[wW])?", str(value).strip().replace(",", ""))
    if m:
        return round(float(m[1]) * (100000000 if m[2] == "亿" else 10000 if m[2] else 1))

DETAIL = """() => {
 const val = (sel) => {const el=document.querySelector(sel); return el?.content || el?.innerText?.trim() || null};
 const jsonPosts=[];
 const visit=x=>{if(!x||typeof x!=='object')return;if(Array.isArray(x)){x.forEach(visit);return}if(['VideoObject','SocialMediaPosting','Article','BlogPosting','ImageObject'].includes(x['@type']))jsonPosts.push(x);if(x['@graph'])visit(x['@graph']);if(x.mainEntity)visit(x.mainEntity)};
 for(const tag of document.querySelectorAll('script[type="application/ld+json"]')){try{visit(JSON.parse(tag.textContent))}catch{}}
 const post=jsonPosts[0]||{};
 const get=(name)=>val('[data-e2e="'+name+'"]');
 const author=document.querySelector('#detail-title')?.closest('.note-container')?.querySelector('.author-wrapper a[href*="/user/profile/"]') || document.querySelector('[data-e2e="video-author-avatar"] a[href*="/user/"],a[data-e2e="video-author-avatar"]');
 return {title:val('#detail-title')||val('meta[property="og:title"]')||post.headline,body:val('#detail-desc')||get('video-desc')||val('meta[property="og:description"]')||post.articleBody||post.description,
 published:post.datePublished||post.uploadDate||val('meta[property="article:published_time"]')||document.querySelector('time[datetime]')?.dateTime||val('.note-container .date')||get('video-publish-time')||val('meta[itemprop="datePublished"]'),
 nick:val('.note-container .author-wrapper .username')||get('video-author-name'), uid:author?.pathname.split('/').filter(Boolean).pop(),
 likes:val('.note-container .like-wrapper .count')||get('video-player-digg'), comments:val('.note-container .chat-wrapper .count')||get('video-player-comment-count'),
 saves:val('.note-container .collect-wrapper .count')||get('video-player-collect'),shares:get('video-player-share'), views:val('meta[itemprop="interactionCount"][content][data-metric="views"]')};
}"""

def collect(platform, keyword, limit, emit, progress, folder, candidate_limit=None, seed_urls=(), direct=False, checkpoint=None):
    from playwright.sync_api import Error
    exe = os.environ.get("WINNIE_BROWSER")
    if not exe and os.name=="nt":
        for root in ("ProgramFiles(x86)","ProgramFiles","LOCALAPPDATA"):
            for rel in ("Microsoft/Edge/Application/msedge.exe","Google/Chrome/Application/chrome.exe"):
                candidate=Path(os.environ.get(root,"."))/rel
                if candidate.is_file():
                    exe=str(candidate)
                    break
            if exe:break
    with sync_playwright() as p:
        opts = {"executable_path": exe} if exe else {}
        ctx = p.chromium.launch_persistent_context(str(Path(folder)/"browser"),headless=os.environ.get("WINNIE_HEADLESS")=="1", **opts)
        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            try:
                if not direct:page.goto(PLATFORMS[platform][1]+quote(keyword),wait_until="domcontentloaded",timeout=30000)
            except BrowserTimeout:
                pass
            progress("等待搜索卡片，必要时请在采集窗口完成登录；等待时间可使用 WINNIE_DISCOVERY_SECONDS 配置")
            found = {identity(platform,url):{"url":url,"label":""} for url in seed_urls if identity(platform,url)}
            budget=candidate_limit or limit
            deadline=time.monotonic()+int(os.environ.get("WINNIE_DISCOVERY_SECONDS","300"))
            idle=0
            while not direct and len(found)<budget and time.monotonic()<deadline:
                before=len(found)
                for a in page.locator('a[href]').evaluate_all("(xs)=>xs.map(a=>({url:a.href,label:(a.querySelector('img')?.alt || a.getAttribute('title') || '').trim()}))"):
                    key=identity(platform,a["url"])
                    if key and (key not in found or not found[key]["label"]):
                        found[key]=a
                    if len(found)>=budget:
                        break
                if found:
                    idle=idle+1 if len(found)==before else 0
                    if idle>=4:
                        break
                    page.mouse.wheel(0,1000)
                page.wait_for_timeout(1100)
            if checkpoint:
                checkpoint("found",[a["url"] for a in found.values()])
            if not found and not direct:
                blocked=page.get_by_text(re.compile(r"扫码登录|请先登录|登录后查看|安全验证|请完成验证")).first
                if blocked.is_visible():
                    return "等待登录或验证超时","请在平台浏览器扫码并完成验证，然后按原条件复跑"
                return "未识别搜索结果","搜索页面没有可识别的作品卡片，请检查平台页面状态后复跑"
            detail=ctx.new_page()
            good=0
            failures=0;filtered=0
            for examined,(key,a) in enumerate(found.items(),1):
                progress(f"正在读取详情 {examined}／{len(found)}")
                try:
                    detail.goto(a['url'],wait_until="domcontentloaded",timeout=16000)
                    detail.wait_for_selector('#detail-desc,#detail-title,[data-e2e="video-desc"],meta[property="og:description"],script[type="application/ld+json"]',state='attached',timeout=5500)
                    if identity(platform,detail.url)!=key or re.search(r"log in|登录|安全验证",detail.title(),re.I):
                        failures+=1
                        continue
                    row=detail.evaluate(DETAIL)
                    if not (row.get("body") or row.get("title")):
                        failures+=1
                        continue
                    row["metric_display"]={k:row.get(k) for k in ("likes","comments","saves","shares","views")}
                    for k in ("likes","comments","saves","shares","views"):
                        row[k]=count(row.get(k))
                    row.update(id=key,url=a["url"],platform=platform,source="页面详情")
                    row["comment_sample"]=detail.evaluate(COMMENTS)
                    if emit(row) is not False:
                        good+=1
                    else:filtered+=1
                    if checkpoint:checkpoint("done",[a["url"]])
                    if good>=limit:
                        break
                except Error:
                    failures+=1
                    continue
            return ("达到目标" if good==limit else "部分完成" if good else "未取得详情", f"识别 {len(found)} 个候选，纳入 {good} 条，过滤 {filtered} 条，详情失败 {failures} 条；目标 {limit}")
        finally:
            ctx.close()

COMMENTS = """() => Array.from(document.querySelectorAll('.comment-item[id],[data-e2e="comment-item"][data-id]')).map(el=>{
 const text=el.querySelector('.content,[data-e2e="comment-level-1"]')?.innerText;
 const likes=el.querySelector('.like .count,.like-wrapper .count,[data-e2e="comment-like-count"]')?.innerText;
 return {id:el.dataset.id||el.id,text,parent:el.dataset.parentId||el.parentElement?.closest('.comment-item[id],[data-e2e="comment-item"][data-id]')?.id||null,likes:likes||null,published:el.querySelector("time")?.dateTime||el.querySelector(".date")?.innerText||null};
}).filter(c=>c.id&&c.text)"""
