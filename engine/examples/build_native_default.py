"""Build the reference commercial Deck with native PowerPoint charts."""
import json
from pathlib import Path
from consumer_intelligence.workbench import load
from consumer_intelligence.exchange import client_snapshot
from export_native_deck import export
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT.parent/'delivery'
snap=client_snapshot(load(ROOT)[0]);filters={k:'' for k in ('date','platform','sentiment','topic','subtopic','evidence','q','sentiment_basis','other_sentiment')}
layout={'template':'evidence','schema':'ci.deck.v3','snapshot':snap['snapshot_sha256'],'copy':{'kind':'full','filters':filters,'snapshot':snap['snapshot_sha256']},'edits':{},'title':'触控声量集中，供货与系统更具亲述体验线索','subtitle':'分离声量、证据来源与情感口径，识别新品传播风险和真实使用旅程中的摩擦。','actions':['优先验证系统与交付摩擦','验证影像创新价值','分离报道与亲述体验']}
path=ROOT/'build/default_native_layout.json';path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(layout,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps(export(path,OUT/'TU_Native_Deck.pptx'),ensure_ascii=False,indent=2))
