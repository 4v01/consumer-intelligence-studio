from pathlib import Path
from dataclasses import asdict
from collections import Counter
import json,csv,argparse
from consumer_intelligence import Reader,Pipeline,MentionExtractor,AnnotationClassifier
from consumer_intelligence.tu import load_historical,load_annotations,apply_annotations,load_aspects,issue_evidence
from consumer_intelligence.tu_stage2 import Taxonomy,merge_issues,issue_summary,unclear_triage,buzz_sensitivity
from consumer_intelligence.prompt_registry import PromptSpec
from consumer_intelligence.export import write_json
ROOT=Path(__file__).resolve().parents[1]
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--source',type=Path,default=ROOT.parent/'AC Quiz(1).xlsx');ap.add_argument('--out',type=Path,default=ROOT/'outputs_tu2');args=ap.parse_args(); out=args.out;out.mkdir(parents=True,exist_ok=True)
    c=ROOT/'config'; ti=Pipeline([MentionExtractor(),AnnotationClassifier(c/'ti_annotations.json')]).run(Reader().read(args.source)); h=load_historical(ti,c/'historical_tu.csv'); ann=load_annotations(ti,h,c/'stage1_labels.json');tu=apply_annotations(ti,ann)
    # Merge independently validated source-span observations, dropping exact duplicate claims only.
    raw=load_aspects(ti,c/'aspect_seed.tsv')+load_aspects(ti,c/'aspect_stage2.tsv'); unique={}
    for a in raw:unique.setdefault((a.post_id,a.aspect,a.subaspect,a.polarity,a.span,a.issue_status),a)
    aspects=tuple(unique.values()); tax=Taxonomy(c/'taxonomy.v1.json');merged=merge_issues(issue_evidence(ti,h,aspects),tax); stats=issue_summary(tu,merged); triage=unclear_triage(tu,h); buzz=buzz_sensitivity(tu,merged)
    write_json(out/'aspect_observations.json',[asdict(a) for a in aspects]);write_json(out/'canonical_issues.json',merged);write_json(out/'unclear_triage.json',triage);write_json(out/'buzz_analysis.json',buzz)
    prompts={p.stem:PromptSpec.load(p) for p in sorted((c/'prompts').glob('*.json'))};write_json(out/'prompt_manifest.json',{k:{'version':p.document['version'],'sha256':p.sha256} for k,p in prompts.items()})
    for key in ('sentiment','relevance','absa','issue_evidence'):
        spec=prompts[key+'.v1']; scope=tu.posts if key!='relevance' else tuple(p for p in tu.posts if p.sentiment==9)
        with (out/(key+'_tasks.jsonl')).open('w',encoding='utf8') as f:
            for p in scope:f.write(json.dumps(spec.task(p,'iPhone 16 系列',tax.topics),ensure_ascii=False)+'\n')
    pp={p.id:p for p in tu.posts}; spec=prompts['event_pair.v1']; pairs=[]
    from itertools import combinations
    for g in buzz['clusters_default']:
        for a,b in combinations(sorted(g['members']),2):pairs.append(spec.pair_task(pp[a],pp[b],'iPhone 16 系列'))
    with (out/'event_pair_tasks.jsonl').open('w',encoding='utf8') as f:
        for pair in pairs:f.write(json.dumps(pair,ensure_ascii=False)+'\n')
    result={'posts':len(tu.posts),'aspect_rows':len(aspects),'aspect_posts':len({a.post_id for a in aspects}),'issue_posts':len({r['post_id'] for r in merged}),'issue_post_topic_units':len(merged),'with_span_post_topic_units':sum(r['has_span'] for r in merged),'unclear_routes':dict(Counter(r['route'] for r in triage)),'topics':stats,'event_pair_candidates':len(pairs),'warning':'Selective excerpt evidence; no new API inference; no claim of exhaustive classification or true defect incidence.'}
    write_json(out/'stage2_summary.json',result);print(json.dumps({k:v for k,v in result.items() if k!='topics'},ensure_ascii=False,indent=2))
if __name__=='__main__':main()
