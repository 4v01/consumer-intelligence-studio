"""Full-snapshot chart registry. No extrapolation or fabricated labels."""
from pathlib import Path
import json
from collections import Counter
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from scipy.interpolate import PchipInterpolator
from scipy.stats import chi2_contingency
from PIL import Image, ImageChops
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.decomposition import NMF
from consumer_intelligence.core import post_text
from consumer_intelligence.segmentation import segment_texts
from consumer_intelligence.workbench import load
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'case/report'; AS=OUT/'charts'; AS.mkdir(parents=True,exist_ok=True)
plt.rcParams.update({'font.family':'Noto Sans CJK SC','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'axes.unicode_minus':False,'figure.facecolor':'white','axes.facecolor':'white','axes.labelcolor':'#62626B','xtick.color':'#62626B','ytick.color':'#62626B'})
from matplotlib import font_manager
import subprocess
font_path=subprocess.check_output(['fc-match','-f','%{file}','Noto Sans CJK SC'],text=True).strip() if __import__('shutil').which('fc-match') else ''
if font_path: font_manager.fontManager.addfont(font_path); plt.rcParams['font.family']=font_manager.FontProperties(fname=font_path).get_name()
BLUE='#0066CC'; COLORS=['#B64C3D','#8392A3','#287A59','#9A681D','#B9BBC4']; L=['负面','中性','正面','混合','不明确']; keys=['-1','0','1','2','9']; data,_=load(ROOT); p=pd.DataFrame(data['posts']); p['id']=p.id.astype(int); i=pd.DataFrame(data['issues']); a=pd.DataFrame(data['aspects']); i=i.merge(p[['id','date','platform']],left_on='post_id',right_on='id'); a=a.merge(p[['id','date','platform']],left_on='post_id',right_on='id'); top=i.topic.value_counts(); days=sorted(p.date.unique()); heat=pd.crosstab(i.topic,i.date).reindex(index=top.index[:6],columns=days,fill_value=0); manifest=[]
def save(id,title,group,method,fig,*,detail=None):
 fig.savefig(AS/f'{id}.png',dpi=170,bbox_inches='tight',pad_inches=.12);plt.close(fig)
 if id=='surface':
  im=Image.open(AS/f'{id}.png').convert('RGB'); box=ImageChops.difference(im,Image.new('RGB',im.size,'white')).getbbox()
  if box: im.crop((max(0,box[0]-10),max(0,box[1]-10),min(im.width,box[2]+10),min(im.height,box[3]+10))).save(AS/f'{id}.png')
 manifest.append(dict(id=id,title=title,group=group,method=method,file=f'charts/{id}.png',scope='full_snapshot',detail=detail))
def figax(): return plt.subplots(figsize=(5.6,2.8),layout='constrained')
def bars(id,title,group,series,method,horizontal=True):
 f,ax=figax(); s=series.iloc[::-1] if horizontal else series; (ax.barh if horizontal else ax.bar)(s.index,s.values,color=BLUE); ax.grid(axis='x' if horizontal else 'y',alpha=.15); ax.bar_label(ax.containers[0],fontsize=9); ax.margins(x=.12,y=.16); save(id,title,group,method,f)
def matrix(id,title,group,m,method):
 f,ax=figax(); im=ax.imshow(m.values,cmap='Blues',aspect='auto'); ax.set_xticks(range(len(m.columns)),m.columns,rotation=25,ha='right');ax.set_yticks(range(len(m.index)),m.index);mx=max(1,m.values.max());
 for y,x in np.ndindex(m.shape): ax.text(x,y,str(m.iloc[y,x]),ha='center',va='center',fontsize=8,color='white' if m.iloc[y,x]>.65*mx else '#1d1d1f')
 save(id,title,group,method,f)
# Smooth surface; categorical y interpolation is illustrative only.
z=heat.values.astype(float); xx=np.linspace(0,len(days)-1,90); yy=np.linspace(0,len(heat)-1,100); zz=PchipInterpolator(np.arange(len(heat)),PchipInterpolator(np.arange(len(days)),z,axis=1)(xx),axis=0)(yy); X,Y=np.meshgrid(xx,yy); f=plt.figure(figsize=(7.1,3.2)); ax=f.add_subplot(111,projection='3d');ax.plot_surface(X,Y,zz,cmap='Blues',edgecolor='none',antialiased=True,alpha=.93); y0,x0=np.indices(z.shape);ax.scatter(x0,y0,z,color='#163a55',s=8,depthshade=False);ax.set_xticks(range(len(days)),[v[5:] for v in days]);ax.set_yticks(range(len(heat)),['Touch','Camera','Price','Delivery','Upgrade','System']);ax.set_zticks([0,10,20]);ax.view_init(23,-22);ax.set_box_aspect((1.05,3.5,.70));ax.tick_params(labelsize=8,pad=0);f.subplots_adjust(left=0,right=1,bottom=0,top=1);save('surface','Top 6 × 日期 · 平滑曲面','趋势与时序','PCHIP 双轴插值；主题为离散类别，曲面仅作视觉插值，非预测；点为原始观测。',f)
bars('rank','问题声量排名','规模与构成',top.head(8),'Post × Topic 去重计数')
bars('platform','平台 Buzz Top 8','规模与构成',p.platform.value_counts().head(8),'原始帖子计数')
bars('daily','每日 Buzz','趋势与时序',p.date.value_counts().sort_index().rename(index=lambda x:x[5:]),'每日原始帖子数',False)
f,ax=figax(); s=p.date.value_counts().sort_index();ax.plot([x[5:] for x in s.index],s.values,marker='o',color=BLUE);ax.fill_between([x[5:] for x in s.index],s.values,alpha=.12,color=BLUE);save('line','每日声量折线','趋势与时序','三日实际观测，无预测',f)
matrix('heat','主题 × 日期热力图','交叉与关联',heat.rename(columns=lambda x:x[5:]),'问题单元频数')
matrix('transition','TI/TU 迁移矩阵','交叉与关联',pd.crosstab(p.original_sentiment,p.revised_sentiment).reindex(index=keys[:3],columns=keys,fill_value=0).rename(index=dict(zip(keys,L)),columns=dict(zip(keys,L))),'同一帖子配对标签计数')
matrix('channel_topic','平台 × 主题','交叉与关联',pd.crosstab(i.platform,i.topic).reindex(index=p.platform.value_counts().head(6).index,columns=top.index[:6],fill_value=0),'平台 Top 6 与问题 Top 6')
co=pd.crosstab(i.post_id,i.topic).clip(upper=1);matrix('cooccur','问题共现矩阵','交叉与关联',(co.T@co).loc[top.index[:6],top.index[:6]],'同帖多主题共现次数')
f,ax=figax(); s=a.polarity.value_counts().reindex(['Negative','Positive','Neutral'],fill_value=0);ax.pie(s,labels=['负面','正面','中性'],autopct='%1.0f%%',colors=[COLORS[0],COLORS[2],COLORS[1]],wedgeprops={'width':.48,'edgecolor':'white'});save('absa','ABSA 属性极性环图','规模与构成','定向属性观察，非全量抽样',f)
f,ax=figax();s=top; x=np.arange(len(s));ax.bar(x,s.values,color=BLUE);ax.set_xticks(x,s.index,rotation=45,ha='right',fontsize=8);ax2=ax.twinx();ax2.plot(x,s.cumsum()/s.sum()*100,color='#B64C3D',marker='o');ax2.set_ylim(0,105);ax2.set_ylabel('累计 %');save('pareto','问题 Pareto','规模与构成','按问题单元累计贡献，非独立用户',f)
f,ax=figax();s=i.groupby('topic').agg(buzz=('post_id','size'),direct=('direct_evidence_types',lambda x:sum('亲述' in v for v in x)));s=s.loc[top.index[:8]];ax.scatter(s.buzz,s.direct/s.buzz*100,c=BLUE);[ax.annotate(t[:2],(r.buzz,r.direct/r.buzz*100),xytext=(4,3),textcoords='offset points',fontsize=8) for t,r in s.iterrows()];ax.set(xlabel='问题单元',ylabel='亲述线索 %',ylim=(-4,105));save('scatter','声量 × 亲述线索','证据与分布','亲述证据占比不是故障率',f)
f,ax=figax();ax.pie([i.has_span.sum(),len(i)-i.has_span.sum()],labels=['有原文片段','历史编码'],autopct='%1.0f%%',colors=[BLUE,'#D8DCE2']);save('evidence','问题证据饼图','证据与分布','原文片段覆盖，不代表事实核验',f)
f,ax=figax(); lengths=p.content.fillna('').str.len();ax.hist(lengths,bins=25,color=BLUE);ax.set(xlabel='正文字符数',ylabel='帖子数');save('hist','文本长度直方图','证据与分布','原始正文字数分布',f)
f,ax=figax(); plat=p.platform.value_counts().head(5).index;ax.boxplot([lengths[p.platform==t] for t in plat],tick_labels=plat,showfliers=False);ax.tick_params(axis='x',rotation=20);ax.set_ylabel('正文字符数（隐藏离群点）');save('box','平台文本长度箱线图','证据与分布','Top 5 平台，四分位数与须线',f)
f,ax=figax(); c=pd.crosstab(p.platform,p.revised_sentiment).reindex(index=plat,columns=keys,fill_value=0);c.div(c.sum(axis=1),axis=0).plot.barh(stacked=True,color=COLORS,ax=ax,legend=False);ax.set_xlim(0,1);ax.legend(L,ncol=5,loc='lower center',bbox_to_anchor=(.5,1),fontsize=8);save('platform_sent','平台情感结构','规模与构成','平台内归一化，保留不明确标签',f)
f,ax=figax(); c=pd.DataFrame([p.original_sentiment.value_counts(),p.revised_sentiment.value_counts()],index=['TI','TU']).reindex(columns=keys,fill_value=0).fillna(0);c.div(c.sum(axis=1),axis=0).plot.barh(stacked=True,color=COLORS,ax=ax,legend=False);ax.set_xlim(0,1);ax.legend(L,ncol=5,loc='lower center',bbox_to_anchor=(.5,1),fontsize=8);save('sentiment','TI/TU 情感对照','规模与构成','同一批原帖的两个标签版本',f)
f,ax=figax(); c=pd.crosstab(a.aspect,a.polarity).reindex(index=a.aspect.value_counts().head(6).index,columns=['Negative','Neutral','Positive'],fill_value=0);c.iloc[::-1].plot.barh(stacked=True,color=COLORS[:3],ax=ax,legend=False);ax.legend(L[:3],ncol=3,loc='lower center',bbox_to_anchor=(.5,1),fontsize=8);save('aspect_stack','属性 × 极性堆叠图','规模与构成','定向属性观察计数',f)
f,ax=figax(); c=pd.crosstab(p[p.platform.isin(plat)].platform,p[p.platform.isin(plat)].revised_sentiment).reindex(index=plat,columns=keys,fill_value=0); chi,_,_,expected=chi2_contingency(c);res=(c.values-expected)/np.sqrt(expected);lim=max(abs(res.min()),abs(res.max()));ax.imshow(res,cmap='RdBu_r',vmin=-lim,vmax=lim,aspect='auto');ax.set_xticks(range(5),L);ax.set_yticks(range(len(plat)),plat)
for yy0,xx0 in np.ndindex(res.shape):ax.text(xx0,yy0,f'{res[yy0,xx0]:.1f}',ha='center',va='center',fontsize=8,color='white' if abs(res[yy0,xx0])>.65*lim else '#1d1d1f')
save('residual','平台 × 情感 Pearson 残差','交叉与关联','观察值与独立性期望值的标准化差；定向语料不可外推总体',f,detail={'chi_square_descriptive':float(chi),'cramers_v':float(np.sqrt(chi/(c.values.sum()*min(c.shape[0]-1,c.shape[1]-1))))})
# exploratory models, fitted to full corpus, not a supervised benchmark
text = [post_text(row.headline, row.content) for row in p.itertuples()]
segments, coordinates, variance = segment_texts(text)
if segments['k'] is None:
    raise ValueError('Case text cannot support the segmentation chart')
labels = segments.pop('labels')
included = [label for label in labels if label is not None]
sil = segments['silhouette']
f, ax = figax()
ax.scatter(coordinates[:, 0], coordinates[:, 1], c=included, cmap='tab10', s=7, alpha=.65)
ax.set(xlabel='LSA 1', ylabel='LSA 2')
save('cluster', 'LSA + KMeans 文本簇', '机器学习探索',
     f"比较 K=2–8，选中 K={segments['k']}，语料内轮廓系数 {sil:.3f}。按全文相似度分组。",
     f, detail=segments)
f, ax = figax()
ax.plot(np.arange(1, len(variance) + 1), np.cumsum(variance), color=BLUE)
ax.set(xlabel='LSA 维数', ylabel='累计解释方差比')
save('svd', 'LSA 累计解释方差', '机器学习探索', 'TruncatedSVD，语料内描述', f)
X = TfidfVectorizer(analyzer='char', ngram_range=(2, 3), min_df=2,
                    max_features=12000).fit_transform(text)
nm=NMF(n_components=6,init='nndsvda',random_state=42,max_iter=300); W=nm.fit_transform(X);f,ax=figax();s=pd.Series(W.argmax(axis=1)).value_counts().sort_index();ax.bar([f'T{x+1}' for x in s.index],s.values,color=BLUE);ax.set_ylabel('主因子帖子数');save('nmf','NMF 潜在主题规模','机器学习探索','最大载荷因子分配；未人工命名，不等同问题分类',f,detail={'reconstruction_error':float(nm.reconstruction_err_)})
(OUT/'catalog.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2));print('Charts:',len(manifest),'silhouette',sil)

# Manifest ties cache assets to the exact source snapshot.
import hashlib
from consumer_intelligence.exchange import client_snapshot
chart_files=[OUT/"catalog.json",*sorted(AS.glob("*.png"))]
(OUT/"chart_manifest.json").write_text(json.dumps({"snapshot":client_snapshot(data)["snapshot_sha256"],"files":{p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in chart_files}},indent=2))
