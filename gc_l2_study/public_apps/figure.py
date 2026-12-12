"""Re-create the two controlled comparisons from measured times and raw counters."""
from summarize import read, POLICIES, JOBS
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

data={(r['job'],r['policy']):r for r in read('summary.csv')}
labels=['分離畳み込み','8×8 DCT','再帰ガウシアン','HSOpticalFlow']
colors=['#8393a6','#437ead','#138576','#de641e']
navy='#11304d'
plt.rcParams.update({'font.family':'Noto Sans CJK JP','axes.unicode_minus':False,'font.size':11})
fig=plt.figure(figsize=(14.7,8.6),facecolor='white')
fig.text(.043,.924,'公開CUDAアプリケーションでの依存辺優先とGCの効果',size=21,color=navy,weight='bold')
fig.text(.043,.868,'NVIDIA H100 PCIe    /    Kodak 24枚の一括処理（左3件）と付属フレーム1組（右端）    /    GCは58・56 SMに固定',size=12,color='#475f75')
g=fig.add_gridspec(2,4,left=.062,right=.968,bottom=.119,top=.737,hspace=.63,wspace=.32)
def style(ax):
    ax.set_axisbelow(True)
    ax.spines[:].set_visible(False)
    ax.grid(axis='y',color='#dae2e9',lw=.8)
    ax.tick_params(colors=navy,length=0,pad=6)
leg=[Patch(facecolor=c,label=label) for c,label in zip(colors,('段数順・GCなし','依存辺優先・GCなし','段数順・GCあり','依存辺優先・GCあり'))]
fig.legend(handles=leg,loc='upper center',bbox_to_anchor=(.5,.835),ncol=4,frameon=False,fontsize=11)
for col,(job,name) in enumerate(zip(JOBS,labels)):
    ax=fig.add_subplot(g[0,col])
    style(ax)
    v=[float(data[job,p]['median_ms']) for p in POLICIES[1:]]
    bars=ax.bar(range(4),v,width=.74,color=colors)
    ax.bar_label(bars,labels=[f'{t:.3f}' for t in v],fontsize=10,padding=4,color=navy)
    ax.set_xticks([.5,2.5],['GCなし','GCあり'])
    ax.set_ylim(0,max(v)*1.24)
    ax.set_title(name+'（ms）',pad=10,color=navy,fontsize=13,weight='bold')
for j,(title,field) in enumerate([('GC配分を固定したときのL2ヒット率（%）','l2_pct'),
                                    ('GC配分を固定したときのDRAM読み出し量（MB）','dram_read_MB')]):
    ax=fig.add_subplot(g[1,j*2:j*2+2]);style(ax)
    high=0
    for p,dx,c in zip(POLICIES[3:],[-.18,.18],colors[2:]):
        v=[float(data[job,p][field]) for job in JOBS]
        high=max(high,max(v))
        bars=ax.bar([i+dx for i in range(4)],v,color=c,width=.34)
        ax.bar_label(bars,labels=[f'{y:.1f}' if y>=1 else f'{y:.3f}' for y in v],fontsize=10,color=navy,padding=3)
    ax.set_xticks(range(4),labels,fontsize=10)
    ax.set_ylim(0,high*1.19)
    ax.set_title(title,pad=10,loc='left',fontsize=13,weight='bold',color=navy)
fig.text(.043,.035,'時間はCUDAイベントで各101回測った中央値。L2ヒット率はNsight Computeのセクタヒット数とミス数から算出。各処理の時間軸は異なる。',color='#475f75',size=10.5)
fig.savefig('comparison.png',dpi=155)
