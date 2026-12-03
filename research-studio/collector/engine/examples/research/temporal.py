"""Knowledge-time projections. Timezone and supported cutoffs are explicit."""
from collections import Counter, defaultdict
from datetime import datetime, time, timezone, timedelta, date
from math import floor,ceil
from data import body
from hashlib import sha256
import json

CST=timezone(timedelta(hours=8))
METRICS={"likes":"单篇点赞","comments":"评论","saves":"收藏","shares":"分享","views":"阅读/播放","fans":"粉丝"}
def instant(raw):
    dt=datetime.fromisoformat(raw.replace("Z","+00:00"))
    if dt.tzinfo is None:raise ValueError("观测时间需要时区")
    return dt.astimezone(timezone.utc)
def cutoff(mode,end,custom=None):
    if mode=="latest":return None
    if mode not in ("end","custom"):raise ValueError("未知时间口径")
    chosen=date.fromisoformat(end if mode=="end" else (custom or ""))
    return datetime.combine(chosen,time.max,CST).astimezone(timezone.utc)
def fingerprint(row):
    return sha256(body(row).encode()).hexdigest()
def init(db):
    with db.connect() as c:
        c.executescript("""CREATE TABLE IF NOT EXISTS labels(seq INTEGER PRIMARY KEY,report INTEGER,platform TEXT,post TEXT,version TEXT,channel TEXT,stamp TEXT,value TEXT);
        CREATE TABLE IF NOT EXISTS watch(report INTEGER,platform TEXT,post TEXT,url TEXT,PRIMARY KEY(report,platform,post));
        CREATE TABLE IF NOT EXISTS run_events(seq INTEGER PRIMARY KEY,run INTEGER,stamp TEXT,status TEXT,message TEXT);""")
def project(db,report,state,stop):
    with db.connect() as c:
        versions=c.execute("SELECT platform,post,version,channel,stamp,value FROM labels WHERE report=? ORDER BY seq",(report,)).fetchall()
        events=c.execute("SELECT run,stamp,status,message FROM run_events WHERE run IN (SELECT run FROM parts WHERE report=?) ORDER BY seq",(report,)).fetchall()
    notes=defaultdict(dict)
    for p,k,v,ch,t,raw in versions:
        if stop is None or instant(t)<=stop:notes[p,k,v][ch]=json.loads(raw)
    hits=[]
    for i,t,r in state["hits"]:
        if stop and instant(t)>stop:continue
        r=dict(r);r.pop("analysis",None)
        entries=notes[r["platform"],r["id"],fingerprint(r)]
        r["channels"]=entries
        if "human" in entries:r["analysis"]=dict(entries["human"],model="人工裁决")
        hits.append([i,t,r])
    counts=Counter(h[0] for h in hits);status={}
    for i,t,st,msg in events:
        if stop is None or instant(t)<=stop:status[i]=(st,msg)
    runs=[]
    for i,p,q,start,st,msg,n in state["runs"]:
        if stop and instant(start)>stop:continue
        if stop:st,msg=status.get(i,("状态未留痕","截止时间前无状态记录"))
        runs.append([i,p,q,start,st,msg,counts[i]])
    return dict(runs=runs,hits=sorted(hits,key=lambda h:(instant(h[1]),h[0]),reverse=True))
def quantile(values,q):
    if not values:return None
    pos=(len(values)-1)*q
    return round(values[floor(pos)]*(1-(pos%1))+values[ceil(pos)]*(pos%1),2)
def describe(s):
    latest={};history=defaultdict(list)
    for i,t,r in reversed(s['hits']):
        key=(r['platform'],r['id']);latest[key]=r
        history[key].append(dict(observed=t,run=i,source=r.get("source"),metrics={m:r.get(m) for m in METRICS},raw=r.get("metric_display",{})))
    ranges=[]
    for platform in sorted({r[1] for r in s['runs']}):
        rows=[r for (p,_),r in latest.items() if p==platform]
        for m,name in METRICS.items():
            vals=sorted(r[m] for r in rows if isinstance(r.get(m),(int,float)))
            ranges.append([platform,name,len(vals),len(rows)-len(vals),min(vals,default=None),quantile(vals,.5),quantile(vals,.9),max(vals,default=None)])
    return ranges,history
