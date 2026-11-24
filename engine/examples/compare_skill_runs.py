import argparse,json
from pathlib import Path
from consumer_intelligence.prompt_registry import PromptSpec
from consumer_intelligence.stability import compare_runs
ROOT=Path(__file__).resolve().parents[1]
def read(p):
    p=Path(p); return json.loads(p.read_text()) if p.suffix=='.json' else [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
def main():
    p=argparse.ArgumentParser();p.add_argument('--tasks',required=True);p.add_argument('--left',required=True);p.add_argument('--right',required=True);p.add_argument('--out',required=True);p.add_argument('--intervention',action='store_true');a=p.parse_args()
    specs={s.sha256:s for s in map(PromptSpec.load,(ROOT/'config/prompts').glob('*.json'))};tasks={(r['prompt_id'],r['input_sha256']):r['task'] for r in read(a.tasks)}
    def envs(path):return [r.get('envelope',r) for r in read(path) if r.get('status','ok')=='ok']
    result=compare_runs(specs,tasks,envs(a.left),envs(a.right),allow_prompt_change=a.intervention);Path(a.out).write_text(json.dumps(result,ensure_ascii=False,indent=2));print(json.dumps(result['summary'],ensure_ascii=False,indent=2))
if __name__=='__main__':main()
