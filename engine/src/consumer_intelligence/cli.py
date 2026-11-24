import argparse,json
from pathlib import Path
from .core import Reader,Pipeline
from .classification import MentionExtractor,AnnotationClassifier,RegexClassifier,ImportedSentiment
from .clustering import NearDuplicateClusterer,TopicExplorer
from .export import ReportExporter

def main():
    p=argparse.ArgumentParser();p.add_argument('input');p.add_argument('--out',required=True);p.add_argument('--annotations');p.add_argument('--rules');p.add_argument('--tu-labels');p.add_argument('--cluster',action='store_true');p.add_argument('--eps',type=float,default=.22);p.add_argument('--topics',type=int,default=0);p.add_argument('--html-template');p.add_argument('--report-config');p.add_argument('--sentiment-basis',choices=['sentiment','sentiment_c','original_sentiment','revised_sentiment'],default='sentiment');args=p.parse_args()
    data=Reader().read(args.input);steps=[MentionExtractor()]
    if args.annotations: steps.append(AnnotationClassifier(args.annotations))
    if args.tu_labels: steps.append(ImportedSentiment(args.tu_labels))
    if args.rules: steps.append(RegexClassifier(json.loads(Path(args.rules).read_text(encoding='utf8'))))
    if args.cluster: steps.append(NearDuplicateClusterer(eps=args.eps))
    data=Pipeline(steps).run(data);topics=TopicExplorer(args.topics).fit(data) if args.topics else [];s=ReportExporter().export(data,args.out,args.html_template,topics,json.loads(Path(args.report_config).read_text(encoding='utf8')) if args.report_config else None,sentiment_basis=args.sentiment_basis);print(json.dumps({k:s[k] for k in ('mode','total','sentiment','coded','safety')},ensure_ascii=False))
if __name__=='__main__': main()
