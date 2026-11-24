"""Retrieval backends; corpus-trained vectors are not pretrained semantic models."""
import re
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.decomposition import TruncatedSVD
from sklearn.preprocessing import normalize
from sklearn.neighbors import NearestNeighbors

def tokens(text):
    return re.findall(r'[\u3400-\u9fff]|[a-z0-9]+', text.lower())

def lexical(texts):
    return TfidfVectorizer(analyzer='char',ngram_range=(2,4),min_df=2,sublinear_tf=True).fit_transform(texts)

def latent(matrix,seed=42):
    n=min(128,min(matrix.shape)-1)
    if n<1: raise ValueError('Insufficient corpus')
    return normalize(TruncatedSVD(n_components=n,random_state=seed).fit_transform(matrix))

def fasttext(texts,seed=42):
    from gensim.models import FastText
    corpus=[tokens(t) for t in texts]; model=FastText(sentences=corpus,vector_size=96,window=5,min_count=2,workers=1,sg=1,epochs=25,seed=seed,bucket=20000)
    rows=[np.mean([model.wv[t] for t in row],axis=0) if row else np.zeros(96) for row in corpus]
    return normalize(np.asarray(rows)),model

def pretrained(texts,model_id,revision,device='cpu',local_only=True):
    if not revision: raise ValueError('Pin model revision or local snapshot path')
    from sentence_transformers import SentenceTransformer
    model=SentenceTransformer(model_id,revision=revision,device=device,local_files_only=local_only,trust_remote_code=False)
    return model.encode(texts,batch_size=8,normalize_embeddings=True,show_progress_bar=True)

def neighbors(matrix,ids,k=10):
    if len(ids)!=matrix.shape[0] or len(set(ids))!=len(ids): raise ValueError('Invalid IDs')
    if len(ids)<2:return {}
    distances,indices=NearestNeighbors(metric='cosine',algorithm='brute',n_neighbors=min(k+1,len(ids))).fit(matrix).kneighbors(matrix)
    return {pid:[(ids[j],float(1-d)) for d,j in zip(ds,js) if j!=i][:k] for i,(pid,ds,js) in enumerate(zip(ids,distances,indices))}

def pair_set(neighborhood):
    return {tuple(sorted((a,b))) for a,ns in neighborhood.items() for b,_ in ns}

def reciprocal_rank_fusion(neighborhoods,constant=60):
    if constant<=0:raise ValueError('constant must be positive')
    scores={}
    for ns in neighborhoods:
        local={}
        for a,rows in ns.items():
            for rank,(b,_) in enumerate(rows,1):
                pair=tuple(sorted((a,b)));local[pair]=max(local.get(pair,0),1/(constant+rank))
        for pair,v in local.items():scores[pair]=scores.get(pair,0)+v
    return sorted(scores.items(),key=lambda x:(-x[1],x[0]))
