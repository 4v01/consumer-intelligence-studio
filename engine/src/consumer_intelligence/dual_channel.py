"""Independent local predictions, blinded skill results and human adjudication.
Historical dialogue annotations are weak supervision, not gold labels.
"""
from dataclasses import dataclass
import re, hashlib, json
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.decomposition import TruncatedSVD
from sklearn.preprocessing import normalize
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupShuffleSplit
from .retrieval import tokens

LABELS={-1:'Negative',0:'Neutral',1:'Positive',2:'Mixed',9:'Unclear'}

def normalized_text(text):
    return re.sub(r'[^\w\u3400-\u9fff]','',text.lower())

def groups_for(posts,clusters):
    # Join exact normalized texts and historical near-duplicate clusters.
    parent={p.id:p.id for p in posts}
    def root(x):
        while parent[x]!=x:
            parent[x]=parent[parent[x]];x=parent[x]
        return x
    seen={}
    for p in posts:
        keys=[('text',normalized_text(p.text))] if normalized_text(p.text) else []
        if clusters.get(p.id,-1)>=0:keys.append(('cluster',clusters[p.id]))
        for k in keys:
            if k in seen:parent[root(p.id)]=root(seen[k])
            else:seen[k]=p.id
    return np.array([root(p.id) for p in posts])

class LocalEncoder:
    def __init__(self,seed=42):self.seed=seed
    def fit(self,texts):
        from gensim.models import FastText
        self.vectorizer=TfidfVectorizer(analyzer='char',ngram_range=(2,4),min_df=2,sublinear_tf=True)
        x=self.vectorizer.fit_transform(texts)
        self.svd=TruncatedSVD(n_components=min(128,min(x.shape)-1),random_state=self.seed).fit(x)
        self.ft=FastText(sentences=[tokens(t) for t in texts],vector_size=96,window=5,min_count=2,workers=1,sg=1,epochs=25,seed=self.seed,bucket=20000,hashfxn=stable_hash)
        return self
    def transform(self,texts):
        x=self.vectorizer.transform(texts); z=normalize(self.svd.transform(x))
        f=normalize(np.array([np.mean([self.ft.wv[w] for w in tokens(t)],axis=0) if tokens(t) else np.zeros(96) for t in texts]))
        return {'tfidf':x,'svd':z,'fasttext':f,'hybrid':normalize(np.hstack((z,f)))}

def stable_hash(value):return int(hashlib.sha256(value.encode() if isinstance(value,str) else value).hexdigest()[:8],16)

def sentiment_classifier(x,y):return LogisticRegression(max_iter=1000,class_weight='balanced',random_state=42,C=3).fit(x,y)

def compare_sentiment(local,skill,threshold=.65):
    if skill is None:return 'missing_skill'
    if local['label']!=skill['label']:return 'disagreement'
    if local['score']<threshold or skill['label']=='Unclear':return 'agreement_review'
    return 'agreement_sample_audit'

def compare_aspects(local,skill):
    if skill is None:return 'missing_skill'
    a={(x['topic'],x['polarity']) for x in local};b={(x['topic'],x['polarity']) for x in skill if x['product_target']=='target'}
    if not a and not b:return 'both_empty_review'
    return 'agreement_sample_audit' if a==b else 'disagreement'

def aspect_candidates(vectors,train_indices,observations,ids,query_indices,top_k=5,min_similarity=.38):
    """Positive-only prototype retrieval. No missing annotation is treated as negative.
    Returns coarse topic/polarity candidates, not span-level ABSA.
    """
    idx={int(pid):i for i,pid in enumerate(ids)}; allowed=set(train_indices); pool={}
    for o in observations:
        i=idx[o['post_id']]
        if i in allowed:pool.setdefault(i,set()).add((o['aspect'],o['polarity']))
    rows=sorted(pool);out={}
    for q in query_indices:
        scores={}
        if rows:
            similarities=vectors[rows]@vectors[q]
            for j in np.argsort(-similarities)[:top_k]:
                s=float(similarities[j]);i=rows[j]
                if s<min_similarity:continue
                for label in pool[i]:
                    if label not in scores or scores[label][0]<s:scores[label]=(s,int(ids[i]))
        out[int(ids[q])]=[{'topic':a,'polarity':b,'similarity':round(s,6),'prototype_post_id':pid} for (a,b),(s,pid) in sorted(scores.items(),key=lambda v:(-v[1][0],v[0]))[:3]]
    return out

