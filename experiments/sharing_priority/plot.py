"""Plot paired differences between B-first and A-first for both GC settings."""
from pathlib import Path
import csv
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

out=Path(sys.argv[1])
with (out/'interaction.csv').open() as f:
    info={r['app']:r for r in csv.DictReader(f)}
with (out/'summary.csv').open() as f:
    selected={r['app'] for r in csv.DictReader(f) if int(r['prior_benefit'])}
apps=['Google','BerkStan','atmosmodd','thermal2','tmt_sym','G3_circuit','parabolic_fem']
assert selected==set(apps)
plt.rcParams.update({'font.family':'Noto Sans CJK JP','font.size':13,'svg.hashsalt':'gc-order'})
fig,ax=plt.subplots(figsize=(13,4.5))
x=np.arange(len(apps))
for offset,key,name,color,hatch in [
    (-.185,'normal','通常Stream 2本','#647785','//'),
    (.185,'gc','通常Stream＋GC 48 SM','#c65d21','..')]:
    v=np.array([float(info[a][f'b_minus_a_{key}_ms']) for a in apps])*1000
    bars=ax.bar(x+offset,v,.37,color=color,hatch=hatch,label=name,edgecolor='black',linewidth=.4,zorder=2)
    ax.bar_label(bars,labels=[f'{value:+.1f}' if abs(value)>=.05 else '0.0' for value in v],
                 fontsize=11,padding=3,color='#183044',weight='bold' if key=='gc' else 'normal')
ax.axhline(0,color='#183044',lw=1)
ax.set_ylim(-320,340)
ax.set_ylabel('B先の時間 − A先の時間（μs）')
ax.set_xticks(x,['web-Google','web-BerkStan',*apps[2:]])
ax.grid(axis='y',color='#d9d9d9',linewidth=.7)
ax.set_axisbelow(True)
ax.legend(ncol=2,loc='lower center',bbox_to_anchor=(.5,1),frameon=False)
fig.subplots_adjust(left=.09,right=.99,top=.83,bottom=.12)
fig.savefig(sys.argv[2],metadata={'Date':None})
