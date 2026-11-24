"""Optional workbook export. Requires artifact_tool (available in ChatGPT runtime).
The original workbook is imported; new sheets are added to a separate copy.
"""
from pathlib import Path
import argparse,csv,json
from artifact_tool import Blob,SpreadsheetFile
ROOT=Path(__file__).resolve().parents[1]

def read_rows(path):
    with open(path,encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))

def sheet(wb,name,headers,rows,widths):
    s=wb.worksheets.add(name); s.get_range_by_indexes(0,0,len(rows)+1,len(headers)).values=[headers]+rows
    s.get_range_by_indexes(0,0,1,len(headers)).format={'fill':'#17364B','font':{'bold':True,'color':'#FFFFFF'},'row_height':25}
    s.freeze_panes.freeze_rows(1)
    for i,w in enumerate(widths):s.get_range_by_indexes(0,i,len(rows)+1,1).format.column_width=w
    return s

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--source',type=Path,default=ROOT.parent/'AC Quiz(1).xlsx');ap.add_argument('--data',type=Path,default=ROOT/'outputs_tu');ap.add_argument('--out',type=Path,default=ROOT.parent/'AC Quiz - TU Stage1.xlsx');args=ap.parse_args()
    wb=SpreadsheetFile.import_xlsx(Blob.load(str(args.source)))
    data=read_rows(args.data/'TU.csv'); labels={'-1':'Negative','0':'Neutral','1':'Positive','2':'Mixed','9':'Unclear'}
    headers=['TI_row_id','sentiment_c','sentiment_revised','sentiment_source','annotation_scope','date','platform','model_mention','TI_issue_tags','legacy_relevance','legacy_evidence_type','safety_topic','cluster_id','headline','content','url','fingerprint']
    rows=[[int(r['id']),int(r['original_sentiment']),labels[r['sentiment']],r['sentiment_source'],r['annotation_scope'],r['date'],r['platform'],r['model'],r['tags'],r['legacy_relevance'],r['legacy_evidence_type'],r['safety'],int(r['cluster']),r['headline'],r['content'],r['url'],r['fingerprint']] for r in data]
    sheet(wb,'TU',headers,rows,[12,15,18,34,32,13,22,20,40,23,24,13,12,55,75,45,45])
    for name,filename in [('Aspect_observations','aspect_observations.csv'),('Issue_evidence','issue_evidence.csv')]:
        rr=read_rows(args.data/filename);keys=list(rr[0]);rows=[[int(r[k]) if k=='post_id' else r[k] for k in keys] for r in rr];sheet(wb,name,keys,rows,[12 if k=='post_id' else 50 if k in ('span','fingerprint') else 25 for k in keys])
    m=json.loads((args.data/'comparison.json').read_text());ss=sheet(wb,'TU_summary',['指标 / label','TI 帖数','TU 帖数','备注'],[[labels[k],m['ti_distribution'].get(k,0),m['all_distribution'].get(k,0),'Mixed/Unclear 是新标签' if k in ('2','9') else '不同口径，非准确率'] for k in labels]+[['总量',1000,1000,'同一数据集'],['可确定标签',None,m['reviewed_determinate'],'不含 Unclear'],['新增上下文节选判断',None,488,'非 API，非独立全文金标准'],['独立保留 TI 问题编码帖',99,99,'不依赖 TU 情感筛选'],['属性观察数',None,m['aspect_observations'],'定向样本，不可外推']],[34,15,15,62])
    print(wb.inspect({'kind':'sheet','include':'id,name'}).ndjson)
    SpreadsheetFile.export_xlsx(wb).save(str(args.out)); print('Workbook saved:',args.out)
if __name__=='__main__':main()
