from pathlib import Path
import argparse,json,csv
from dataclasses import asdict
from consumer_intelligence import Reader,Pipeline,MentionExtractor,AnnotationClassifier,NearDuplicateClusterer,Analytics
from consumer_intelligence.tu import *
from consumer_intelligence.export import write_json
ROOT=Path(__file__).resolve().parents[1]
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--out',type=Path,default=ROOT/'outputs_tu');ap.add_argument('--source',type=Path,default=ROOT.parent/'AC Quiz(1).xlsx');args=ap.parse_args();out=args.out;out.mkdir(parents=True,exist_ok=True)
    ti=Pipeline([MentionExtractor(),AnnotationClassifier(ROOT/'config/ti_annotations.json')]).run(Reader().read(args.source))
    history=load_historical(ti,ROOT/'config/historical_tu.csv');annotations=load_annotations(ti,history,ROOT/'config/stage1_labels.json');tu=apply_annotations(ti,annotations)
    aspects=load_aspects(ti,ROOT/'config/aspect_seed.tsv');issues=issue_evidence(ti,history,aspects);summary=semantic_summary(ti,tu,annotations,aspects,issues)
    clustered=NearDuplicateClusterer().apply(tu);summary['lexical_clusters']=Analytics(clustered).clusters()
    clusters=tuple(BuzzCluster(x['id'],tuple(x['members']),x['representative_id']) for x in summary['lexical_clusters'])
    summary['lexical_cluster_stats']={'clusters':len(clusters),'posts':sum(len(c.members) for c in clusters),'method':'TF-IDF char 2–4 + DBSCAN cosine eps=.22; near-duplicate candidates only'}
    write_json(out/'buzz_clusters.json',[asdict(x) for x in clusters])
    for name,items in [('sentiment_annotations',annotations.values()),('aspect_observations',aspects),('issue_evidence',issues)]:
        rows=[asdict(x) for x in items];write_json(out/(name+'.json'),rows)
        with (out/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    frame=clustered.frame();frame['fingerprint']=[p.fingerprint for p in clustered.posts];frame['annotation_scope']=[annotations[p.id].scope if p.id in annotations else 'unreviewed' for p in clustered.posts];frame['legacy_relevance']=[history[p.id]['relevance'] for p in clustered.posts];frame['legacy_evidence_type']=[history[p.id]['evidence_type'] for p in clustered.posts];frame['legacy_safety_stance']=[history[p.id]['safety_stance'] for p in clustered.posts];frame['tags']=frame.tags.map(lambda v:json.dumps(v,ensure_ascii=False));frame.to_csv(out/'TU.csv',index=False,encoding='utf-8-sig');write_json(out/'comparison.json',summary)
    write_json(out/'pending_tasks.json',[dict(id=p.id,fingerprint=p.fingerprint,headline=p.headline,content=p.content) for p in ti.posts if p.id not in annotations or annotations[p.id].label==9]);print(json.dumps({k:v for k,v in summary.items() if k in ('source_counts','all_distribution','revised_distribution','reviewed_determinate','reviewed_unclear','aspect_observations','aspect_posts','issue_distinct_posts_by_source','changed','revised','inherited')},ensure_ascii=False,indent=2))
if __name__=='__main__':main()
