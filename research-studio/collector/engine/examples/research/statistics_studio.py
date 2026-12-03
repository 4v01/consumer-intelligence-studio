"""Run Studio's text models on the clock-filtered originals."""
from dataclasses import dataclass
from pathlib import Path
import sys
@dataclass(frozen=True)
class TextPost:
    text:str
    key:str
    cluster:int=-1
@dataclass(frozen=True)
class Batch:
    posts:tuple
def run(rows):
    from importlib.util import spec_from_file_location,module_from_spec
    source=Path(__file__).resolve().parents[2]/"src/consumer_intelligence/clustering.py"
    spec=spec_from_file_location("studio_clustering",source)
    module=module_from_spec(spec);spec.loader.exec_module(module)
    NearDuplicateClusterer,TopicExplorer=module.NearDuplicateClusterer,module.TopicExplorer
    batch=Batch(tuple(TextPost(r["text"],r["platform"]+"/"+r["id"]) for r in rows))
    groups={}
    for post in NearDuplicateClusterer().apply(batch).posts:
        if post.cluster>=0:groups.setdefault(str(post.cluster),[]).append(post.key)
    return {"duplicates":groups,"topics":TopicExplorer(n_topics=6).fit(batch)}
