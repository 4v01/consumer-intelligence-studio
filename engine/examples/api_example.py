from pathlib import Path
from consumer_intelligence import *
import sys
root=Path(__file__).resolve().parents[1]
ti=Pipeline([MentionExtractor(), AnnotationClassifier(root/'config/ti_annotations.json'), NearDuplicateClusterer()]).run(Reader().read(sys.argv[1]))
print(Analytics(ti).summary())
print(Analytics(ti.filter(platform='新浪微博')).pivot('date','topic'))
print(Analytics(ti).deep_dive('触控与显示'))
# TU: supply real external labels with exact text fingerprints; this does not call GPT.
if len(sys.argv)>2:
    tu=ImportedSentiment(sys.argv[2]).apply(ti)
    print(compare(ti,tu))
    ReportExporter().export(tu,root/'build/api_example')