def event_features(matrices,i,j,texts):
    def cos(x):
        if hasattr(x,'multiply'):return float(x[i].multiply(x[j]).sum())
        return float(x[i]@x[j])
    a,b=normalized_text(texts[i]),normalized_text(texts[j]);aa=set(re.findall(r'\d+',a));bb=set(re.findall(r'\d+',b))
    return [cos(matrices[k]) for k in ('tfidf','svd','fasttext','hybrid')]+[min(len(a),len(b))/max(1,len(a),len(b)),len(aa&bb)/max(1,len(aa|bb))]

def review_status(local,skill):
    if skill is None:return 'missing_skill'
    if skill=='uncertain':return 'uncertain_review'
    return 'agreement_sample_audit' if local==skill else 'disagreement'

def validate_adjudication(item,decision):
    """Adjudication is explicitly human and bound to the exact review input."""
    if decision.get('input_sha256')!=item['input_sha256'] or decision.get('task_id')!=item['task_id']:raise ValueError('Stale review task')
    if not str(decision.get('reviewer','')).strip() or not str(decision.get('reason','')).strip():raise ValueError('Reviewer and rationale required')
    if decision.get('decision') not in ('accept_local','accept_skill','correct','abstain'):raise ValueError('Unknown decision')
    if decision['decision']=='accept_skill' and item.get('skill') is None:raise ValueError('Missing skill result')
    if decision['decision']=='accept_local' and item.get('local') is None:raise ValueError('Missing local result')
    if decision['decision']=='correct' and 'correction' not in decision:raise ValueError('Correction required')
    return decision

def content_segments(text):
    """Extract exact visible clauses; normalize only for matching, not evidence storage."""
    clean=re.sub(r'https?://\S+|#[^\s#]{1,40}#|#[^\s#]+',' ',text)
    chunks=re.split(r'[。！？!?；;\n]+',clean)
    unique={}
    for chunk in chunks:
        chunk=chunk.strip();key=normalized_text(chunk)
        if len(key)>=5 and key not in unique:unique[key]=chunk
    return list(unique.values())[:80]

def span_aspect_candidates(encoder,posts,train_indices,observations,threshold=.42):
    """Segment/prototype retrieval with lexical gate; exploratory, not confirmed ABSA."""
    allowed={posts[i].id for i in train_indices};pool=[o for o in observations if o['post_id'] in allowed and o['span']]
    if not pool:return {p.id:[] for p in posts}
    proto=encoder.transform([o['span'] for o in pool]);out={}
    for p in posts:
        clauses=content_segments(p.text);found={}
        if clauses:
            q=encoder.transform(clauses);lex=(q['tfidf']@proto['tfidf'].T).toarray();dense=q['hybrid']@proto['hybrid'].T
            scores=.8*lex+.2*dense
            for j,row in enumerate(scores):
                k=int(np.argmax(row));score=float(row[k]);o=pool[k]
                if score<threshold or lex[j,k]<.25:continue
                # Query segment must appear verbatim in one original field, not just cleaned text.
                span=clauses[j]
                if span not in p.headline and span not in p.content:continue
                label=(o['aspect'],o['polarity']);rec={'topic':label[0],'polarity':label[1],'subtopic_candidate':o['subaspect'],'span_candidate':span,'similarity':score,'prototype_post_id':o['post_id']}
                if label not in found or score>found[label]['similarity']:found[label]=rec
        out[p.id]=sorted(found.values(),key=lambda r:(-r['similarity'],r['topic']))[:5]
    return out

def event_detail_features(encoder,matrices,i,j,texts):
    """Downweight template hashtags and distinguish concrete shared detail from generic product words."""
    base=event_features(matrices,i,j,texts)
    def strip(t):
        t=re.sub(r'https?://\S+|#[^\s#]{1,40}#|#[^\s#]+',' ',t.lower())
        return re.sub(r'(?:iphone|苹果)\s*16\s*(?:pro\s*max|pro|plus|pm)?',' ',t)
    a,b=strip(texts[i]),strip(texts[j]);aa,bb=normalized_text(a),normalized_text(b)
    def grams(s,n):return {s[k:k+n] for k in range(max(0,len(s)-n+1))}
    x,y=grams(aa,4),grams(bb,4)
    va=encoder.vectorizer.transform([a,b]);cos=float(va[0].multiply(va[1]).sum())
    nums=lambda s:set(re.findall(r'\d+(?:\.\d+)?(?:nm|亿|万|天|月|日|hz|gb|w)?',s))
    an,bn=nums(a),nums(b)
    return base+[cos,len(x&y)/max(1,min(len(x),len(y))),len(x&y)/max(1,len(x|y)),min(len(aa),len(bb),100)/100,len(an&bn)/max(1,len(an|bn))]
