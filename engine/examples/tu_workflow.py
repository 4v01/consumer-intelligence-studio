"""Prepare real TU annotation tasks; import externally produced labels and compare against TI.
No model calls or simulated sentiment predictions are performed here.
"""
from pathlib import Path
from collections import Counter
import argparse,json
from consumer_intelligence import Reader, Pipeline, MentionExtractor, AnnotationClassifier, ImportedSentiment, Analytics, ReportExporter, compare
ROOT=Path(__file__).resolve().parents[1]

def ti_data():
    return Pipeline([MentionExtractor(), AnnotationClassifier(ROOT/'config/ti_annotations.json')]).run(Reader().read(ROOT/'case/source/AC Quiz(1).xlsx'))

def prepare(ti,out):
    out.mkdir(parents=True,exist_ok=True)
    # Original sentiment deliberately omitted from the model input.
    with (out/'tasks.jsonl').open('w',encoding='utf8') as f:
        for p in ti.posts:
            f.write(json.dumps(dict(id=p.id,fingerprint=p.fingerprint,headline=p.headline,content=p.content),ensure_ascii=False)+'\n')
    (out/'labels.json').write_text('{}\n',encoding='utf8') if not (out/'labels.json').exists() else None
    print(f'{len(ti.posts)} tasks written to {out}; labels.json remains empty until real annotations are provided.')

def import_labels(ti,path,out):
    labels=json.loads(path.read_text(encoding='utf8')); ids={str(p.id):p for p in ti.posts}
    if not isinstance(labels,dict) or not labels: raise ValueError('Provide actual labels; empty or synthetic results are not a TU deliverable.')
    for k,v in labels.items():
        if k not in ids or not isinstance(v,dict) or v.get('fingerprint')!=ids[k].fingerprint: raise ValueError(f'Invalid row or fingerprint: {k}')
        if type(v.get('label')) is not int or v['label'] not in (-1,0,1,2,9) or not isinstance(v.get('source'),str) or not v['source'].strip(): raise ValueError(f'Invalid label/source: {k}')
    tu=ImportedSentiment(path).apply(ti)
    ReportExporter().export(tu,out,report_config=json.loads((ROOT/'config/ti_report.json').read_text(encoding='utf8')))
    result=compare(ti,tu)
    result['warning']='Sentiment-only comparison: issue annotations are still selective TI annotations; newly negative records need topic coding before customer reporting.'
    result['new_negative_uncoded_ids']=[p.id for p in tu.posts if p.original_sentiment!=-1 and p.sentiment==-1 and not p.tags]
    (out/'comparison.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    print(f"Imported {result['revised']}/{result['total']} real labels; {result['changed']} changed. Review comparison.json. TI HTML/PPT intentionally not rendered.")

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('action',choices=['prepare','import']);p.add_argument('--out',type=Path,default=ROOT/'tu_work');p.add_argument('--labels',type=Path);args=p.parse_args(); ti=ti_data()
    if args.action=='prepare':prepare(ti,args.out)
    else:
        if args.labels is None:p.error('--labels is required for import')
        import_labels(ti,args.labels,args.out)
if __name__=='__main__':main()
