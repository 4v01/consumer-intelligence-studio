"""Visible, operator-initiated collection in a Studio-only browser."""

from contextlib import closing
from pathlib import Path
import shutil
import sys
import threading
import time
from urllib.parse import quote, urlsplit, parse_qs, unquote

from consumer_intelligence import fieldwork, intake

from .paths import ROOT as ENGINE
ROOT = ENGINE / "examples/collector"
TARGETS = {
    "小红书": "https://www.xiaohongshu.com/search_result?keyword=",
    "抖音": "https://www.douyin.com/search/",
}
# Check only visible UI signals. No request interception or account details.
STATE = """() => {
const visible=n=>n && n.getClientRects().length && getComputedStyle(n).visibility!=='hidden';
const any=s=>Array.from(document.querySelectorAll(s)).some(visible);
if (/安全验证|验证码中间页/.test(document.title) || /请完成验证|请进行安全验证|操作频繁|访问异常/.test(document.body?.innerText||"") || any('#captcha_container,[class*="captcha-verify"]')) return 'verify';
if(any('.login-container,.login-modal,[data-e2e="login-modal"],[class*="login-panel"]') || /登录后查看搜索结果|请先登录|扫码登录/.test(document.body?.innerText||''))return 'login';
if(any('header a[href*="/user/profile/"],.user.side-bar-component a[href*="/user/profile/"],.side-bar a[href*="/user/profile/"],[data-e2e="user-avatar"],[data-e2e="user-info"] a[href*="/user/"],a[href^="/user/self"]'))return 'ready';
return 'unknown';
}"""


class Stop(Exception):
    pass


def options(req):
    name = req.get("project", "").strip()
    if not 1 <= len(name) <= 120:
        raise ValueError("请填写项目名")
    link = req.get("post", "").strip()
    if link:
        platform, _, canonical = intake.identity(link)
        return name, "", [(platform, canonical)]
    term = req.get("keyword", "").strip()
    sites = req.get("sites", [])
    if not 1 <= len(term) <= 80 or term in (".", ".."):
        raise ValueError("请填写关键词")
    if not isinstance(sites, list) or not sites or not all(s in TARGETS for s in sites):
        raise ValueError("请选择平台")
    return (
        name,
        term,
        [(s, TARGETS[s] + quote(term, safe="")) for s in dict.fromkeys(sites)],
    )


def same_target(url, target):
    u, w = urlsplit(url), urlsplit(target)
    if u.scheme != "https" or u.netloc != w.netloc:
        return False
    if w.path == "/search_result":
        return u.path == w.path and parse_qs(u.query).get("keyword") == parse_qs(
            w.query
        ).get("keyword")
    return unquote(u.path).rstrip("/") == unquote(w.path).rstrip("/")


def launch(pw, profile):
    opts = dict(
        headless=False, accept_downloads=False, viewport={"width": 1160, "height": 820}
    )
    if sys.platform == "darwin" and Path("/Applications/Google Chrome.app").exists():
        opts["channel"] = "chrome"
    elif sys.platform == "linux" and shutil.which("chromium"):
        opts["executable_path"] = shutil.which("chromium")
    if profile:
        profile.mkdir(parents=True, exist_ok=True, mode=0o700)
        return pw.chromium.launch_persistent_context(str(profile), **opts)
    browser = pw.chromium.launch(
        headless=False,
        **{k: v for k, v in opts.items() if k in ("channel", "executable_path")},
    )
    return browser.new_context(accept_downloads=False, viewport=opts["viewport"])


