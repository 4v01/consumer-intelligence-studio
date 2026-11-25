"""Scope-aware one-page evidence report used by the native export endpoint."""
from collections import Counter
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from consumer_intelligence.diagnostics import diagnostics


def build_evidence_deck(posts, issues, target, basis, review_count=0):
    prs=Presentation();prs.slide_width=Inches(13.333);prs.slide_height=Inches(7.5)
    slide=prs.slides.add_slide(prs.slide_layouts[6])
    def text(x,y,w,h,value,size=13,color='1D1D1F',bold=False):
        shape=slide.shapes.add_textbox(Inches(x),Inches(y),Inches(w),Inches(h))
        tf=shape.text_frame;tf.word_wrap=True
        for j,line in enumerate(str(value).split('\n')):
            p=tf.paragraphs[0] if j==0 else tf.add_paragraph();p.text=line
            p.font.name='Noto Sans CJK SC';p.font.size=Pt(size);p.font.bold=bold;p.font.color.rgb=RGBColor.from_string(color)
        return shape
    d=diagnostics(posts,basis);n=d['paired_n'];tn=sum(str(p.get('sentiment_c'))=='-1' for p in posts);un=sum(str(p.get('revised_sentiment'))=='-1' for p in posts)
    text(.4,.25,12,.35,'CONSUMER INTELLIGENCE  /  配对验证与证据',12,'0071E3',True)
    text(.4,.7,12.5,.6,f'TI 负面 {tn} 帖中，{d["mcnemar"]["left_negative"]} 帖在 TU 中改为其他标签',26,bold=True)
    text(.4,1.36,12,.55,f'当前范围 {len(posts):,} 帖    TI 负面 {tn}    TU 负面 {un}    已应用人工修订 {review_count} 条',16)
    text(.4,2.05,7.5,.4,'01  TI 与 TU 的标签迁移',18,bold=True)
    keys=['-1','0','1','2','9'];labels=['负面','中性','正面','混合','不明']
    data=CategoryChartData();data.categories=labels[:3]
    transitions={(x['ti'],x['tu']):x['n'] for x in d['transitions']}
    for k,label in zip(keys,labels):data.add_series('TU '+label,[transitions.get((a,k),0) for a in keys[:3]])
    if n:
        chart=slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_STACKED,Inches(.4),Inches(2.52),Inches(7.6),Inches(2.7),data).chart
        chart.has_legend=True;chart.legend.position=XL_LEGEND_POSITION.BOTTOM;chart.legend.font.size=Pt(10)
        chart.category_axis.tick_labels.font.size=Pt(11);chart.value_axis.tick_labels.font.size=Pt(10)
        for series,color in zip(chart.series,['D16665','8194B9','3F9C8C','C19454','B3AEC9']):
            series.format.fill.solid();series.format.fill.fore_color.rgb=RGBColor.from_string(color)
    else:text(.5,3,7,1,'当前范围没有有效配对记录',18)
    text(.4,5.35,7.5,.4,'02  需要核验的主题',18,bold=True)
    rows=Counter(i['topic'] for i in issues).most_common(3)
    text(.4,5.85,7.5,.9,'\n'.join(f'{t}：{count} 个问题单元，其中 {sum(i["topic"]==t and bool(i.get("has_span")) for i in issues)} 个附原文片段' for t,count in rows) or '当前范围无问题编码',13)
    text(8.4,2.05,4.5,.4,'03  原帖证据',18,bold=True)
    evidence=[]
    for topic,_ in rows:
        candidates=[(issue['post_id'],topic,observation['span'])
                    for issue in issues if issue['topic']==topic
                    for observation in issue.get('observations',[]) if observation.get('span')]
        if candidates:evidence.append(candidates[0])
    for j,(pid,topic,span) in enumerate(evidence[:3]):
        text(8.4,2.6+j*1.15,4.45,.3,f'#{pid}  {topic}',12,'0071E3',True)
        text(8.4,2.94+j*1.15,4.45,.75,str(span)[:65],12)
    if not evidence:text(8.4,2.6,4.4,1,'当前范围没有原文证据片段。需补充复核后再形成问题结论。',14)
    delta=d['mcnemar']['negative_rate_delta']
    text(8.4,6.1,4.4,.7,('负面率变化 '+f'{delta*100:+.1f} pp' if delta is not None else '无配对样本')+'\n标签变化不能证明准确率提高',12,'6E6E73')
    text(.4,7.02,12.5,.3,'口径：同帖配对。问题按帖 × 主题计数。引文为节选，原文见对应 ID。当前负面口径：'+('TI 原始' if basis=='sentiment_c' else 'TU 含人工复核' if review_count else 'TU 历史复验'),10,'6E6E73')
    slide.notes_slide.notes_text_frame.text='Exact source post IDs are printed beside each excerpt. '+d['note']
    target.parent.mkdir(parents=True,exist_ok=True);prs.save(target)
    return dict(output=str(target),posts=len(posts),native_charts=int(bool(n)),image_charts=0,basis=basis,template='evidence')
