from pathlib import Path
import argparse,json
from consumer_intelligence import Reader
from consumer_intelligence.retrieval import lexical,latent,fasttext,pretrained,neighbors,pair_set,reciprocal_rank_fusion
from consumer_intelligence.prompt_registry import PromptSpec
ROOT=Path(__file__).resolve().parents[1]
def main():
    p=argparse.ArgumentParser();p.add_argument('--source',type=Path,default=ROOT.parent/'AC Quiz(1).xlsx');p.add_argument('--out',type=Path,default=ROOT/'outputs_tu4');p.add_argument('--model');p.add_argument('--revision');p.add_argument('--allow-download',action='store_true');args=p.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    posts=Reader().read(args.source).posts; ids=[p.id for p in posts]; texts=[p.text for p in posts]; lookup={p.id:p for p in posts}
    x=lexical(texts); f,model=fasttext(texts);model.save(str(args.out/'fasttext.model'))
    matrices={'tfidf':x,'svd':latent(x),'fasttext':f}
    if args.model: matrices['pretrained']=pretrained(texts,args.model,args.revision,local_only=not args.allow_download)
    reviews=json.loads((ROOT/'outputs_tu3/events.json').read_text())['envelopes'];known={tuple(sorted(map(int,r['result']['pair_id'].split(':')))):r['result']['relation'] for r in reviews}; positives={k for k,v in known.items() if v=='same_event'}
    ns={k:neighbors(v,ids,10) for k,v in matrices.items()};summary={}
    for name,n in ns.items():
        pairs=pair_set(n);summary[name]={'pairs':len(pairs),'known_positive_retrieved':len(pairs&positives),'known_positive_total':len(positives),'reviewed_other_retrieved':len((pairs&known.keys())-positives)}
    fused=reciprocal_rank_fusion(list(ns.values()));spec=PromptSpec.load(ROOT/'config/prompts/event_pair.v1.json');pending=[(pair,score) for pair,score in fused if pair not in known][:200]
    with (args.out/'event_candidates.jsonl').open('w') as w:
        for (a,b),score in pending:w.write(json.dumps({'task':spec.pair_task(lookup[a],lookup[b],'iPhone 16 系列'),'retrieval_score':score,'prompt_sha256':spec.sha256},ensure_ascii=False)+'\n')
    result={'posts':len(posts),'k':10,'seed':42,'backends':summary,'fused_pairs':len(fused),'new_review_tasks':len(pending),'known_pairs':len(known),'warning':'Corpus-trained unsupervised models; reviewed lexical candidates are biased; unknown pairs are unlabeled, not negative. No independent test set.'}
    (args.out/'retrieval_report.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));print(json.dumps(result,ensure_ascii=False))
if __name__=='__main__':main()
