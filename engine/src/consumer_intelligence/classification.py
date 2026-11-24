from dataclasses import replace
from pathlib import Path
import re,json
from .core import Dataset

class MentionExtractor:
    # TI compatibility: mentions are not verified ownership or model attribution.
    def __init__(self,safety_pattern=None):
        self.safety=re.compile(safety_pattern or r'钢壳电池|钢包电池|金属壳电池|钢板电池|不锈钢电池|远程引爆|远程控制.{0,8}爆炸|手机.{0,8}爆炸|苹果.{0,10}爆炸|苹果.{0,6}引爆|电池.{0,8}爆炸|16.{0,8}炸弹|黎巴嫩.{0,12}爆炸|电池安全|电池.{0,5}引爆')
    def apply(self,data):
        def extract(p):
            t=re.sub(r'\s+','',(p.headline+' '+p.content).lower()); models=[]
            if re.search(r'16(?:pro|max)?(?:max|pm)|16pm|16pormax',t): models.append('Pro Max')
            if re.search(r'16pro(?!max)|16p(?!ro|m|ormax)',t): models.append('Pro')
            if '16plus' in t: models.append('Plus')
            return replace(p,model=' / '.join(models) if models else '系列／未明确',safety=bool(self.safety.search(p.headline+' '+p.content)))
        return replace(data,posts=tuple(map(extract,data.posts)))

class AnnotationClassifier:
    """Import prior human/analyst codes only when both row and exact text match."""
    def __init__(self,path,strict=True): self.annotations=json.loads(Path(path).read_text(encoding='utf8')); self.strict=strict
    def apply(self,data):
        seen=set(); out=[]
        for p in data.posts:
            a=self.annotations.get(str(p.id))
            if a:
                if a['fingerprint']!=p.fingerprint or p.original_sentiment!=-1:
                    if self.strict: raise ValueError(f'Annotation mismatch at row {p.id}')
                else:
                    seen.add(str(p.id)); p=replace(p,tags=tuple(tuple(t) for t in a['tags']),evidence=a['evidence'],classification_source='TI_analyst_annotation')
            out.append(p)
        if self.strict and seen!=set(self.annotations): raise ValueError('Missing annotated rows')
        return replace(data,posts=tuple(out))

class RegexClassifier:
    """Candidate discovery; never silently overwrites analyst labels."""
    def __init__(self,rules,negative_only=True): self.rules=[(g,s,re.compile(pattern,re.I)) for g,subs in rules.items() for s,pattern in subs.items()]; self.negative_only=negative_only
    def apply(self,data):
        def classify(p):
            if p.tags or (self.negative_only and p.sentiment!=-1): return p
            tags=tuple((g,s) for g,s,pattern in self.rules if pattern.search(p.text))
            return replace(p,tags=tags,classification_source='regex_candidate') if tags else p
        return replace(data,posts=tuple(map(classify,data.posts)))

class SentimentProvider:
    """TU extension contract: override predict; return (label, provenance)."""
    def predict(self,post): raise NotImplementedError
    def apply(self,data):
        out=[]
        for p in data.posts:
            label,source=self.predict(p)
            if label not in (-1,0,1,2,9,None) or not source: raise ValueError('Invalid sentiment output')
            out.append(replace(p,revised_sentiment=label,sentiment_source=source if label is not None else 'TI_inherited'))
        return replace(data,posts=tuple(out),mode='TU')

class ImportedSentiment(SentimentProvider):
    def __init__(self,path): self.labels=json.loads(Path(path).read_text(encoding='utf8'))
    def predict(self,p):
        a=self.labels.get(str(p.id))
        if a is None: return None,'TI_inherited'
        if a['fingerprint']!=p.fingerprint: raise ValueError(f'Sentiment fingerprint mismatch: {p.id}')
        return a['label'],a['source']

class SupervisedTopicClassifier:
    """Optional single-primary-topic model. Train on explicit (text, (group, subtopic)) examples only.
    No implicit negative examples from unclassified TI. Confidence is model probability, not validated accuracy.
    """
    def __init__(self,threshold=.75): self.threshold=threshold; self.model=None; self.labels={}
    def fit(self,examples):
        from sklearn.pipeline import make_pipeline
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.linear_model import LogisticRegression
        examples=list(examples); texts=[x[0] for x in examples]; labels=[json.dumps(list(x[1]),ensure_ascii=False) for x in examples]
        if len(set(labels))<2: raise ValueError('Need at least two explicitly labeled classes')
        self.model=make_pipeline(TfidfVectorizer(analyzer='char',ngram_range=(2,4),sublinear_tf=True),LogisticRegression(max_iter=1000,random_state=42,class_weight='balanced')); self.model.fit(texts,labels); return self
    def apply(self,data):
        if self.model is None: raise ValueError('Fit classifier before use')
        out=list(data.posts); idx=[i for i,p in enumerate(out) if not p.tags and p.sentiment==-1]
        if idx:
            probs=self.model.predict_proba([out[i].text for i in idx]); classes=self.model.classes_
            for i,row in zip(idx,probs):
                j=int(row.argmax())
                if row[j]>=self.threshold: out[i]=replace(out[i],tags=(tuple(json.loads(classes[j])),),classification_source='supervised_candidate')
        return replace(data,posts=tuple(out))
