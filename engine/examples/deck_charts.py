"""Render report chart assets from the frozen analysis contract, not hand-entered values."""
from pathlib import Path
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize
from matplotlib.cm import ScalarMappable
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'outputs_tu11'; OUT.mkdir(exist_ok=True)
d=json.loads((ROOT/'outputs_tu10/deck_data.json').read_text())
plt.rcParams.update({'font.family':['DejaVu Sans'],'font.size':10,'axes.unicode_minus':False})
fig=plt.figure(figsize=(6.7,3.2),dpi=220); ax=fig.add_subplot(111,projection='3d'); z=np.array(list(d['heatmap'].values())); y,x=np.indices(z.shape); norm=Normalize(0,max(1,z.max())); cmap=plt.colormaps['Blues']; ax.bar3d(x.ravel()-.32,y.ravel()-.32,np.zeros(z.size),.64,.64,z.ravel(),color=cmap(.22+.72*norm(z.ravel())),shade=True,edgecolor='white',linewidth=.25); ax.set_xticks(range(3),[v[5:] for v in d['dates']]); ax.set_yticks(range(6),['Touch','Camera','Price','Delivery','Upgrade','System']); ax.set_zlabel('Posts × topic'); ax.set_zticks([0,5,10,15,20]); ax.view_init(elev=27,azim=-56); ax.set_box_aspect((1.0,1.65,.85)); ax.tick_params(labelsize=8,pad=0); fig.subplots_adjust(left=.02,right=.98,bottom=.02,top=.98); fig.savefig(OUT/'heat3d.png',bbox_inches='tight',pad_inches=.04,facecolor='white'); plt.close(fig)
