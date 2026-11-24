"""Opt-in API batch runner; inputs may contain business data."""
import argparse,json
from pathlib import Path
from consumer_intelligence.model_runner import Runner,openai_provider
from consumer_intelligence.prompt_registry import PromptSpec

def main():
    p=argparse.ArgumentParser();p.add_argument('--prompt',required=True);p.add_argument('--tasks',required=True);p.add_argument('--model',required=True);p.add_argument('--revision',required=True);p.add_argument('--out',required=True);p.add_argument('--cache',required=True);p.add_argument('--authorize-external-transfer',action='store_true');p.add_argument('--fresh',action='store_true');p.add_argument('--run-id');a=p.parse_args()
    if not a.authorize_external_transfer:p.error('Explicit authorization to send data to model provider required')
    spec=PromptSpec.load(a.prompt);runner=Runner(a.cache,openai_provider(a.model,a.revision))
    try:
        with open(a.tasks,encoding='utf8') as f,open(a.out,'x' if a.fresh else 'a',encoding='utf8') as w:
            def tasks():
                for line in f:
                    if not line.strip():continue
                    row=json.loads(line)
                    if row.get('prompt_sha256',spec.sha256)!=spec.sha256:raise ValueError('Stale prompt task')
                    yield row.get('task',row)
            for r in runner.batch(spec,tasks(),fresh=a.fresh,run_id=a.run_id):w.write(json.dumps(r,ensure_ascii=False)+'\n');w.flush()
    finally:runner.close()
if __name__=='__main__':main()
