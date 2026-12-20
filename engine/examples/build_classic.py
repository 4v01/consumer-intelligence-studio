from pathlib import Path
import json,argparse
from consumer_intelligence.workbench import load
from consumer_intelligence.exchange import client_snapshot,analyze_request

ROOT=Path(__file__).resolve().parents[1]
WEB=ROOT/'examples/web'
OUT=ROOT/'build/compat'

p=argparse.ArgumentParser()
p.add_argument('--request',type=Path)
p.add_argument('--response',type=Path)
a=p.parse_args()

data,_=load(ROOT)
client=client_snapshot(data)
OUT.mkdir(parents=True,exist_ok=True)

if a.request:
    result=analyze_request(client,json.loads(a.request.read_text()))
    target=a.response or OUT/'analysis_response.json'
    target.write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print('Python analyzed',result['summary'])
    raise SystemExit

css=':root{'+''.join(f'--{k}:{v}{"px" if k=="radius" else ""};' for k,v in json.loads((WEB/'tokens.json').read_text()).items())+'}'+(WEB/'theme.css').read_text()+(WEB/'classic.css').read_text()

def payload(x):
    return json.dumps(x,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c').replace('\u2028','\\u2028').replace('\u2029','\\u2029')

from consumer_intelligence.dashboard import attach_review_hints
attach_review_hints(ROOT,data,client)
html=(WEB/'classic.html').read_text().replace('__THEME__',css).replace('__JS__',(WEB/'analysis-contract.js').read_text(encoding='utf8')+'\n'+(WEB/'review.js').read_text()+'\n'+(WEB/'classic.js').read_text()).replace('__DATA__',payload(client))
(OUT/'base.html').write_text(html)
