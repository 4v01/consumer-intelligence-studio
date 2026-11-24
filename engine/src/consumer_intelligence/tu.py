"""TU semantic annotations are independent of the immutable TI domain model.
Historical provenance is imported, not independently validated as model output.
"""
from dataclasses import dataclass, asdict, replace
from collections import Counter, defaultdict
from pathlib import Path
import csv,json
from .core import Dataset,Post
from .analytics import compare

LABELS={'Negative':-1,'Neutral':0,'Positive':1,'Mixed':2,'Unclear':9}
@dataclass(frozen=True)
class SentimentAnnotation:
    post_id:int
    fingerprint:str
    label:int
    source:str
    scope:str
    version:str
    evidence_span:str=''
    note:str=''
    def validate(self,p:Post):
        if self.post_id!=p.id or self.fingerprint!=p.fingerprint or self.label not in LABELS.values():raise ValueError(f'Invalid annotation {self.post_id}')
        if self.evidence_span and self.evidence_span not in p.text:raise ValueError(f'Non-verbatim evidence {p.id}')
@dataclass(frozen=True)
class AspectObservation:
    post_id:int
    fingerprint:str
    aspect:str
    subaspect:str
    polarity:str
    evidence_type:str
    span:str
    issue_status:str
    source:str='stage1_targeted_seed'
    def validate(self,p:Post):
        if p.id!=self.post_id or p.fingerprint!=self.fingerprint or self.polarity not in LABELS or not self.span or self.span not in p.text:raise ValueError(f'Invalid aspect evidence {self.post_id}: {self.span}')
@dataclass(frozen=True)
class IssueEvidence:
    post_id:int
    topic:str
    subtopic:str
    evidence_type:str
    source:str
    span:str=''
    status:str='selective_historical_code'
@dataclass(frozen=True)
class BuzzCluster:
    cluster_id:int
    members:tuple[int,...]
    representative_id:int
    method:str='character_tfidf_dbscan'

def load_historical(ti,path):
    with open(path,encoding='utf-8-sig',newline='') as f: rows=list(csv.DictReader(f))
    h={int(r['TI_row_id']):r for r in rows}; posts={p.id:p for p in ti.posts}
    if len(rows)!=len(h) or h.keys()!=posts.keys():raise ValueError('Historical row coverage mismatch')
    for i,p in posts.items():
        r=h[i]
        if (p.headline,p.content,p.url,p.original_sentiment)!=(r['headline'],r['content'],r['url'],int(r['sentiment'])):raise ValueError(f'Historical source mismatch {i}')
    return h

def load_annotations(ti,history,config):
    annotations={}; posts={p.id:p for p in ti.posts}
    for p in ti.posts:
        r=history[p.id]; status=r['review_status']
        if status=='TI 继承/未复验':continue
        annotations[p.id]=SentimentAnnotation(p.id,p.fingerprint,LABELS[r['sentiment_revised']], 'historical:'+status,'historical_mixed_scope','legacy',note=r['review_note'])
    for label,ids in json.loads(Path(config).read_text(encoding='utf8')).items():
        for i in ids:
            if i in annotations or i not in posts:raise ValueError(f'Duplicate or unknown annotation {i}')
            p=posts[i]
            annotations[i]=SentimentAnnotation(i,p.fingerprint,LABELS[label],'stage1_dialogue_excerpt','target_directed_post_expression','0.3.0',note='Contextual judgement from inspected headline/body excerpts; not API inference or independently validated full-text review. Unclear includes no discernible target evaluation.')
    return annotations

def apply_annotations(ti,annotations):
    posts=[]
    for p in ti.posts:
        a=annotations.get(p.id)
        if a:a.validate(p)
        posts.append(replace(p,revised_sentiment=a.label if a else None,sentiment_source=a.source if a else 'TI_inherited'))
    return replace(ti,posts=tuple(posts),mode='TU')

def load_aspects(ti,path):
    posts={p.id:p for p in ti.posts}; out=[]
    with open(path,encoding='utf8',newline='') as f:
        for r in csv.DictReader(f,delimiter='\t'):
            p=posts[int(r.pop('id'))]; a=AspectObservation(p.id,p.fingerprint,**r);a.validate(p);out.append(a)
    return tuple(out)

def issue_evidence(ti,history,aspects):
    out=[]
    for p in ti.posts:
        for topic,subtopic in p.tags:out.append(IssueEvidence(p.id,topic,subtopic,p.evidence,'TI_selective_code'))
        r=history[p.id]
        if r['issue_primary']:
            out.append(IssueEvidence(p.id,r['issue_primary'],'',r['evidence_type'],'historical_TU',status='historical_issue_not_revalidated'))
    for a in aspects:
        if a.issue_status!='非问题':out.append(IssueEvidence(a.post_id,a.aspect,a.subaspect,a.evidence_type,a.source,a.span,a.issue_status))
    return tuple(out)

def semantic_summary(ti,tu,annotations,aspects,issues):
    result=compare(ti,tu)
    n=len(ti.posts); sources=Counter(a.source for a in annotations.values()); sources['TI_inherited']=n-len(annotations)
    revised=[p for p in tu.posts if p.revised_sentiment is not None]
    known=[p for p in revised if p.sentiment!=9]
    aspect_groups=defaultdict(lambda:defaultdict(set))
    for a in aspects:aspect_groups[a.aspect][a.polarity].add(a.post_id)
    source_distributions=defaultdict(Counter)
    for p in tu.posts:source_distributions[p.sentiment_source][p.sentiment]+=1
    result.update({'source_distributions':{k:dict(v) for k,v in source_distributions.items()},'source_counts':dict(sources),'revised_distribution':dict(Counter(p.sentiment for p in revised)),'all_distribution':dict(Counter(p.sentiment for p in tu.posts)),'ti_distribution':dict(Counter(p.sentiment for p in ti.posts)), 'reviewed_determinate':len(known),'reviewed_unclear':len(revised)-len(known),'inherited':n-len(revised),'aspect_observations':len(aspects),'aspect_posts':len({a.post_id for a in aspects}),'aspect_groups':{g:{k:len(v) for k,v in d.items()} for g,d in aspect_groups.items()},'issue_source_counts':dict(Counter(i.source for i in issues)), 'issue_distinct_posts_by_source':{s:len({i.post_id for i in issues if i.source==s}) for s in {i.source for i in issues}},'ti_issue_posts_retained':len({i.post_id for i in issues if i.source=='TI_selective_code'}),'new_negative_uncoded_ids':[p.id for p in tu.posts if p.original_sentiment!=-1 and p.sentiment==-1 and not p.tags], 'warning':'Mixed scope historical + excerpt labels + inherited TI. Not a fully validated negative rate. TI topic comparison only shows sensitivity of the same selective tags to post sentiment; issue evidence remains separate. Aspect seed is selective, not exhaustive.'})
    return result
