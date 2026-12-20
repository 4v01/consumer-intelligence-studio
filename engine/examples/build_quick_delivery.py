"""Fresh-data dashboard & optional editable single-slide report, no model artifacts."""
import argparse,json
from pathlib import Path
from collections import Counter
from consumer_intelligence.quick_delivery import raw_snapshot
from consumer_intelligence.exchange import analyze_request
ROOT=Path(__file__).resolve().parents[1]; WEB=ROOT/'examples/web'


def render_quick(data, workspace=None):
    """Inline scripts and a small explicit view model, keeping data separate."""
    quick = WEB / "quick"
    tokens = json.loads((WEB / "tokens.json").read_text(encoding="utf8"))
    css = (
        ":root{"
        + "".join(
            f"--{k}:{v}{'px' if k == 'radius' else ''};" for k, v in tokens.items()
        )
        + "}"
    )
    css += (WEB / "theme.css").read_text(encoding="utf8")
    css += (quick / "dashboard.css").read_text(encoding="utf8")
    scripts = "\n".join(
        (quick / name).read_text(encoding="utf8")
        for name in ("analysis-contract.js", "review.js", "dashboard.js")
    )
    sid, run, manual = map(int, workspace) if workspace else (0, 0, 0)
    endpoint = "/api/analyze"
    if workspace:
        endpoint += f"?id={sid}&run={run}&v={manual}"
    if manual:
        label, basis, source = "复核", "人工复核", f"批次 {sid} · 人工复核 #{manual}"
        note = "人工复核结果 · 排除项不计入分母"
    elif run:
        label, basis, source = "回传", "GPT 回传", f"批次 {sid} · GPT 回传 #{run}"
        note = "GPT 回传结果 · 三分类 · 未运行问题编码"
    else:
        label, basis, source = "原始", "原始", "当前导入的原始文件"
        note = "仅使用源文件 sentiment_c · 未运行模型或问题编码"
    view = dict(label=label, basis=basis, endpoint=endpoint, note=note)
    payload = (
        json.dumps(data, ensure_ascii=False)
        .replace("<", "\\u003c")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )
    return (
        (quick / "dashboard.html")
        .read_text(encoding="utf8")
        .replace("__THEME__", css)
        .replace("__SOURCE__", source)
        .replace("__LABEL__", label)
        .replace("__NOTE__", note)
        .replace(
            "__JS__",
            "const quickView = "
            + json.dumps(view, ensure_ascii=False)
            + ";\n"
            + scripts,
        )
        .replace("__DATA__", payload)
    )


