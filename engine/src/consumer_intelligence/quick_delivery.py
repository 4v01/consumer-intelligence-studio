"""Raw-only delivery; no Skill, embeddings, historical annotations or model loading."""
from pathlib import Path
from .core import Reader
from .exchange import client_snapshot

def raw_snapshot(path, sheet=0, mapping=None):
    """Use a minimal schema: date, source, text (headline or content), sentiment_c.

    Optional metadata is filled with empty strings, not synthetic labels.
    Column mappings follow {input column: canonical column}.
    """
    data=Reader().read(path,sheet=sheet,mapping=mapping,allow_partial=True)
    posts=[dict(id=str(p.id),date=p.date,platform=p.platform,headline=p.headline,content=p.content,url=p.url,original_sentiment=str(p.sentiment_c),revised_sentiment='',sentiment_source='not_run',fingerprint=p.fingerprint) for p in data.posts]
    return {**client_snapshot(dict(posts=posts,issues=[],aspects=[],events=[])),'raw_only':True,'source_file':Path(path).name}
