"""Compose editable pages using geometry from Studio 1.5's evidence slide."""
from collections import Counter
from io import BytesIO
import json
from pathlib import Path
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE
from pptx.util import Inches,Pt
from pptx.dml.color import RGBColor
CHOICES={"volume":"平台声量","aspects":"复核方面","daily":"按日发帖","sentiment":"已复核整体情感"}
def render(result,selection,period):
    if not selection or len(selection)>6 or set(selection)-CHOICES.keys():raise ValueError("请选择 1 至 6 张报告页")
    boxes=json.loads(Path(__file__).with_name("evidence_layout.json").read_text())
    prs=Presentation();prs.slide_width=Inches(13.333);prs.slide_height=Inches(7.5)
    for key in selection:
        rows=result['rows'];approved=[r for r in rows if r['model']=='人工裁决']
        freq=Counter()
        if key=='volume':freq.update(r['platform'] for r in rows)
        if key=='daily':freq.update(r['date'] for r in rows)
        if key=='aspects':freq.update(result['aspects'])
        if key=='sentiment':freq.update(r['sentiment'] for r in approved)
        slide=prs.slides.add_slide(prs.slide_layouts[6])
        def text(slot,value,size):
            frame=slide.shapes.add_textbox(*boxes[str(slot)]).text_frame
            frame.word_wrap=True;frame.text=str(value)
            for p in frame.paragraphs:p.font.size=Pt(size);p.font.color.rgb=RGBColor.from_string("173B39")
        text(2,"CONSUMER INTELLIGENCE STUDIO",10);text(3,CHOICES[key],26)
        text(4,f"{period}    去重原帖 {len(rows)} 篇    已人工裁决 {len(approved)} 篇",14)
        text(5,CHOICES[key],13);text(9,"原帖证据",14)
        if freq:
            values=sorted(freq.items()) if key=='daily' else freq.most_common(12)
            cd=CategoryChartData();cd.categories=[str(x) for x,_ in values];cd.add_series("篇数",[n for _,n in values])
            chart=slide.shapes.add_chart(XL_CHART_TYPE.LINE_MARKERS if key=='daily' else XL_CHART_TYPE.COLUMN_CLUSTERED,*boxes['6'],cd).chart
            chart.has_legend=False
        else:text(6,"当前口径下暂无有效数据",17)
        candidates=approved if key in ('aspects','sentiment') else rows
        if key=='aspects':candidates=[r for r in candidates if r['evidence']]
        for j,r in enumerate(candidates[:3]):
            text(10+2*j,f"{r['platform']} · {r['id']}",10)
            text(11+2*j,(r['evidence'][0][2] if r['evidence'] else r['text'])[:75],11)
        text(17,"报告口径："+result['policy']+"。方面及情感统计仅纳入人工裁决。",10)
    out=BytesIO();prs.save(out);return out.getvalue()
