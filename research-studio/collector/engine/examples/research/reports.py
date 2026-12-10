"""A report keeps its own query plan, runs, and evidence."""
import json,re,unicodedata,threading,math
from collections import Counter,defaultdict
from itertools import combinations
from datetime import date,datetime,timedelta,timezone
from io import BytesIO
from openpyxl import load_workbook
from collector import collect,count,PLATFORMS
from discovery import discover
from data import body,interaction,evidence,export

CST=timezone(timedelta(hours=8))
def fold(s):
    return re.sub(r'[\W_]+','',unicodedata.normalize('NFKC',s).casefold())
def day(raw):
    s=str(raw or "").strip()
    try:
        dt=datetime.fromisoformat(s.replace("Z","+00:00"))
        return (dt.astimezone(CST) if dt.tzinfo else dt).date().isoformat()
    except ValueError:pass
    m=re.search(r'(20\d\d)[年./-](\d{1,2})[月./-](\d{1,2})',s)
    if m:
        try:return date(*map(int,m.groups())).isoformat()
        except ValueError:pass
    return None
def plan(d):
    a=date.fromisoformat(d.get("start") or "0001-01-01");b=date.fromisoformat(d.get("end") or "9999-12-31")
    terms=list(dict.fromkeys(t.strip() for t in d["terms"].splitlines() if fold(t)))
    grouped=d.get("groups") or []
    if grouped:
        if not isinstance(grouped,list):raise ValueError("关键词组需要是数组")
        for g in grouped:
            if not isinstance(g,dict) or not isinstance(g.get("name"),str) or not g["name"].strip():raise ValueError("缺少关键词组名")
            for field in ("any","all","exclude"):
                values=g.get(field,[])
                if not isinstance(values,list) or any(not isinstance(x,str) or not fold(x) for x in values):raise ValueError("无效的关键词条件")
            if not g.get("any"):raise ValueError("每组需要至少一个检索词")
        terms=list(dict.fromkeys(t.strip() for g in grouped for t in g["any"]))
    platforms=list(dict.fromkeys(d["platforms"]))
    if a>b or not terms or any(len(t)>100 for t in terms) or not platforms or set(platforms)-set(PLATFORMS) or int(d.get('limit') or 0)<0 or d['mode'] not in ('live','history','import'):raise ValueError("请检查报告期、平台、词组或目标数")
    return dict(groups=grouped,exclude=[x.strip() for x in d.get("exclude","").splitlines() if fold(x)],start=str(a),end=str(b),terms=terms,platforms=platforms,limit=int(d.get('limit') or 2147483647),mode=d['mode'])
def matches(term,text):
    normalized=fold(text)
    return all(fold(word) in normalized for word in term.split())
def accepted(term,text,p):
    if not matches(term,text):return False
    groups=p.get("groups") or []
    return not groups or any(term in [x.strip() for x in g["any"]] and all(matches(x,text) for x in g.get("all",[])) and not any(matches(x,text) for x in g.get("exclude",[])) for g in groups)
def init(db):
    with db.connect() as c:
        c.executescript("""CREATE TABLE IF NOT EXISTS reports(id INTEGER PRIMARY KEY,plan TEXT);
        CREATE TABLE IF NOT EXISTS candidates(run INTEGER,url TEXT,done INTEGER DEFAULT 0,PRIMARY KEY(run,url));
        CREATE TABLE IF NOT EXISTS parts(report INTEGER,run INTEGER UNIQUE);
        CREATE TABLE IF NOT EXISTS waves(run INTEGER PRIMARY KEY, wave INTEGER);""")
    from hit_index import initialize
    initialize(db)
    db.indexed=True
def create(db,p):
    with db.connect() as c:return c.execute("INSERT INTO reports(plan) VALUES(?)",(json.dumps(p,ensure_ascii=False),)).lastrowid
def get(db,id):
    with db.connect() as c:
        row=c.execute("SELECT plan FROM reports WHERE id=?",(id,)).fetchone()
        if not row:raise ValueError("未知报告")
        return json.loads(row[0])
