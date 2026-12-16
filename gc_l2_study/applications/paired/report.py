"""Build the Japanese report from the matched pairs."""
import os,json,statistics as st
from pathlib import Path
from summarize import read,tags
import typst
here=Path(__file__).resolve().parent
os.chdir(here)
names=['Whisper','OPUS-MT','SmolLM2','Marian 512','Marian 1024','GGML 小','GGML 大','CT2 計','全設定']
name=dict(zip(tags+['CT2','all'],names))
pairs={(r['job'],r['scheduler']):r for r in read('pairs.csv')}
a={(r['scheduler'],r['subset']):r for r in read('aggregate.csv')}
assert len(pairs)==84 and len(a)==18
def f(x,n=2):return f'{float(x):.{n}f}'.replace('-','−')
def ms(x):return f(x,4)
def pct(x):return f(x)+'%'
def pair(r,suffix,digits=2):return f(r['off_'+suffix],digits)+' → '+f(r['gc_'+suffix],digits)
data={k:[] for k in 'summary detail short matrix controls cap plans all cross'.split()}
data["bars"]=[]
for t in tags+['CT2','all']:
    r=a['existing',t]; c=a['cap2',t]
    def count(x,key='saving'):return x[key+'_wins']+' / '+x['n']
    data['summary'].append([name[t],count(r),r['three']+' / '+r['n']]+[pct(r[k]) for k in ('saving','life1_saving','life100_saving')])
    data['controls'].append([name[t]]+[pct(r[k]) for k in ('saving','equal_saving','no_l2_saving')]+[r['no_l2_saving_wins']+' / '+r['no_l2_saving_ties']+' / '+str(int(r['n'])-int(r['no_l2_saving_wins'])-int(r['no_l2_saving_ties']))])
    data['cap'].append([name[t],count(c),pct(c['saving']),pct(c['life100_saving']),pct(c['equal_saving'])])
    if t in ('all','CT2'):continue
    b=pairs[t+'_b','existing']
    data['detail'].append([name[t],b['sm'],pair(b,'l2'),pair(b,'MB'),pair(b,'ms',4),pct(b['saving'])])
    if t in tags[:3]:
        data['bars'].append([name[t],ms(b['off_ms']),ms(b['gc_ms'])])
        data['short'].append([name[t],pair(b,'life1',1),pair(b,'life100',1),b['wins']+' / 101'])
for part in 'abcdefgh':
    group=[pairs[t+'_'+part,'existing'] for t in tags]
    data['matrix'].append([part.upper(),group[0]['rows']]+[f(r['saving'],1) for r in group])
    data['plans'].append([part.upper(),group[0]['rows'],group[0]['sm'],group[2]['sm']]+[f(r['median_delta_us']) for r in group[:3]])
    for nm,r in zip(names,group[:3]):
        data['all'].append([nm+' '+part.upper(),r['sm'],pair(r,'l2'),pair(r,'MB'),pair(r,'ms',4),pct(r['saving'])])
for t in ['CT2']:
    r=a['existing',t]
    data[t]={k:pct(r[k]) for k in ('saving','life1_saving','life100_saving','equal_saving','no_l2_saving')}
    data[t]['three']=r['three']
    data[t]['wins']=r['saving_wins']
assert data['CT2']['wins']=='18' and data['CT2']['saving']=='4.93%'
assert all(pairs[t+'_b','existing']['sm']=='32' for t in tags[:3])
try:pdf,warnings=typst.compile_with_warnings(here/'report.typ',sys_inputs={'tables':json.dumps(data,ensure_ascii=False)},timestamp=1797033600)
except typst.TypstError as exc:
    print(exc.diagnostic);raise
for w in warnings:print(w)
(here.parents[2]/'paper'/'gc_scheduler_paired.pdf').write_bytes(pdf)
