"""Plot completion times measured from a common start. These are not kernel durations."""
import csv
from statistics import median
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

with open('branches_16384.csv') as f:
    rows = list(csv.DictReader(f))
assert len(rows) == 404
plt.rcParams.update({'font.family':'Noto Sans CJK JP', 'font.size':11})
fig, ax = plt.subplots(figsize=(11,4.65))
fig.subplots_adjust(left=.215, right=.935, top=.73, bottom=.24)
navy, teal, orange = '#163754', '#117878', '#d55b13'
fig.text(.035,.90,'DAGの完了時刻を決めたのはテンプレート照合', color=navy, size=19, weight='bold')
fig.text(.035,.814,'H100 PCIe   /   16,384 画素 × 2,048 枚   /   共通の開始イベントから各処理の完了までの中央値（101回）',color=navy)
for name,y in [('equal',3),('depth',1)]:
    group = [r for r in rows if r['plan']==name]
    assert sorted(int(r['trial']) for r in group)==list(range(101))
    assert all(float(r['stats_end_ms']) < float(r['dot_end_ms']) <= float(r['ms']) for r in group)
    dot,stats,total,solo = [median(float(r[k])*1000 for r in group)
                           for k in ['dot_end_ms','stats_end_ms','ms','dot_only_ms']]
    print(name,'dot, stats, total, dot only (us)',dot,stats,total,solo)
    ax.barh(y,dot,height=.54,color=orange)
    ax.barh(y-0.7,stats,height=.54,color=teal)
    ax.barh(y-0.7,dot-stats,left=stats,height=.54,color='#ebeff3')
    ax.text(dot-18,y,f'{dot:,.1f} µs',va='center',ha='right',color='white',weight='bold')
    ax.text(stats-12,y-.7,f'{stats:.1f} µs',va='center',ha='right',color='white',weight='bold')
    ax.text((stats+dot)/2,y-.7,'照合の完了待ち',va='center',ha='center',color=navy)
    ax.vlines(total,y-1.02,y+.32,color=navy,lw=1.2)
    ax.text(total+10,y-.35,f'全体\n{total:,.1f} µs',va='center',color=navy,size=10)
ax.set_xlim(0,1190)
ax.set_xticks(range(0,1101,200))
ax.set_yticks([3,2.3,1,.3],['均等配分　照合 56 SM','統計量 58 SM','段数比例　照合 32 SM','統計量 82 SM'])
ax.set_xlabel('DAG開始からの経過時間（µs）',color=navy)
ax.tick_params(length=0,pad=8,colors=navy)
ax.grid(axis='x',color='#dbe1e9')
ax.set_axisbelow(True)
ax.spines[:].set_visible(False)
fig.text(.035,.047,'縦線は合流後の正規化まで含む完了時刻。各バーにはカーネル起動までの時間も含む。',color=navy,size=10)
fig.savefig('branch_timing.png',dpi=155)