def build_deck(data, target, post_ids=None, review_run=None, manual=0):
    """Generic raw-only report. Native editable charts; no cached case conclusions."""
    from pptx import Presentation
    from pptx.util import Inches,Pt
    from pptx.dml.color import RGBColor
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.enum.chart import XL_CHART_TYPE,XL_LEGEND_POSITION,XL_DATA_LABEL_POSITION
    from pptx.chart.data import CategoryChartData
    from pptx.enum.text import PP_ALIGN,MSO_ANCHOR
    p=Presentation();p.slide_width=Inches(13.333333);p.slide_height=Inches(7.5);s=p.slides.add_slide(p.slide_layouts[6]);s.background.fill.solid();s.background.fill.fore_color.rgb=RGBColor.from_string('F5F5F7')
    posts=[r for r in data['posts'] if post_ids is None or int(r['id']) in post_ids];n=len(posts);c=Counter(r['sentiment_c'] for r in posts);dates=Counter(r['date'] for r in posts);platforms=Counter(r['platform'] for r in posts);colors=['B64C3D','8392A3','287A59']
    def label(t,x,y,w,h,size=12,color='1D1D1F',bold=False):
        tb=s.shapes.add_textbox(Inches(x),Inches(y),Inches(w),Inches(h));tf=tb.text_frame;tf.margin_left=tf.margin_right=tf.margin_top=tf.margin_bottom=0;tf.word_wrap=True;para=tf.paragraphs[0];r=para.add_run();r.text=str(t);r.font.name='Microsoft YaHei';r.font.size=Pt(size);r.font.bold=bold;r.font.color.rgb=RGBColor.from_string(color);return tb
    def panel(x,y,w,h):
        z=s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE,Inches(x),Inches(y),Inches(w),Inches(h));z.fill.solid();z.fill.fore_color.rgb=RGBColor(255,255,255);z.line.fill.background();z.adjustments[0]=.07
    def chart(x,y,w,h,ctype,cats,series,cols,legend=False):
        if not cats or not any(any(v for v in vs) for _,vs in series):label('当前范围无数据',x+.12,y+.4,w-.24,.4,13,'62626B');return
        d=CategoryChartData();d.categories=cats
        for name,vs in series:d.add_series(name,vs)
        ch=s.shapes.add_chart(ctype,Inches(x),Inches(y),Inches(w),Inches(h),d).chart;ch.has_legend=legend
        if legend:ch.legend.position=XL_LEGEND_POSITION.BOTTOM;ch.legend.font.size=Pt(9);ch.legend.include_in_layout=False
        for j,ser in enumerate(ch.series):
            ser.format.fill.solid();ser.format.fill.fore_color.rgb=RGBColor.from_string(cols[j%len(cols)]);ser.format.line.fill.background()
            if ctype==XL_CHART_TYPE.DOUGHNUT:
                for k,point in enumerate(ser.points):point.format.fill.solid();point.format.fill.fore_color.rgb=RGBColor.from_string(cols[k%len(cols)])
        if ctype==XL_CHART_TYPE.DOUGHNUT:
            ch.plots[0].has_data_labels=True;dl=ch.plots[0].data_labels;dl.show_percentage=True;dl.show_value=False;dl.font.size=Pt(11)
        else:
            ch.category_axis.tick_labels.font.size=Pt(9);ch.value_axis.tick_labels.font.size=Pt(9);ch.value_axis.minimum_scale=0;ch.value_axis.has_major_gridlines=True
    daylist=sorted(dates);dr=(daylist[0]+' – '+daylist[-1]) if daylist else '无日期'
    label('CONSUMER INTELLIGENCE / QUICK DELIVERY',.35,.17,9,.2,10,'62626B',True);label('复核情感与渠道声量概览' if manual else '回传情感与渠道声量概览' if review_run else '原始情感与渠道声量概览',.35,.48,12.5,.5,25,bold=True);label((f'人工复核 #{manual} · 排除项不计入分母 · ' if manual else f'GPT 回传 #{review_run} · 三分类 · ' if review_run else '直接使用 sentiment_c；未运行语义校正或事件识别。')+dr,.35,.98,12.4,.24,11,'62626B')
    for j,(name,value,sub) in enumerate([('总 Buzz',n,'有效帖子'),('负面',c[-1],f'{100*c[-1]/n:.1f}%' if n else '—'),('中性',c[0],f'{100*c[0]/n:.1f}%' if n else '—'),('正面',c[1],f'{100*c[1]/n:.1f}%' if n else '—')]):
        x=.35+3.17*j;panel(x,1.38,3.05,.93);label(name,x+.16,1.49,2.7,.18,10,'62626B');label(value,x+.16,1.69,2.7,.33,24,colors[j-1] if j else '1D1D1F',True);label(sub,x+.16,2.05,2.7,.16,9,'62626B')
    for x,w,title in [(.35,3.72,'01  情感构成'),(4.20,4.12,'02  渠道与情感'),(8.45,4.53,'03  日期声量')]:panel(x,2.48,w,4.17);label(title,x+.15,2.66,w-.3,.28,14,bold=True)
    chart(.48,3.02,3.46,2.92,XL_CHART_TYPE.DOUGHNUT,['负面','中性','正面'],[('情感',[c[k] for k in (-1,0,1)])],colors,True)
    pnames=[t for t,_ in platforms.most_common(6)];pc=Counter((r['platform'],r['sentiment_c']) for r in posts)
    chart(4.33,3.03,3.86,3.43,XL_CHART_TYPE.BAR_STACKED,pnames,[(lab,[pc[t,k] for t in pnames]) for k,lab in [(-1,'负面'),(0,'中性'),(1,'正面')]],colors,True)
    shown=daylist[-14:];chart(8.58,3.03,4.27,3.28,XL_CHART_TYPE.COLUMN_CLUSTERED,shown,[('Buzz',[dates[d] for d in shown])],['0066CC']);label('最近最多 14 个观测日期',8.6,6.35,4.05,.17,9,'62626B')
    label(('仅为复核标签与帖子计数，' if manual else '仅为回传标签与帖子计数，' if review_run else '仅为原始标签与帖子计数，')+'不代表真实产品故障率、用户比例或市场总体。',.35,6.87,12.5,.23,11,'1D1D1F',True);label('Source: '+data.get('source_file','input')+(f' · Human review #{manual}' if manual else ' · GPT review' if review_run else ' · Raw-only')+' / sentiment_c · 未生成 TU 标签。',.35,7.20,12.6,.14,8,'62626B')
    target=Path(target);target.parent.mkdir(parents=True,exist_ok=True);p.save(target)


def main():
    p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('--sheet',default='0');p.add_argument('--mapping',type=Path);p.add_argument('--out',type=Path,default=ROOT.parent/'delivery/Quick_Delivery.html');p.add_argument('--deck',type=Path);p.add_argument('--request',type=Path);p.add_argument('--response',type=Path);a=p.parse_args()
    d=raw_snapshot(a.source,sheet=int(a.sheet) if a.sheet.isdigit() else a.sheet,mapping=json.loads(a.mapping.read_text(encoding='utf8')) if a.mapping else None)
    if a.request:
        if not a.response:p.error('--response required with --request')
        result=analyze_request(d,json.loads(a.request.read_text(encoding='utf8')));a.response.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
        if a.deck:build_deck(d,a.deck,set(result['post_ids']))
        return
    a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(render_quick(d),encoding='utf8');print(a.out)
    if a.deck:build_deck(d,a.deck);print(a.deck)
if __name__=='__main__':main()
