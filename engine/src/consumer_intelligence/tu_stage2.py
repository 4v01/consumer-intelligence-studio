"""Selective aspect evidence, source-aware issue union, and lexical Buzz analysis."""
from dataclasses import asdict
from collections import Counter, defaultdict
import json,re
from pathlib import Path
from .clustering import NearDuplicateClusterer
from .analytics import Analytics

class Taxonomy:
    def __init__(self, path):
        self.doc=json.loads(Path(path).read_text(encoding='utf8'))
        self.topics=tuple(self.doc['topics'])
    def canonical(self, topic):
        topic=self.doc['aliases'].get(topic,topic)
        if topic not in self.topics:raise ValueError(f'Unmapped topic: {topic}')
        return topic

def merge_issues(issues,taxonomy):
    """One post-topic unit; source observations preserved, never sum as complaints."""
    grouped=defaultdict(list)
    for i in issues:grouped[(i.post_id,taxonomy.canonical(i.topic))].append(i)
    out=[]
    for (pid,topic), obs in sorted(grouped.items()):
        direct=[i for i in obs if i.span]
        out.append(dict(post_id=pid,topic=topic,subtopics=sorted({i.subtopic for i in obs if i.subtopic}),sources=sorted({i.source for i in obs}),has_span=bool(direct),direct_statuses=sorted({i.status for i in direct}),direct_evidence_types=sorted({i.evidence_type for i in direct}),observations=[asdict(i) for i in obs]))
    return out

def issue_summary(data,merged):
    posts={p.id:p for p in data.posts}; groups=defaultdict(list)
    for r in merged:groups[r['topic']].append(r)
    out=[]
    for topic, rs in groups.items():
        ids={r['post_id'] for r in rs}; direct=[r for r in rs if r['has_span']]
        experienced={r['post_id'] for r in direct if any(o['status']=='体验异常' and o['evidence_type'] in ('亲述','测试') for o in r['observations'] if o['span'])}
        reported={r['post_id'] for r in direct if any(o['evidence_type']=='报道' for o in r['observations'] if o['span'])}
        out.append(dict(topic=topic,buzz=len(ids),with_span=len(direct),firsthand_experience=len(experienced),report=len(reported),legacy_only=len(rs)-len(direct),sentiment=dict(Counter(posts[i].sentiment for i in ids)),platforms=dict(Counter(posts[i].platform for i in ids)),dates=dict(Counter(posts[i].date for i in ids)),subtopics=dict(Counter(s for r in rs for s in r['subtopics'])),post_ids=sorted(ids)))
    return sorted(out,key=lambda x:(-x['buzz'],x['topic']))

def unclear_triage(data,history):
    """Conservative routing only; does not revise sentiment or validate legacy flags."""
    out=[]
    for p in data.posts:
        if p.sentiment!=9:continue
        h=history[p.id]['relevance']; raw=p.text.strip(); cleaned=re.sub(r'#[^#\s]+|\[[^\]]+\]|[\W_]+','',raw)
        if h in ('非目标/无关','非目标故障/待核'):route='legacy_off_target_candidate'
        elif h=='推广/非评价候选':route='legacy_promotion_candidate'
        elif len(cleaned)<8:route='short_or_tag_only_candidate'
        else:route='semantic_review_required'
        out.append(dict(post_id=p.id,fingerprint=p.fingerprint,route=route,legacy_relevance=h))
    return out

def buzz_sensitivity(data, merged, eps_values=(.16,.22,.28)):
    out=[]; groups=[]
    for eps in eps_values:
        d=NearDuplicateClusterer(eps=eps).apply(data); c=Analytics(d).clusters(); out.append(dict(eps=eps,clusters=len(c),clustered_posts=sum(x['buzz'] for x in c),largest=max((x['buzz'] for x in c),default=0),cross_platform_clusters=sum(len(x['platforms'])>1 for x in c)))
        if eps==.22:groups=c
    pmap={p.id:p for p in data.posts}; themes=[]
    for topic in ('触控与显示','影像与相机','系统与连接','供货与售后'):
        ids={r['post_id'] for r in merged if r['topic']==topic}; themes.append((topic,ids))
    themes.append(('安全争议（既有规则）',{p.id for p in data.posts if p.safety}))
    chains=[]
    for topic,ids in themes:
        # Descriptive compression only, not count of incidents or event IDs.
        overlap=[len(ids&set(c['members'])) for c in groups]; excess=sum(max(0,k-1) for k in overlap)
        chains.append(dict(topic=topic,buzz=len(ids),lexical_cluster_members=sum(k for k in overlap if k>=2),lexical_compressed_units=len(ids)-excess,platforms=dict(Counter(pmap[i].platform for i in ids)),dates=dict(Counter(pmap[i].date for i in ids)),post_ids=sorted(ids)))
    return {'threshold_sensitivity':out,'clusters_default':groups,'theme_chains':chains,'warning':'主题链非独立事件；压缩量仅按默认阈值近似文本簇内部重合计算，不等于去重后事故数。'}
