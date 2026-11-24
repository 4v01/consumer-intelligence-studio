import json,hashlib
from pathlib import Path
from .analytics import Analytics
from .charts import evaluate_specs

def write_json(path,obj): Path(path).write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8')
class ReportExporter:
    def export(self,data,out,template=None,topics=None,report_config=None,sentiment_basis="sentiment"):
        out=Path(out);out.mkdir(parents=True,exist_ok=True); a=Analytics(data,sentiment_basis); s=a.summary(); records=[p.record() for p in data.posts]
        write_json(out/'data.json',records);write_json(out/'summary.json',s)
        frame=data.frame();frame['tags']=frame['tags'].map(lambda x:json.dumps(x,ensure_ascii=False));frame.to_csv(out/'posts.csv',index=False,encoding='utf-8-sig')
        write_json(out/'analysis.json',{'schema_version':'1.0','mode':data.mode,'summary':s,'pivots':{r+'__'+c:a.pivot(r,c) for r,c in [('platform','sentiment'),('date','topic'),('model','topic'),('platform','topic'),('topic','topic'),('topic','evidence')]},'deep_dives':[a.deep_dive(g) for g in s['groups']],'clusters':a.clusters(),'exploratory_topics':topics or []})
        write_json(out/'manifest.json',{'schema_version':'1.0','mode':data.mode,'source':Path(data.source).name,'source_sha256':hashlib.sha256(Path(data.source).read_bytes()).hexdigest() if Path(data.source).is_file() else None,'records':len(records),'notes':['Buzz counts posts, not people or verified incidents.','TI annotations are selective; uncoded does not mean no issue.','Clusters are lexical similarity groups, not verified events.']})
        if report_config is not None:
            write_json(out/'charts.json',evaluate_specs(data,{'sentiment_basis':sentiment_basis,**report_config}))
        if template:
            if data.mode!='TI' or sentiment_basis not in ('sentiment','original_sentiment','sentiment_c'): raise ValueError('Legacy TI HTML must not render TU')
            text=Path(template).read_text(encoding='utf8');
            if text.count('__DATA__')!=1: raise ValueError('Expected one __DATA__ placeholder')
            if '__CHART_SPECS__' in text:
                text=text.replace('__CHART_SPECS__',json.dumps((report_config or {}).get('charts',[]),ensure_ascii=False).replace('<','\\u003c'))
            (out/'index.html').write_text(text.replace('__DATA__',json.dumps(records,ensure_ascii=False).replace('<','\\u003c').replace('\u2028','\\u2028').replace('\u2029','\\u2029')),encoding='utf8')
        return s