def execute(db,id,p,base,folder,lock):
    try:
        with db.connect() as c:
            wave=c.execute("SELECT coalesce(max(wave),0)+1 FROM waves JOIN parts USING(run) WHERE report=?",(id,)).fetchone()[0]
        bank=json.loads((base/"history.json").read_text(encoding="utf8")) if p['mode']=='history' else {}
        if p['mode']=='import':
            for rid,_,r in db.state()["hits"]:
                if r.get('source')=='仓库 Excel' and "wave" not in r:bank.setdefault(r["platform"],[]).append(r)
        for platform in p["platforms"]:
            for term in p["terms"]:
                i=db.start(platform,term)
                with db.connect() as c:
                    c.execute("INSERT INTO parts VALUES(?,?)",(id,i))
                    c.execute("INSERT INTO waves VALUES(?,?)",(i,wave))
                excluded=Counter()
                def accept(r):
                    dt=day(r.get("published"))
                    why="命中排除词" if any(matches(x,body(r)) for x in p.get("exclude",[])) else "日期未知" if not dt else "超出报告期" if not p["start"]<=dt<=p["end"] else "正文不匹配" if not accepted(term,body(r),p) else ""
                    if why:excluded[why]+=1;return False
                    db.add(i,dict(r,wave=wave));return True
                try:
                    if p["mode"]=="live":
                        urls,note=discover(platform,term,p["start"],p["end"])
                        status,msg=collect(platform,term,p["limit"],accept,lambda m:db.status(i,"运行中",m),folder,p["limit"]*4,urls,checkpoint=lambda action,links:checkpoint(db,i,action,links))
                        msg=note+msg
                    else:
                        seen=set();n=0
                        for r in bank.get(platform,[]):
                            if r['id'] in seen:continue
                            seen.add(r['id'])
                            n+=int(accept(r))
                            if n>=p["limit"]:break
                        status="历史回放" if p["mode"]=="history" else "导入筛选"
                        msg=f"检查 {len(seen)} 篇，纳入 {n} 篇"
                    db.status(i,status,msg+"　"+"　".join(k+" "+str(v) for k,v in excluded.items()))
                except Exception as e:db.status(i,"采集失败",str(e)[:350])
    finally:lock.release()

def subset(db,id,state):
    with db.connect() as c:ids={r[0] for r in c.execute("SELECT run FROM parts WHERE report=?",(id,))}
    return {k:[r for r in rows if r[0] in ids] for k,rows in state.items()}
def stance(text):
    # Sentiment of the visible comment, not attribution of support to an author.
    pos=any(w in text for w in ('不错','满意','好用','推荐','喜欢','改善'))
    neg=any(w in text for w in ('失望','难用','太差','不推荐','讨厌','烫手','不满意','不好用','不喜欢'))
    if neg and any(w in text for w in ('不推荐','不满意','不好用','不喜欢')):
        clean=re.sub('不推荐|不满意|不好用|不喜欢','',text)
        pos=any(w in clean for w in ('不错','满意','好用','推荐','喜欢','改善'))
    return 0 if pos==neg else 1 if pos else -1
def comment_stats(r):
    unique={c['id']:c for c in r.get('comment_sample',[]) if c.get('id')}
    pairs=[(stance(c['text']),count(c.get("likes"))) for c in unique.values()]
    labeled=[(s,l) for s,l in pairs if s and l is not None]
    weights=[1+math.log1p(l) for _,l in labeled]
    score=round(sum(s*w for (s,_),w in zip(labeled,weights))/sum(weights),3) if weights else None
    return len(unique),len(labeled),score
