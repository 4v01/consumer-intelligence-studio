from dataclasses import replace
import re
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.cluster import DBSCAN
from sklearn.decomposition import NMF
import numpy as np

class NearDuplicateClusterer:
    def __init__(self,eps=.22,min_samples=2,min_chars=25,max_features=40000):
        self.eps=eps; self.min_samples=min_samples; self.min_chars=min_chars; self.max_features=max_features
    @staticmethod
    def normalize(text): return re.sub(r'[^\w\u4e00-\u9fff]','',re.sub(r'https?://\S+','',text.lower()))
    def apply(self,data):
        texts=[self.normalize(p.text) for p in data.posts]; eligible=[i for i,t in enumerate(texts) if len(t)>=self.min_chars]; labels=np.full(len(texts),-1,dtype=int)
        if len(eligible)>=self.min_samples:
            x=TfidfVectorizer(analyzer='char',ngram_range=(2,4),max_features=self.max_features,sublinear_tf=True,dtype=np.float32).fit_transform([texts[i] for i in eligible]); labels[eligible]=DBSCAN(eps=self.eps,min_samples=self.min_samples,metric='cosine',algorithm='brute').fit_predict(x)
        return replace(data,posts=tuple(replace(p,cluster=int(l)) for p,l in zip(data.posts,labels)))

class TopicExplorer:
    def __init__(self,n_topics=10): self.n_topics=n_topics
    def fit(self,data):
        texts=[p.text for p in data.posts if len(p.text.strip())>=10]
        if not texts: return []
        v=TfidfVectorizer(analyzer='char',ngram_range=(2,4),min_df=2,max_features=12000)
        try: x=v.fit_transform(texts)
        except ValueError: return []
        n=min(self.n_topics,*x.shape); m=NMF(n_components=n,init='nndsvda',random_state=42,max_iter=400); w=m.fit_transform(x); features=v.get_feature_names_out(); assignments=w.argmax(axis=1)
        return [{'topic':i,'terms':features[row.argsort()[-10:][::-1]].tolist(),'dominant_posts':int(((assignments==i)&(w.max(axis=1)>0)).sum())} for i,row in enumerate(m.components_)]
