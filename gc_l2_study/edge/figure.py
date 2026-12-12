from summarize import read, sizes
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt

plt.rcParams.update({'font.family':'Noto Sans CJK JP','font.size':11,'axes.unicode_minus':False})
data = {(int(r['images']),r['job'],r['policy']): r for r in read('summary.csv')}
navy='#123450'
colors=['#65788b','#4383a9','#218578','#da641e']
policies=['height_shared','edge_shared','height_gc','edge_gc']
labels=['段数順\nGCなし','依存辺優先\nGCなし','段数順\nGCあり','依存辺優先\nGCあり']
fig=plt.figure(figsize=(13.4,8.5),facecolor='white')
g=fig.add_gridspec(2,3,left=.07,right=.965,bottom=.118,top=.80,hspace=.77,wspace=.29)
fig.text(.04,.93,'依存辺の直後に後続処理を置くと、L2での再利用は増えるか',size=21,color=navy,weight='bold')
fig.text(.04,.875,'前処理とテンプレート照合を含む29タスク   /   128 × 128 画素の合成画像 1,024 枚   /   H100 PCIe   /   GCは58・56 SMに固定',color='#405973',size=12)
def style(ax):
    ax.spines[:].set_visible(False)
    ax.set_axisbelow(True)
    ax.grid(axis='y',color='#dfe6ee')
    ax.tick_params(length=0,pad=6,colors=navy)
for j,(metric,title,limit,digits) in enumerate([('l2_pct','L2ヒット率（%）',85,2),
        ('dram_read_MB','DRAM読み出し量（MB）',1580,0),('median_ms','DAGの実行時間（ms）',1.12,3)]):
    ax=fig.add_subplot(g[0,j])
    style(ax)
    vals=[float(data[1024,'pipeline',p][metric]) for p in policies]
    bars=ax.bar(labels,vals,color=colors,width=.67)
    ax.bar_label(bars,labels=[f'{v:,.{digits}f}' for v in vals],padding=4,color=navy)
    ax.tick_params(axis='x',labelsize=10)
    ax.set_ylim(0,limit)
    ax.set_title(title,pad=9,loc='left',color=navy,weight='bold')
ax=fig.add_subplot(g[1,:])
style(ax)
for offset,(job,name,colour) in enumerate([('pipeline','前処理＋照合',colors[3]),('filter','前処理のみ',colors[2]),('order','順序のみの依存（対照）',colors[0])]):
    def time(n,p): return float(data[n,job,p+'_gc']['median_ms'])
    values=[100*(1-time(n,'edge')/time(n,'height')) for n in sizes]
    xs=[i+.24*(offset-1) for i in range(len(sizes))]
    bars=ax.bar(xs,values,width=.225,color=colour,label=name)
    ax.bar_label(bars,labels=[f'{v:+.2f}%' for v in values],color=navy,padding=3,fontsize=10)
ax.set_title('GC配分を固定した場合の、段数順に対する依存辺優先の時間短縮率',loc='left',color=navy,pad=8,weight='bold')
ax.set_xticks(range(4),[f'{n:,} 枚' for n in sizes])
ax.set_ylim(-5.2,33)
ax.axhline(0,color='#aebcc6',lw=1)
ax.legend(loc='upper right',ncol=3,frameon=False,fontsize=11)
fig.text(.045,.033,'時間は101回の中央値。カウンタはNsight ComputeでDAG全体を別に計測。画像枚数は割当てに使用していない。',color='#405973',size=10)
fig.savefig('comparison.png',dpi=150)
