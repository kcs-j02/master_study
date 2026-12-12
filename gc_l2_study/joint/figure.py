from summarize import read
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

data={(r['job'],r['policy']):r for r in read('summary.csv')}
plt.rcParams.update({'font.family':'Noto Sans CJK JP','font.size':11,'axes.unicode_minus':False})
ink='#16354c'
colors=['#537897','#d86421']
fig=plt.figure(figsize=(13,7.65),facecolor='white')
fig.text(.051,.926,'同じタスク配置でGCだけを切り替えた結果',size=20,color=ink,weight='bold')
fig.text(.051,.865,'NVIDIA H100 PCIe   /   Kodak 24枚   /   5ストリーム   /   GC使用時は24 SMを4組指定し、残り18 SMを5組目に割当て',color=ink,fontsize=12)
g=fig.add_gridspec(2,3,left=.074,right=.96,top=.758,bottom=.125,hspace=.69,wspace=.37)
def style(ax):
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0,pad=6,colors=ink)
    ax.grid(axis='y',color='#dae1e9')
    ax.set_axisbelow(True)
jobs=['conv','dct','gaussian']
names=['分離畳み込み','8×8 DCT','再帰ガウシアン']
for j,job in enumerate(jobs):
    ax=fig.add_subplot(g[0,j]);style(ax)
    vals=[float(data[job,k+'5']['median_ms']) for k in ('shared','joint')]
    bars=ax.bar(['GCなし','GCあり'],vals,color=colors,width=.59)
    ax.bar_label(bars,labels=[f'{v:.4f}' for v in vals],padding=3,color=ink)
    ax.set_ylim(0,max(vals)*1.24)
    ax.set_title(names[j]+'（ms）',color=ink,loc='left',weight='bold',pad=10,fontsize=13)
ax=fig.add_subplot(g[1,:2]);style(ax)
for i,k in enumerate(('shared5','joint5')):
    vals=[float(data[job,k]['l2_pct']) for job in jobs]
    bars=ax.bar(np.arange(3)+.33*(i-.5),vals,width=.32,color=colors[i],label=['GCなし','GCあり'][i])
    ax.bar_label(bars,labels=[f'{v:.2f}' for v in vals],padding=3,color=ink)
ax.set_xticks(range(3),names)
ax.set_ylim(0,106)
ax.set_title('L2ヒット率（%）',color=ink,weight='bold',pad=10,fontsize=13,loc='left')
ax.legend(loc='upper left',bbox_to_anchor=(.45,1.24),ncol=2,frameon=False)
ax=fig.add_subplot(g[1,2]);style(ax)
for i,k in enumerate(('shared','joint')):
    t=[float(data['gaussian',k+str(j)]['median_ms']) for j in range(2,6)]
    ax.plot(range(2,6),t,'o-',color=colors[i],linewidth=2,markersize=6-i*2)
ax.set_xticks(range(2,6),[f'{i}本' for i in range(2,6)])
ax.set_title('再帰ガウシアンの時間（ms）',color=ink,weight='bold',pad=10,fontsize=13,loc='left')
fig.text(.05,.037,'実行時間は101回、L2ヒット率は3回の中央値。右下は各ストリーム数で配置を再探索し、同じ配置でGCの有無を比較した。',color=ink,size=10)
fig.savefig('comparison.png',dpi=150)
