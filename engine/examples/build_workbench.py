from pathlib import Path
import argparse,json
from collections import Counter
from consumer_intelligence.workbench import load,validate_decisions
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--decisions',type=Path);p.add_argument('--out',type=Path,default=ROOT/'outputs_tu7');a=p.parse_args()
data,specs=load(ROOT);a.out.mkdir(parents=True,exist_ok=True)
if a.decisions:
    results=validate_decisions(data,specs,json.loads(a.decisions.read_text()));(a.out/'human_verified.json').write_text(json.dumps(results,ensure_ascii=False,indent=2))
    print('Validated decisions:',Counter(r['status'] for r in results))
raw=json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c').replace('\u2028','\\u2028').replace('\u2029','\\u2029')
html=(ROOT/'examples/tu_workbench.html').read_text().replace('__WORKBENCH_DATA__',raw)
(a.out/'TU_Workbench.html').write_text(html)
print(len(data['posts']),len(data['queue']),Counter(r['route'] for r in data['queue']))
