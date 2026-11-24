"""Declarative chart contracts; counts always use distinct post IDs per cell."""
from dataclasses import dataclass, field, replace
from .analytics import Analytics

@dataclass(frozen=True)
class ChartSpec:
    id: str
    title: str
    chart_type: str
    dimension: str
    breakdown: str = 'sentiment'
    metric: str = 'count'
    filters: dict = field(default_factory=dict)
    exclude: tuple = ()
    top: int | None = None
    order: str = 'key'
    sentiment_basis: str = 'sentiment'
    def evaluate(self, dataset):
        if self.chart_type not in ('bar','stacked_bar','donut','line','heatmap','table'):
            raise ValueError('Unsupported chart type')
        filters=dict(self.filters)
        if 'sentiment' in filters and self.sentiment_basis!='sentiment':
            if self.sentiment_basis in filters: raise ValueError('Conflicting sentiment filters')
            filters[self.sentiment_basis]=filters.pop('sentiment')
        data=dataset.filter(**filters)
        if 'topic' in self.filters and 'subtopic' in (self.dimension,self.breakdown):
            data=replace(data,posts=tuple(replace(p,tags=tuple(t for t in p.tags if t[0]==self.filters['topic'])) for p in data.posts))
        result=Analytics(data,self.sentiment_basis).pivot(self.dimension,self.breakdown,self.metric)
        rows=[r for r in result['rows'] if r['key'] not in self.exclude]
        if self.order=='desc': rows.sort(key=lambda r: (-(r['total'] or 0),str(r['key'])))
        elif self.order!='key': raise ValueError('Unsupported order')
        if self.top is not None: rows=rows[:self.top]
        return {**result,'rows':rows,'id':self.id,'title':self.title,'chart_type':self.chart_type,'base':len(data.posts),'filters':self.filters,'mode':data.mode,'sentiment_basis':self.sentiment_basis}

def evaluate_specs(dataset, config):
    specs=[ChartSpec(**{'sentiment_basis':config.get('sentiment_basis','sentiment'),**x}) for x in config['charts']]
    if len({s.id for s in specs})!=len(specs): raise ValueError('Duplicate chart IDs')
    return {s.id:s.evaluate(dataset) for s in specs}
