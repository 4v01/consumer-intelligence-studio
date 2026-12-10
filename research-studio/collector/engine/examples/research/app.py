import json,os,threading,webbrowser,hashlib
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
from data import Store,body,evidence,export,import_rows,interaction
from collector import PLATFORMS,collect
from model import analyze
import reports,temporal,adjudication

BASE=Path(__file__).resolve().parent
FOLDER=Path(os.getenv("WINNIE_DATA",str(BASE/"local-data")))
FOLDER.mkdir(exist_ok=True,parents=True)
DB=Store(FOLDER)
reports.init(DB)
temporal.init(DB)
from collections import OrderedDict
from uuid import uuid4
from hit_index import relations
LOCK=threading.Lock()
views=OrderedDict()
view_lock=threading.Lock()

def report_view(params,report,stop):
    token=params.get("view",[""])[0]
    if token:
        with view_lock:
            cached=views.get(token)
        if not cached or cached[0]!=report:raise ValueError("报告视图已过期，请刷新项目后重新导出")
        return token,cached[1]
    state=temporal.project(DB,report,reports.subset(DB,report,DB.state()),stop)
    keys={(run,r["platform"],str(r["id"])) for run,_,r in state["hits"]}
    state["relations"]=[v for v in relations(DB,report) if (v[0],v[3],v[4]) in keys]
    token=uuid4().hex
    with view_lock:
        views[token]=(report,state)
        if len(views)>8:views.popitem(last=False)
    return token,state

with DB.connect() as db:
    db.execute("CREATE TABLE IF NOT EXISTS analyses(hash TEXT PRIMARY KEY,payload TEXT)")
def signature(row):
    return hashlib.sha256(body(row).encode()).hexdigest()
def state():
    s=DB.state()
    with DB.connect() as db:
        labels=dict(db.execute("SELECT hash,payload FROM analyses"))
    for _,_,row in s['hits']:
        if signature(row) in labels:row["analysis"]=json.loads(labels[signature(row)])
        row["evidence"]=evidence(body(row))
        row["interaction"]=interaction(row)
    return s
def run_live(i,p,k,n):
    try:
        result=collect(p,k,n,lambda r:DB.add(i,r),lambda m:DB.status(i,"运行中",m),FOLDER)
        DB.status(i,*result)
    except Exception as e:
        DB.status(i,"采集失败",str(e)[:400])
    finally:LOCK.release()