def summary(s):
    groups=defaultdict(list)
    for i,t,r in s['hits']:groups[(r['platform'],r['id'])].append((i,t,r))
    rows=[];aspects=Counter();days=Counter();pairs=Counter();channels=Counter()
    for (platform,key),items in groups.items():
        items.sort(key=lambda e:(e[1],e[0]))
        per_wave={}
        for sample in items:per_wave[sample[2].get("wave",sample[0])]=sample
        items=list(per_wave.values())
        _,t,r=items[-1];dates=day(r.get('published'));days[(dates,platform)]+=1
        analysis=r.get('analysis') or {};ev=analysis.get('aspects',[])
        tags=sorted(set(a[0] for a in ev))
        aspects.update(tags);pairs.update(combinations(tags,2));channels.update((platform,a) for a in tags)
        current=comment_stats(r);old=comment_stats(items[0][2]);v=interaction(r);v0=interaction(items[0][2])
        rows.append(dict(platform=platform,id=key,url=r['url'],text=body(r),date=dates,run=items[-1][0],observations=len(items),interaction=v,delta=v-v0 if r.get("source")=="页面详情" and len(items)>1 and v!=None and v0!=None else None,comments=current[0],labeled=current[1],score=current[2],shift=round(current[2]-old[2],3) if r.get("source")=="页面详情" and len(items)>1 and old[2]!=None and current[2]!=None else None,evidence=ev,model=analysis.get("model","待裁决"),sentiment=analysis.get("sentiment"),comment_sample=r.get("comment_sample",[])))
    rows.sort(key=lambda r:(r['delta'] is not None,r['delta'] or 0,r['interaction'] or 0),reverse=True)
    return dict(rows=rows,aspects=aspects,pairs=[[a,b,n] for (a,b),n in pairs.most_common()],channels=[[p,a,n] for (p,a),n in channels.most_common()],days=[[d,p,n] for (d,p),n in sorted(days.items())],runs=s['runs'])
def workbook(db,id,s,policy="最新回看"):
    wb=load_workbook(BytesIO(export(s)));p=get(db,id)
    hits=wb.create_sheet("关键词命中")
    hits.append(["任务","关键词组","检索词","平台","内容ID"])
    from hit_index import relations
    for rel in (s["relations"] if "relations" in s else relations(db,id)):
        hits.append(rel)
        for cell in hits[hits.max_row]:
            if cell.data_type=="f":cell.data_type="s"
    ws=wb.create_sheet("报告口径");ws.append(["开始（含）","结束（含）","数据来源","词组","平台","每平台每词目标"])
    ws.append([p['start'],p['end'],p['mode']," / ".join(p["terms"])," / ".join(p["platforms"]),p["limit"]])
    ws.append(["观测截止（北京时间）",policy])
    import temporal
    ranges,_=temporal.describe(s)
    sheet=wb.create_sheet("字段分布");sheet.append(["平台","指标","有效","缺失","最小","中位数","P90","最大"])
    for entry in ranges:sheet.append(entry)
    report=summary(s)
    a=wb.create_sheet('重点帖变化');a.append(['平台','内容ID','快照数','最近互动','互动净变化','可见评论数','可判且有赞数','评论情感加权值','加权值变化'])
    for r in report['rows']:a.append([r[k] for k in ('platform','id','observations','interaction','delta','comments','labeled','score','shift')])
    c=wb.create_sheet('评论证据');c.append(['任务','采集时间 UTC','平台','内容ID','评论ID','父评论ID','评论发布时间','评论原文','评论点赞','词典情感'])
    for i,t,r in s['hits']:
        for e in r.get('comment_sample',[]):
            c.append([i,t,r['platform'],r['id'],e['id'],e.get('parent'),e.get('published'),e['text'],count(e.get('likes')),stance(e['text'])])
    audit=wb.create_sheet("判读记录");audit.append(["平台","内容ID","正文版本","通道","整体情感","模型","理由","方面与证据"])
    from temporal import fingerprint
    visited=set()
    for _,_,r in s["hits"]:
        key=(r["platform"],r["id"],fingerprint(r))
        if key in visited:continue
        visited.add(key)
        for ch,label in r.get("channels",{}).items():
            audit.append([*key,ch,label["sentiment"],label.get("model"),label.get("reason"),json.dumps(label["aspects"],ensure_ascii=False)])
    cross=wb.create_sheet("平台与方面");cross.append(["平台","方面","去重篇数"])
    for entry in report["channels"]:cross.append(entry)
    co=wb.create_sheet("方面共现");co.append(["方面 A","方面 B","同篇出现次数"])
    for entry in report["pairs"]:co.append(entry)
    old=wb.create_sheet('原始留痕');old.append(['pub_time','source','author','url','headline','content','sentiment_c','Tag'])
    seen=set()
    for _,_,r in s['hits']:
        key=(r['platform'],r['id'])
        if key in seen:continue
        seen.add(key);old.append([r.get('published'),r['platform'],r.get('nick'),r['url'],r.get('title'),r.get('body'),r.get('original_sentiment'),r.get('original_tag')])
    for sheet in (ws,a,c,old,cross,co,audit):
        sheet.freeze_panes="A2";sheet.auto_filter.ref=sheet.dimensions
        for col in sheet.columns:
            sheet.column_dimensions[col[0].column_letter].width=min(65,max(14,max(len(str(x.value or "")) for x in col)+3))
            for cell in col:
                if cell.data_type=='f':cell.data_type='s'
    out=BytesIO();wb.save(out);return out.getvalue()

