import csv
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

with open('summary.csv') as f:
    rows=list(csv.DictReader(f))
plt.rcParams.update({'font.family':'Noto Sans CJK JP','font.size':11,'axes.unicode_minus':False})
ink='#122d48'
colors=['#60768c','#dc631d','#157a77','#705b9e']
methods=['shared','equal','depth','reverse']
labels=['GCなし','56 / 58','32 / 82','82 / 32']
focus={r['plan']:r for r in rows if r['pixels']=='16384'}
fig=plt.figure(figsize=(13,8.3),facecolor='white')
grid=fig.add_gridspec(2,3,height_ratios=[1,1.1],left=.075,right=.97,bottom=.135,top=.81,
                      wspace=.29,hspace=.7)
fig.text(.045,.932,'GCによるSM配分とL2キャッシュの再利用',weight='bold',fontsize=21,color=ink)
fig.text(.045,.88,'画像の正規化相互相関   /   H100 PCIe   /   16,384 画素 × 2,048 枚   /   SM数はテンプレート照合側と統計量計算側の順',color='#405973',fontsize=12)
def style(ax):
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0,colors=ink,pad=6)
    ax.set_axisbelow(True)
    ax.grid(axis='y',color='#dfe6ee')
for c,(field,title,limit,digits) in enumerate([('l2_pct','L2ヒット率（%）',100,2),('dram_read_MB','DRAM読み出し量（MB）',2600,0),('median_ms','DAG実行時間（ms）',1.5,3)]):
    ax=fig.add_subplot(grid[0,c])
    style(ax)
    vals=[float(focus[m][field]) for m in methods]
    bars=ax.bar(labels,vals,color=colors,width=.66)
    ax.bar_label(bars,labels=[f'{v:,.{digits}f}' for v in vals],padding=3,color=ink,fontsize=11)
    ax.set_ylim(0,limit)
    ax.set_title(title,loc='left',color=ink,fontsize=13,pad=8,weight='bold')
    ax.tick_params(axis='x',labelsize=10)
ax=fig.add_subplot(grid[1,:])
style(ax)
ax.axhline(1,color=colors[0],linestyle='--',linewidth=1.6,label='GCなし')
for i in [1,2,3]:
    sub=[r for r in rows if r['plan']==methods[i]]
    sizes=[int(r['pixels']) for r in sub]
    ratios=[float(g['median_ms'])/float(r['median_ms']) for g,r in zip(
        (a for a in rows if a['plan']=='shared'),sub)]
    ax.plot(sizes,ratios,marker='o',markersize=6,color=colors[i],linewidth=2,label=labels[i])
ax.set_xticks(sizes,[f'{n:,}' for n in sizes],fontsize=10)
ax.set_xlim(2100,67700)
ax.set_ylim(.3,1.57)
ax.set_yticks([.4,.6,.8,1,1.2,1.4])
ax.set_title('GCなしを基準にした速度比（倍）     1.0を上回ると高速化',loc='left',color=ink,fontsize=13,weight='bold',pad=10)
ax.set_xlabel('画像1枚あたりの画素数',color=ink,labelpad=6)
ax.legend(frameon=False,loc='lower right',ncol=4,fontsize=10)
fig.text(.045,.028,'上段のカウンタはNsight ComputeのDAG全体の計測値。時間はプロファイラを外して101回測定した中央値。入力は合成画像。',color='#405973',fontsize=10)
fig.savefig('gc_l2.png',dpi=155)
