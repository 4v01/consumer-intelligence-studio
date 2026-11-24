"""Validate offline/API results without changing TI or claiming model execution.
Input: JSONL task objects and JSONL raw result objects, produced externally.
Output: versioned envelopes, written only after all supplied rows validate.
"""
from pathlib import Path
import argparse,json
from consumer_intelligence.prompt_registry import PromptSpec

def main():
    p=argparse.ArgumentParser();p.add_argument('--prompt',required=True,type=Path);p.add_argument('--tasks',required=True,type=Path);p.add_argument('--results',required=True,type=Path);p.add_argument('--out',required=True,type=Path);p.add_argument('--model',required=True);p.add_argument('--source',required=True);p.add_argument('--model-revision');p.add_argument('--parameters',default='{}');p.add_argument('--allow-partial',action='store_true');a=p.parse_args()
    spec=PromptSpec.load(a.prompt);key='pair_id' if spec.document['id']=='event_pair' else 'post_id'
    def load(path):
        rows=[json.loads(l) for l in path.read_text(encoding='utf8').splitlines() if l.strip()]; out={r[key]:r for r in rows}
        if len(out)!=len(rows):raise ValueError('Duplicate task/result key')
        return out
    tasks,results=load(a.tasks),load(a.results)
    if not results.keys()<=tasks.keys():raise ValueError('Unknown result identity')
    if not a.allow_partial and results.keys()!=tasks.keys():raise ValueError('Incomplete result coverage; use --allow-partial to retain explicit gaps')
    rows=[spec.envelope(tasks[k],r,model=a.model,source=a.source,parameters=json.loads(a.parameters),model_revision=a.model_revision) for k,r in results.items()]
    a.out.parent.mkdir(parents=True,exist_ok=True)
    with a.out.open('x',encoding='utf8') as f:
        for r in rows:f.write(json.dumps(r,ensure_ascii=False)+'\n')
    print(f'Validated {len(rows)}/{len(tasks)}; no changes made to source dataset.')
if __name__=='__main__':main()
