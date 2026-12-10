import json
import re
import sqlite3
from datetime import datetime,timezone
from pathlib import Path
from io import BytesIO
from openpyxl import Workbook,load_workbook
from collector import count

HEAD=["数据范围","发帖时间","阅读/播放","互动数","转发数","粉丝数","用户UID","评论数","用户昵称","用户点赞数","内容ID","Url","正文"]
LABELS={"发热":("发热","烫手","发烫","温控","散热"),"续航":("续航","耗电","掉电","电池"),"影像":("拍照","影像","成像","相机"),"屏幕":("屏幕","显示","刷新率")}
def evidence(text):
    result=[]
    for sentence in re.split(r"[。！？!?；;\n，,]|但是|但",text):
        for aspect,terms in LABELS.items():
            if any(t in sentence for t in terms):
                pos=any(t in sentence for t in ("不错","满意","优秀","很好","不烫","不发热","耐用","改善"))
                neg=any(t in sentence for t in ("太差","糟糕","严重","差劲","烫手","发烫","太快","失望"))
                result.append([aspect,"待复核" if pos==neg else "正面" if pos else "负面",sentence.strip()])
    return result

def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
class Store:
    def __init__(self,folder):
        self.path=Path(folder)/"monitor.db"
        with self.connect() as c:
            c.executescript("""PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS runs(id INTEGER PRIMARY KEY,platform TEXT,keyword TEXT,started TEXT,status TEXT,message TEXT);
            CREATE TABLE IF NOT EXISTS run_events(seq INTEGER PRIMARY KEY,run INTEGER,stamp TEXT,status TEXT,message TEXT);
            CREATE TABLE IF NOT EXISTS hits(run INTEGER,platform TEXT,id TEXT,observed TEXT,payload TEXT,PRIMARY KEY(run,platform,id));
            UPDATE runs SET status='已中断' WHERE status='运行中';""")
    def connect(self):
        c=sqlite3.connect(self.path,timeout=15)
        c.execute("PRAGMA foreign_keys=ON")
        return c
    def start(self,p,k):
        with self.connect() as c:
            i=c.execute("INSERT INTO runs VALUES(NULL,?,?,?,'运行中','')",(p,k,now())).lastrowid
            c.execute("INSERT INTO run_events(run,stamp,status,message) VALUES(?,?,?,?)",(i,now(),"运行中",""))
            return i
    def status(self,i,state,msg):
        with self.connect() as c:
            c.execute("UPDATE runs SET status=?,message=? WHERE id=?",(state,msg,i))
            c.execute("INSERT INTO run_events(run,stamp,status,message) VALUES(?,?,?,?)",(i,now(),state,msg))
    def add(self,i,row):
        with self.connect() as c:
            added=c.execute("INSERT OR IGNORE INTO hits VALUES(?,?,?,?,?)",(i,row['platform'],row['id'],now(),json.dumps(row,ensure_ascii=False)))
            if added.rowcount and getattr(self,"indexed",False):
                from hit_index import index
                index(c,i,row)
    def state(self):
        with self.connect() as c:
            runs=c.execute("SELECT r.*,count(h.id) FROM runs r LEFT JOIN hits h ON h.run=r.id GROUP BY r.id ORDER BY r.id DESC").fetchall()
            hits=c.execute("SELECT run,observed,payload FROM hits ORDER BY run DESC,id").fetchall()
        return {"runs":runs,"hits":[[i,t,json.loads(p)] for i,t,p in hits]}
def interaction(row):
    values=[row.get(k) for k in ("likes","comments","saves","shares")]
    return sum(values) if all(isinstance(v,int) for v in values) else None
def body(row):
    return "\n".join(dict.fromkeys(str(v) for v in (row.get("title"),row.get("body")) if v))