def revisit(db,pid,folder,lock):
    try:
        with db.connect() as c:
            links=c.execute("SELECT platform,url FROM watch WHERE report=?",(pid,)).fetchall()
            wave=c.execute("SELECT coalesce(max(wave),0)+1 FROM waves JOIN parts USING(run) WHERE report=?",(pid,)).fetchone()[0]
        for platform in sorted({p for p,_ in links}):
            urls=[url for p,url in links if p==platform]
            i=db.start(platform,"重点帖回访")
            with db.connect() as c:
                c.execute("INSERT INTO parts VALUES(?,?)",(pid,i))
                c.execute("INSERT INTO waves VALUES(?,?)",(i,wave))
            try:
                result=collect(platform,"",len(urls),lambda r:db.add(i,dict(r,wave=wave)),lambda m:db.status(i,"运行中",m),folder,seed_urls=urls,direct=True)
                db.status(i,*result)
            except Exception as error:db.status(i,"回访失败",str(error)[:350])
    finally:lock.release()

def checkpoint(db,run,action,urls):
    with db.connect() as c:
        if action=="found":c.executemany("INSERT OR IGNORE INTO candidates(run,url) VALUES(?,?)",[(run,u) for u in urls])
        else:c.executemany("UPDATE candidates SET done=1 WHERE run=? AND url=?",[(run,u) for u in urls])
def resume(db,pid,plan,folder,lock):
    try:
        with db.connect() as c:
            jobs=c.execute("SELECT DISTINCT r.id,r.platform,r.keyword,w.wave FROM runs r JOIN parts p ON p.run=r.id JOIN waves w ON w.run=r.id JOIN candidates c ON c.run=r.id WHERE p.report=? AND c.done=0",(pid,)).fetchall()
        for i,platform,term,wave in jobs:
            with db.connect() as c:
                remaining=plan["limit"]-c.execute("SELECT count(*) FROM hits WHERE run=?",(i,)).fetchone()[0]
                urls=[u for u, in c.execute("SELECT url FROM candidates WHERE run=? AND done=0",(i,))]
            if remaining<=0:continue
            def accept(r):
                if not (plan["start"]<=(day(r.get("published")) or "")<=plan["end"]) or not accepted(term,body(r),plan) or any(matches(x,body(r)) for x in plan.get("exclude",[])):return False
                db.add(i,dict(r,wave=wave));return True
            try:
                result=collect(platform,term,remaining,accept,lambda msg:db.status(i,"运行中",msg),folder,seed_urls=urls,direct=True,checkpoint=lambda action,links:checkpoint(db,i,action,links))
                db.status(i,*result)
            except Exception as e:db.status(i,"续采失败",str(e)[:350])
    finally:lock.release()
