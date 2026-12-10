import json
from datetime import datetime,timezone
from temporal import fingerprint
from data import body
POLARITIES={"正面","负面","中性","混合","不确定"}
def validate(row,value):
    if not isinstance(value,dict) or value.get("sentiment") not in POLARITIES or not isinstance(value.get("aspects"),list):raise ValueError("需要整体情感和方面列表")
    for item in value["aspects"]:
        if not isinstance(item,list) or len(item)!=3 or any(not isinstance(x,str) or not x.strip() for x in item) or item[1] not in POLARITIES or item[2] not in body(row):raise ValueError("方面、极性或逐字证据无效")
def record(db,pid,row,channel,value,version):
    if channel not in ("local","skill","human") or version!=fingerprint(row):raise ValueError("任务版本已变化")
    validate(row,value)
    if channel=="skill" and not str(value.get("model","")).strip():raise ValueError("请标明独立分析来源")
    with db.connect() as c:
        c.execute("BEGIN IMMEDIATE")
        key=(pid,row["platform"],row["id"],version)
        if channel=="human":
            prior={a for a, in c.execute("SELECT DISTINCT channel FROM labels WHERE report=? AND platform=? AND post=? AND version=?",key)}
            if not {"local","skill"}<=prior or not value.get("reason","").strip():raise ValueError("请先完成两路判读，再记录裁决理由")
        c.execute("INSERT INTO labels(report,platform,post,version,channel,stamp,value) VALUES(?,?,?,?,?,?,?)",(*key,channel,datetime.now(timezone.utc).isoformat(),json.dumps(value,ensure_ascii=False)))
