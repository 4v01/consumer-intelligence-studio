from pathlib import Path
import json,argparse
from dataclasses import asdict
from consumer_intelligence import Reader,Pipeline,MentionExtractor,AnnotationClassifier
from consumer_intelligence.tu import load_historical,load_annotations,apply_annotations,load_aspects,issue_evidence
from consumer_intelligence.tu_stage2 import Taxonomy,merge_issues,issue_summary
from consumer_intelligence.tu_stage3 import reviewed_events,aspect_metrics
from consumer_intelligence.prompt_registry import PromptSpec
from consumer_intelligence.export import write_json
ROOT=Path(__file__).resolve().parents[1]
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--source',type=Path,default=ROOT.parent/'AC Quiz(1).xlsx');ap.add_argument('--out',type=Path,default=ROOT/'outputs_tu3');args=ap.parse_args();out=args.out;out.mkdir(parents=True,exist_ok=True)
    c=ROOT/'config';ti=Pipeline([MentionExtractor(),AnnotationClassifier(c/'ti_annotations.json')]).run(Reader().read(args.source));h=load_historical(ti,c/'historical_tu.csv');tu=apply_annotations(ti,load_annotations(ti,h,c/'stage1_labels.json'))
    a={}
    for f in (c/'aspect_seed.tsv',c/'aspect_stage2.tsv',c/'local/aspect_stage3.tsv'):
        for x in load_aspects(ti,f):a.setdefault((x.post_id,x.aspect,x.subaspect,x.polarity,x.span,x.issue_status),x)
    aspects=tuple(a.values());merged=merge_issues(issue_evidence(ti,h,aspects),Taxonomy(c/'taxonomy.v1.json'))
    tasks=list(map(json.loads,(ROOT/'outputs_tu2/event_pair_tasks.jsonl').read_text().splitlines()));reviews=json.loads((c/'local/event_reviews.json').read_text());events=reviewed_events(tasks,reviews,PromptSpec.load(c/'prompts/event_pair.v1.json'),tu)
    write_json(out/'events.json',events);write_json(out/'aspect_observations.json',[asdict(x) for x in aspects]);write_json(out/'canonical_issues.json',merged)
    summary={'aspects':aspect_metrics(aspects,tu),'issues':issue_summary(tu,merged),'issue_posts':len({r['post_id'] for r in merged}),'issue_units':len(merged),'span_units':sum(r['has_span'] for r in merged),'events':{k:v for k,v in events.items() if k!='envelopes'}}
    write_json(out/'summary.json',summary);print(json.dumps({k:v for k,v in summary.items() if k!='issues'},ensure_ascii=False))
if __name__=='__main__':main()
