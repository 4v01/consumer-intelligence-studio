"""Export a TI/TU analysis for a workbook or CSV."""
import argparse
import json
from pathlib import Path

from .classification import AnnotationClassifier, ImportedSentiment, MentionExtractor, RegexClassifier
from .clustering import NearDuplicateClusterer, TopicExplorer
from .core import Pipeline, Reader
from .export import ReportExporter, write_json
from .segmentation import segment_texts


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf8'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input')
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--sheet', default='0')
    parser.add_argument('--mapping', help='JSON mapping from input headers to standard fields')
    parser.add_argument('--annotations')
    parser.add_argument('--rules')
    parser.add_argument('--tu-labels')
    parser.add_argument('--cluster', action='store_true', help='Identify near-duplicate posts')
    parser.add_argument('--eps', type=float, default=.22)
    parser.add_argument('--topics', type=int, default=0)
    parser.add_argument('--segments', action='store_true', help='Select text clusters by silhouette')
    parser.add_argument('--html-template')
    parser.add_argument('--report-config')
    parser.add_argument('--sentiment-basis', default='sentiment',
                        choices=('sentiment', 'sentiment_c', 'original_sentiment', 'revised_sentiment'))
    args = parser.parse_args()
    data = Reader().read(args.input, sheet=int(args.sheet) if args.sheet.isdigit() else args.sheet,
                         mapping=read_json(args.mapping) if args.mapping else None, allow_partial=True)
    steps = [MentionExtractor()]
    if args.annotations:
        steps.append(AnnotationClassifier(args.annotations))
    if args.tu_labels:
        steps.append(ImportedSentiment(args.tu_labels))
    if args.rules:
        steps.append(RegexClassifier(read_json(args.rules)))
    if args.cluster:
        steps.append(NearDuplicateClusterer(eps=args.eps))
    data = Pipeline(steps).run(data)
    topics = TopicExplorer(args.topics).fit(data) if args.topics else []
    config = read_json(args.report_config) if args.report_config else None
    summary = ReportExporter().export(data, args.out, args.html_template, topics, config,
                                      sentiment_basis=args.sentiment_basis)
    if args.segments:
        result, _, _ = segment_texts([post.text for post in data.posts])
        labels = result.pop('labels')
        result['posts'] = [{'post_id': post.id, 'cluster': label} for post, label in zip(data.posts, labels)]
        write_json(args.out / 'segments.json', result)
    print(json.dumps({key: summary[key] for key in ('mode', 'total', 'sentiment', 'coded', 'safety')},
                     ensure_ascii=False))


if __name__ == '__main__':
    main()