def export(state,run=0):
    wb=Workbook()
    ws=wb.active;ws.title="声量明细"
    hist=wb.create_sheet("采集快照"); aspects=wb.create_sheet("方面证据");log=wb.create_sheet("任务")
    def add(sheet,values):
        sheet.append(values)
        for cell in sheet[sheet.max_row]:
            if cell.data_type=="f":cell.data_type="s"
    add(ws,HEAD);add(hist,["任务","平台","关键词","内容ID","采集时间 UTC","单篇点赞","评论","收藏","分享","文本来源"]);add(aspects,["平台","内容ID","方面","情感","证据句","分析来源","整体情感"])
    add(log,["任务","平台","关键词","开始 UTC","状态","说明","取得条数"])
    runs={r[0]:r for r in state["runs"] if not run or r[0]==run}
    for r in runs.values():add(log,r)
    grouped={}
    for i,t,r in state["hits"]:
        if i not in runs:continue
        k=(r['platform'],r['id']);q=runs[i][2]
        grouped.setdefault(k,(r,[]))[1].append(q)
        add(hist,[i,k[0],q,k[1],t,*[r.get(x) for x in ('likes','comments','saves','shares','source')]])
    for (p,key),(r,queries) in grouped.items():
        add(ws,[p+" / "+"、".join(dict.fromkeys(queries)),r.get("published"),r.get("views"),interaction(r),r.get("shares"),r.get("fans"),r.get("uid"),r.get("comments"),r.get("nick"),r.get("author_likes"),key,r.get("url"),body(r)])
        for a in r.get("analysis",{}).get("aspects",[]):add(aspects,[p,key,*a,r.get("analysis",{}).get("model","规则"),r.get("analysis",{}).get("sentiment")])
    from openpyxl.styles import Font,PatternFill
    from openpyxl.utils import get_column_letter
    for sheet in wb:
        sheet.freeze_panes="A2";sheet.auto_filter.ref=sheet.dimensions
        for cell in sheet[1]:
            cell.font=Font(color="FFFFFF",bold=True);cell.fill=PatternFill("solid",fgColor="176857")
        for i,col in enumerate(sheet.columns,1):
            sheet.column_dimensions[get_column_letter(i)].width=min(65,max(13,max(len(str(c.value or "")) for c in col)+3))
    out=BytesIO();wb.save(out);return out.getvalue()

def import_rows(blob):
    book=load_workbook(BytesIO(blob),read_only=True,data_only=True)
    rows=book.active.values
    header=next(rows,())
    if {"pub_time","source","url","content"}<=set(header):
        from collector import identity
        from urllib.parse import urlsplit
        for values in rows:
            d=dict(zip(header,values))
            platform=str(d.get("source") or "").split(" ")[0]
            if platform not in ("小红书","抖音"):continue
            url=str(d.get("url") or "");u=urlsplit(url)
            ident=identity(platform,url)
            if not ident and platform=="抖音" and u.scheme=="https" and u.hostname=="www.iesdouyin.com":
                m=re.fullmatch(r"/share/(video|note)/(\d{12,22})/?",u.path)
                if m:ident=m[2];url=f"https://www.douyin.com/{m[1]}/{ident}"
            if ident:
                yield dict(platform=platform,id=ident,url=url,original_url=d.get("url"),published=str(d.get("pub_time") or ""),nick=d.get("author"),title=d.get("headline"),body=d.get("content"),original_sentiment=d.get("sentiment_c"),original_tag=d.get("Tag"),source="仓库 Excel")
        return
    p="小红书" if "笔记id" in header else "抖音" if "作品id" in header else None
    if not p:raise ValueError("需要原仓库导出的笔记或作品明细表")
    from collector import identity
    for values in rows:
        d=dict(zip(header,values))
        key="笔记" if p=="小红书" else "作品"
        url=str(d.get(key+"url") or "")
        ident=identity(p,url)
        if not ident:continue
        tm=d.get("上传时间")
        if isinstance(tm,(int,float)):
            tm=datetime.fromtimestamp(tm/(1000 if tm>10**11 else 1),timezone.utc).isoformat()
        yield dict(platform=p,id=ident,url=url,title=d.get("标题") or d.get("作品标题"),body=d.get("描述"),published=str(tm) if tm else None,nick=d.get("昵称"),uid=str(d["用户id"]) if d.get("用户id") else None,likes=count(d.get("点赞数量")),shares=count(d.get("分享数量")),comments=count(d.get("评论数量")),saves=count(d.get("收藏数量")),fans=count(d.get("粉丝数量")),source="仓库 Excel")