class Handler(BaseHTTPRequestHandler):
    def reply(self,code,typ,blob):
        self.send_response(code);self.send_header("Content-Type",typ);self.send_header("Content-Length",str(len(blob)));self.send_header("Cache-Control","no-store");self.end_headers();self.wfile.write(blob)
    def obj(self,obj,code=200):
        self.reply(code,"application/json; charset=utf-8",json.dumps(obj,ensure_ascii=False).encode())
    def do_GET(self):
        if self.headers.get("Host")!=f"127.0.0.1:{self.server.server_port}":return self.obj({"error":"请通过本机地址打开"},403)
        path=urlsplit(self.path)
        if path.path=="/":self.reply(200,"text/html; charset=utf-8",(BASE/"templates/report.html").read_bytes())
        elif path.path=="/plans":
            with DB.connect() as c:plans=[[i,json.loads(p)] for i,p in c.execute("SELECT id,plan FROM reports ORDER BY id DESC")]
            self.obj({"plans":plans,"busy":LOCK.locked()})
        elif path.path in ("/results","/period.xlsx","/deck.pptx","/topics"):
            try:
                params=parse_qs(path.query);i=int(params["id"][0]);plan=reports.get(DB,i)
                stop=temporal.cutoff(params.get("mode",["latest"])[0],plan["end"],params.get("cutoff",[None])[0])
                view,s=report_view(params,i,stop)
                policy=stop.astimezone(temporal.CST).isoformat() if stop else "最新回看"
                if path.path=="/results":
                    result=reports.summary(s);result["ranges"],history=temporal.describe(s)
                    latest={}
                    for _,_,raw in s["hits"]:latest.setdefault((raw["platform"],raw["id"]),raw)
                    for row in result["rows"]:
                        key=(row["platform"],row["id"]);raw=latest[key]
                        row.update(history=history[key],version=temporal.fingerprint(raw),channels=raw["channels"],original=raw.get("original_sentiment"))
                    result.update(policy=policy,view=view,relations=s["relations"]);self.obj(result)
                elif path.path=="/topics":
                    from statistics_studio import run
                    self.obj(run(reports.summary(s)["rows"]))
                elif path.path=="/deck.pptx":
                    from deck import render
                    result=reports.summary(s);result["policy"]=policy
                    self.reply(200,"application/vnd.openxmlformats-officedocument.presentationml.presentation",render(result,params.get("pages",["volume"])[0].split(","),plan["start"]+" 至 "+plan["end"]))
                else:self.reply(200,"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",reports.workbook(DB,i,s,policy))
            except (KeyError,ValueError) as e:self.obj({"error":str(e)},400)
        elif path.path=="/tools":self.reply(200,"text/html; charset=utf-8",(BASE/"templates/import.html").read_bytes())
        elif path.path=="/state":self.obj(state())
        elif path.path=="/report.xlsx":
            try:
                params=parse_qs(path.query);group=params.get("group",["live"])[0];q=params.get("text",[""])[0].casefold()
                s=state()
                if group in ("history","live"):
                    source="历史工作簿" if group=="history" else "页面详情"
                    s["hits"]=[h for h in s["hits"] if h[2]["source"]==source]
                    s["runs"]=[r for r in s["runs"] if (r[4]=="历史回放" if group=="history" else r[4] not in ("历史回放","导入完成"))]
                keys={}
                for _,_,r in s["hits"]:
                    if group not in ("history","live"):break
                    keys.setdefault((r["platform"],r["id"]),q in body(r).casefold())
                s["hits"]=[h for h in s["hits"] if keys.get((h[2]["platform"],h[2]["id"]),q in body(h[2]).casefold())]
                blob=export(s,0 if group in ("history","live") else int(group))
            except ValueError:return self.obj({"error":"任务编号无效"},400)
            self.reply(200,"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",blob)
        else:self.obj({},404)
    def do_POST(self):
        try:
            host=f"127.0.0.1:{self.server.server_port}"
            if self.headers.get("Host")!=host or self.headers.get("Origin") not in (None,"http://"+host) or self.headers.get("X-Winnie")!="local":
                return self.obj({"error":"仅支持本机工作台"},403)
            n=int(self.headers.get("Content-Length",0))
            if n>16*1024*1024:raise ValueError("文件上限 16 MB")
            blob=self.rfile.read(n)
            if self.path=="/import":
                rows=list(import_rows(blob))
                if not rows:raise ValueError("未发现可识别的作品链接")
                i=DB.start(rows[0]["platform"],"仓库 Excel 导入")
                for r in rows:DB.add(i,r)
                DB.status(i,"导入完成",f"{len(rows)} 行有效记录")
            else:
                d=json.loads(blob or b"{}")
                if self.path=="/resume":
                    pid=int(d["report"]);plan=reports.get(DB,pid)
                    with DB.connect() as c:
                        if not c.execute("SELECT 1 FROM candidates c JOIN parts p ON p.run=c.run WHERE p.report=? AND c.done=0 AND (SELECT count(*) FROM hits h WHERE h.run=c.run)<? LIMIT 1",(pid,plan['limit'])).fetchone():raise ValueError("没有待续采的已发现链接")
                    if not LOCK.acquire(False):raise ValueError("已有任务运行中")
                    threading.Thread(target=reports.resume,args=(DB,pid,plan,FOLDER,LOCK),daemon=True).start()
                elif self.path=="/revisit":
                    pid=int(d["report"]);reports.get(DB,pid)
                    with DB.connect() as c:
                        if not c.execute("SELECT 1 FROM watch WHERE report=?",(pid,)).fetchone():raise ValueError("尚无重点帖")
                    if not LOCK.acquire(False):raise ValueError("已有任务运行中")
                    threading.Thread(target=reports.revisit,args=(DB,pid,FOLDER,LOCK),daemon=True).start()
                elif self.path in ("/review","/watch"):
                    pid=int(d["report"]);hits=reports.subset(DB,pid,DB.state())["hits"]
                    row=next((r for _,_,r in hits if r["id"]==d["id"] and r["platform"]==d["platform"]),None)
                    if not row:raise ValueError("未知内容")
                    if self.path=="/watch":
                        from collector import identity
                        if identity(row["platform"],row["url"])!=row["id"]:raise ValueError("当前链接无法直接回访")
                        with DB.connect() as c:c.execute("INSERT OR REPLACE INTO watch VALUES(?,?,?,?)",(pid,row["platform"],row["id"],row["url"]))
                    else:
                        ch=d["channel"]
                        value=analyze(d["model"],body(row)) if ch=="local" else d["value"]
                        adjudication.record(DB,pid,row,ch,value,d["version"])
                elif self.path in ("/new","/rerun"):
                    p=reports.plan(d) if self.path=="/new" else reports.get(DB,int(d["id"]))
                    if not LOCK.acquire(False):raise ValueError("正在运行其他任务")
                    i=reports.create(DB,p) if self.path=="/new" else int(d["id"])
                    threading.Thread(target=reports.execute,args=(DB,i,p,BASE,FOLDER,LOCK),daemon=True).start()
                    return self.obj({"id":i})
                elif self.path=="/history":
                    for p,rows in json.loads((BASE/"history.json").read_text(encoding="utf8")).items():
                        i=DB.start(p,"iPhone 16 · 历史回放")
                        for r in rows:DB.add(i,r)
                        DB.status(i,"历史回放","原工作簿样本，回放时间为本机导入时间")
                elif self.path=="/collect":
                    p=d["platform"];k=d["keyword"].strip();n=int(d["limit"])
                    if p not in PLATFORMS or not k or len(k)>160 or not 1<=n<=100:raise ValueError("请检查任务参数")
                    if not LOCK.acquire(False):raise ValueError("已有采集任务正在运行")
                    i=DB.start(p,k)
                    threading.Thread(target=run_live,args=(i,p,k,n),daemon=True).start()
                elif self.path=="/analyze":
                    s=DB.state()
                    r=next(r for i,_,r in s["hits"] if i==d["run"] and r["id"]==d["id"] and r["platform"]==d["platform"])
                    result=analyze(d["model"],body(r))
                    with DB.connect() as db:db.execute("INSERT OR REPLACE INTO analyses VALUES(?,?)",(signature(r),json.dumps(result,ensure_ascii=False)))
                else:return self.obj({},404)
            self.obj({"ok":True})
        except Exception as e:self.obj({"error":str(e)[:450] or "操作失败"},400)
if __name__=="__main__":
    server=ThreadingHTTPServer(("127.0.0.1",int(os.getenv("WINNIE_PORT","8765"))),Handler)
    url=f"http://127.0.0.1:{server.server_port}";print(url,flush=True)
    if not os.getenv("WINNIE_NO_OPEN"):webbrowser.open(url)
    server.serve_forever()
