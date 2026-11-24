from __future__ import annotations
from dataclasses import dataclass, field, replace, asdict
from pathlib import Path
from typing import Protocol, Iterable
import hashlib, json, re
import pandas as pd

def post_text(headline, content):
    return headline if headline == content else headline + '\n' + content


@dataclass(frozen=True)
class Post:
    id: int
    date: str
    platform: str
    author: str
    url: str
    headline: str
    content: str
    original_sentiment: int
    model: str = '系列／未明确'
    tags: tuple[tuple[str,str], ...] = ()
    safety: bool = False
    evidence: str = '其他／未区分'
    revised_sentiment: int | None = None
    sentiment_source: str = 'TI'
    classification_source: str = 'unclassified'
    cluster: int = -1
    raw_tag: str = ''
    published_at: str = ''
    @property
    def sentiment_c(self):
        return self.original_sentiment
    @property
    def sentiment(self):
        return self.original_sentiment if self.revised_sentiment is None else self.revised_sentiment
    @property
    def text(self):
        return post_text(self.headline, self.content)
    @property
    def fingerprint(self):
        return hashlib.sha256((self.headline+'\0'+self.content).encode()).hexdigest()
    def record(self):
        return {**asdict(self),'sentiment':self.sentiment,'sentiment_c':self.sentiment_c}

@dataclass(frozen=True)
class Dataset:
    posts: tuple[Post,...]
    source: str = ''
    mode: str = 'TI'
    def __post_init__(self):
        if len({p.id for p in self.posts}) != len(self.posts): raise ValueError('Duplicate row IDs')
        if self.mode not in ('TI','TU'): raise ValueError('Invalid mode')
        if self.mode=='TI' and any(p.revised_sentiment is not None for p in self.posts): raise ValueError('TI cannot contain revised sentiment')
    def filter(self, **criteria):
        def match(p,k,v):
            if k=='topic': return v in {t[0] for t in p.tags}
            if k=='subtopic': return v in {t[1] for t in p.tags}
            if k=='query': return str(v).casefold() in p.text.casefold()
            return getattr(p,k)==v
        return replace(self,posts=tuple(p for p in self.posts if all(match(p,k,v) for k,v in criteria.items())))
    def frame(self): return pd.DataFrame([p.record() for p in self.posts],columns=[*Post.__dataclass_fields__,'sentiment','sentiment_c'])

class Reader:
    required=('pub_time','source','author','url','headline','content','sentiment_c','Tag')
    def read(self,path, sheet=0, mapping=None, allow_partial=False):
        path=Path(path); frame=pd.read_csv(path,keep_default_na=False) if path.suffix.lower()=='.csv' else pd.read_excel(path,sheet_name=sheet,keep_default_na=False)
        if mapping: frame=frame.rename(columns=mapping)
        if frame.columns.duplicated().any(): raise ValueError('Duplicate mapped columns')
        if allow_partial:
            if not {'headline','content'} & set(frame.columns): raise ValueError('headline or content is required')
            for col in ('headline','content','author','url','Tag'):
                if col not in frame.columns: frame[col]=''
        missing=set(self.required)-set(frame.columns)
        if missing: raise ValueError(f'Missing columns: {sorted(missing)}')
        posts=[]
        for i,r in enumerate(frame.to_dict('records'),2):
            if not any(str(r[k]).strip() for k in ('url','headline','content')): continue
            if str(r['sentiment_c']) not in ('-1','0','1','-1.0','0.0','1.0'): raise ValueError(f'Invalid sentiment at row {i}')
            dt=pd.to_datetime(r['pub_time'],errors='coerce')
            posts.append(Post(i,dt.strftime('%Y-%m-%d') if not pd.isna(dt) else 'Unknown',str(r['source']),str(r['author']),str(r['url']),str(r['headline']),str(r['content']),int(float(r['sentiment_c'])),raw_tag=str(r['Tag']),published_at=dt.isoformat() if not pd.isna(dt) else ''))
        return Dataset(tuple(posts),str(path))

class Transform(Protocol):
    def apply(self,data:Dataset)->Dataset: ...

@dataclass
class Pipeline:
    steps: list[Transform] = field(default_factory=list)
    def run(self,data):
        for step in self.steps: data=step.apply(data)
        return data