class Guided:
    def __init__(self, folder, open_db):
        self.folder, self.open_db = folder, open_db
        self.lock = threading.RLock()
        self.cancel = threading.Event()
        self.confirm = threading.Event()
        self.thread = None
        self.state = dict(phase="idle", running=False, results=[])

    def update(self, **fields):
        with self.lock:
            self.state.update(fields)

    def control(self, req):
        with self.lock:
            action = req.get("action")
            if action == "start":
                if self.state["running"]:
                    raise ValueError("已有采集任务在运行")
                project, term, targets = options(req)
                self.cancel.clear()
                self.confirm.clear()
                self.state = dict(
                    phase="opening",
                    running=True,
                    project=project,
                    results=[],
                    message="正在打开采集专用窗口…",
                )
                self.thread = threading.Thread(
                    target=self.run,
                    args=(project, term, targets, req.get("remember") is True),
                    daemon=True,
                )
                self.thread.start()
            elif action == "stop" and self.state["running"]:
                self.cancel.set()
                self.state.update(phase="stopping", message="正在关闭专用窗口…")
            elif action == "resume" and self.state["phase"] == "waiting":
                self.confirm.set()
            return dict(self.state)

    def close(self):
        self.cancel.set()
        if self.thread:
            self.thread.join(timeout=18)

    def check(self):
        if self.cancel.is_set():
            raise Stop("已停止。已入库的结果保留。")

    def run(self, project, term, targets, remember):
        phase, msg = "done", "采集完成"
        results = []
        try:
            from playwright.sync_api import sync_playwright

            with sync_playwright() as pw:
                for site, url in targets:
                    self.check()
                    self.update(phase="opening", message=f"{site} · 正在打开官网")
                    profile = (
                        self.folder
                        / "browser-profiles"
                        / ("red" if site == "小红书" else "dy")
                        if remember
                        else None
                    )
                    try:
                        ctx = launch(pw, profile)
                    except Exception:
                        raise Stop(
                            "专用浏览器启动失败，请关闭其他 Studio 专用窗口，检查 Chrome 安装后重新启动 Studio。"
                        )
                    try:
                        page = ctx.pages[0] if ctx.pages else ctx.new_page()
                        page.set_default_timeout(12000)
                        page.goto(url, wait_until="domcontentloaded")
                        payload = self.collect(page, site, url, bool(term))
                        self.check()
                        self.update(phase="saving", message=f"{site} · 正在归档")
                        with closing(self.open_db(self.folder)) as db:
                            result = fieldwork.history(
                                db, dict(name=project, keyword=term, file=payload)
                            )
                        results.append(
                            dict(site=site, post="" if term else url, **result)
                        )
                        self.update(results=results.copy())
                    finally:
                        browser = ctx.browser
                        ctx.close()
                        if browser and browser.is_connected():
                            browser.close()
        except ImportError:
            phase, msg = "paused", "请双击 Studio-Tools.command 选择 1 安装登录采集组件，再重启工作台。"
        except Stop as exc:
            phase, msg = "paused", str(exc)
        except Exception:
            phase, msg = (
                "paused",
                "窗口已关闭、页面超时或数据校验失败。请核对官网与网络后重试。",
            )
        finally:
            self.update(running=False, phase=phase, message=msg)

    def collect(self, page, site, url, search):
        host = urlsplit(url).hostname
        reader = (ROOT / ("read.js" if search else "comments.js")).read_text()
        self.confirm.clear()
        deadline = time.monotonic() + 300
        authorized = False
        since = None
        while time.monotonic() < deadline:
            self.check()
            if page.is_closed():
                raise Stop("已关闭登录窗口。可重新开始。")
            u = urlsplit(page.url)
            if u.scheme != "https" or u.hostname != host:
                raise Stop("页面离开平台官网，已停止。")
            try:
                state = page.evaluate(STATE)
            except Exception:
                self.cancel.wait(0.6)
                continue
            if state == "verify":
                raise Stop("平台要求安全验证，已停止自动任务。请稍后在官网核实。")
            if state == "login":
                self.confirm.clear()
                authorized = False
                since = None
                self.update(
                    phase="login", message=f"{site} · 请在官网完成登录，成功后自动继续"
                )
            elif state == "ready" or authorized or self.confirm.is_set():
                if not authorized:
                    authorized = True
                    since = time.monotonic()
                    self.update(phase="reading", message=f"{site} · 正在等待可见内容")
                    if not same_target(page.url, url):
                        page.goto(url, wait_until="domcontentloaded")
                        continue
                if time.monotonic() - since > 24:
                    raise Stop(f"{site} · 未识别到可采内容，请检查登录状态或使用扩展。")
                if time.monotonic() - since > 1.5:
                    expression = (
                        "() => {"
                        + reader
                        + "\nreturn "
                        + ("readCards()" if search else "readThread()")
                        + ";}"
                    )
                    data = page.evaluate(expression)
                    if not same_target(page.url, url):
                        raise Stop("当前页面已改变，请重新发起采集。")
                    if data.get("rows"):
                        if search:
                            if data["platform"] != site or not any(
                                r.get("content") for r in data["rows"]
                            ):
                                raise Stop("页面未提供可用标题，请用扩展补采。")
                            for r in data["rows"]:
                                r["observed_at"] = data["captured_at"]
                        elif (
                            intake.identity(data["url"])[:2] != intake.identity(url)[:2]
                        ):
                            raise Stop("当前作品已变化，已停止。")
                        return data
            else:
                self.update(
                    phase="waiting",
                    message=f"{site} · 请在官网登录。若已登录但未自动继续，点击下方按钮。",
                )
            self.cancel.wait(0.8)
        raise Stop("等待登录超过 5 分钟，请重新开始。")
