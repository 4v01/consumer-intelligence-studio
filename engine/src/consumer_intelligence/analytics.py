from collections import Counter
from itertools import product
from .core import Dataset

def ratio(a,b): return a/b if b else None
class Analytics:
    def __init__(self,data:Dataset,sentiment_basis="sentiment"):
        if sentiment_basis not in ("sentiment","sentiment_c","original_sentiment","revised_sentiment"): raise ValueError("Unsupported sentiment basis")
        if sentiment_basis=="revised_sentiment" and any(p.revised_sentiment is None for p in data.posts): raise ValueError("Revised sentiment missing; choose sentiment_c or complete annotations")
        self.data=data; self.sentiment_basis=sentiment_basis
    def label(self,p): return getattr(p,self.sentiment_basis)
    def values(self,p,dim):
        if dim=="sentiment": return [self.label(p)]
        if dim=='topic': return sorted({x[0] for x in p.tags}) or ['未编码']
        if dim=='subtopic': return sorted({x[1] for x in p.tags}) or ['未编码']
        if dim not in ('date','platform','model','sentiment','original_sentiment','sentiment_c','revised_sentiment','evidence','safety','cluster','classification_source','sentiment_source'): raise ValueError(f'Unsupported dimension: {dim}')
        return [getattr(p,dim)]
    def pivot(self,row,col,metric='count'):
        if metric not in ('count','negative','negative_rate','coded','row_share'): raise ValueError('Unsupported metric')
        cells={}; rows={}; cols=set()
        for p in self.data.posts:
            for r in self.values(p,row):
                rows.setdefault(r,[]).append(p)
                for c in self.values(p,col): cols.add(c); cells.setdefault((r,c),[]).append(p)
        def calc(ps,base):
            n=sum(self.label(p)==-1 for p in ps)
            return {'count':len(ps),'negative':n,'negative_rate':ratio(n,len(ps)),'coded':sum(bool(p.tags) for p in ps),'row_share':ratio(len(ps),len(base))}[metric]
        cs=sorted(cols,key=str)
        return {'row_dimension':row,'column_dimension':col,'metric':metric,'columns':cs,'rows':[{'key':r,'values':[calc(cells.get((r,c),[]),ps) for c in cs],'total':calc(ps,ps)} for r,ps in sorted(rows.items(),key=lambda x:str(x[0]))], 'sentiment_basis':self.sentiment_basis,'note':'Distinct posts per cell; multilabel rows/columns may overlap. Rates are fractions; null means undefined.'}
    def summary(self):
        d=self.data.posts; neg=[p for p in d if self.label(p)==-1]; coded=[p for p in neg if p.tags]; g=sorted({t[0] for p in neg for t in p.tags}); days=sorted({p.date for p in d}); subsets={k:[p for p in neg if any(t[0]==k for t in p.tags)] for k in g}; c=Counter
        return dict(total=len(d),sentiment=dict(c(self.label(p) for p in d)),original_sentiment=dict(c(p.original_sentiment for p in d)),dates=dict(c(p.date for p in d)),platforms=c(p.platform for p in d).most_common(),groups={k:len(v) for k,v in subsets.items()},coded=len(coded),product=sum(any(t[0] not in ('价格与维修','供货与售后') for t in p.tags) for p in neg),safety=sum(p.safety for p in d),safetyneg=sum(p.safety for p in neg),overlap=sum(p.safety and bool(p.tags) for p in neg),uncoded_negative=sum(not p.tags for p in neg),only_safety=sum(p.safety and not p.tags for p in neg),subs={k:dict(c(s for p in v for gg,s in set(p.tags) if gg==k)) for k,v in subsets.items()},daily={day:dict(c(self.label(p) for p in d if p.date==day)) for day in days},evidence={k:dict(c(p.evidence for p in v)) for k,v in subsets.items()},mode=self.data.mode,sentiment_basis=self.sentiment_basis,negative_rate=ratio(len(neg),len(d)),coded_negative_rate=ratio(len(coded),len(neg)),classification_sources=dict(c(p.classification_source for p in d)),sentiment_sources=dict(c(p.sentiment_source for p in d)))
    def clusters(self):
        groups={}
        for p in self.data.posts:
            if p.cluster>=0: groups.setdefault(p.cluster,[]).append(p)
        return [{'id':k,'buzz':len(v),'negative':sum(self.label(p)==-1 for p in v),'platforms':dict(Counter(p.platform for p in v)),'representative_id':min(v,key=lambda p:(len(p.text),p.id)).id,'members':[p.id for p in v]} for k,v in sorted(groups.items(),key=lambda kv:(-len(kv[1]),kv[0]))]
    def deep_dive(self,topic):
        d=self.data.filter(topic=topic); a=Analytics(d,self.sentiment_basis); n=len(d.posts)
        return {'topic':topic,'buzz':n,'negative':sum(self.label(p)==-1 for p in d.posts),'subtopics':dict(Counter(s for p in d.posts for g,s in set(p.tags) if g==topic)),'evidence':dict(Counter(p.evidence for p in d.posts)),'platforms':dict(Counter(p.platform for p in d.posts)),'daily':dict(Counter(p.date for p in d.posts)),'records':[p.id for p in d.posts]}

def compare(ti:Dataset,tu:Dataset):
    """Paired TI/TU comparison, rejecting mismatched text or original labels."""
    if ti.mode!='TI' or tu.mode!='TU': raise ValueError('Expected TI and TU')
    a={p.id:p for p in ti.posts}; b={p.id:p for p in tu.posts}
    if a.keys()!=b.keys() or any(a[k].fingerprint!=b[k].fingerprint or a[k].original_sentiment!=b[k].original_sentiment for k in a): raise ValueError('Datasets do not share original records')
    transitions=Counter((a[k].sentiment,b[k].sentiment) for k in a); x=Analytics(ti).summary(); y=Analytics(tu).summary()
    return {'total':len(a),'changed':sum(a[k].sentiment!=b[k].sentiment for k in a),'revised':sum(b[k].revised_sentiment is not None for k in b),'transitions':[{'original':i,'revised':j,'count':n} for (i,j),n in sorted(transitions.items())],'negative_rate_ti':x['negative_rate'],'negative_rate_tu':y['negative_rate'],'topic_comparison':[{'topic':g,'ti':x['groups'].get(g,0),'tu':y['groups'].get(g,0),'delta':y['groups'].get(g,0)-x['groups'].get(g,0)} for g in sorted(set(x['groups'])|set(y['groups']))]}
