"""Regenerate the Japanese report from the verified observations."""
import json, statistics as st
from pathlib import Path
import typst
from summarize import read,tags,variants
here=Path(__file__).resolve().parent
def f(x,n=2):return f'{float(x):.{n}f}'.replace('-','−')
def pct(x):return f(x)+'%'
def delta(x):return ('+' if float(x)>0 else '')+f(x)
def gain(rows,a,b):return pct(100*(1-st.geometric_mean(float(r[a])/float(r[b]) for r in rows)))
names=['Whisper','OPUS-MT','SmolLM2','Marian 512','Marian 1024','GGML 小','GGML 大','全設定']
res={(r['job'],r['policy']):r for r in read('results.csv')}
agg={(r['group'],r['subset'],r['base'],r['test']):r for r in read('aggregate.csv')}
life=read('lifetime.csv')
data={k:[] for k in ['ct','example','stages','detail','settings','cost']}
def metrics(r):
    return [delta(r['delta_pt']),pct(r['dram_saving_pct']),pct(r['gpu_saving_pct']),r['triple']+' / '+r['n']]
for group in ['A-H','I-P','A-P']:
    r=agg[group,'CT2','old','new']
    data['ct'].append([group,f(r['base_l2'])+'%',f(r['test_l2'])+'%']+metrics(r))
for v,label in zip(variants,['GCなし','旧方式','担当変更＋旧式','新方式']):
    r=res['wh_b',v]
    data['example'].append([label,['全て','192','64','64'][len(data['example'])],r['sm'] if v!='off' else '—',pct(r['l2_pct']),f(r['MB']),f(r['gpu_us'])])
for b,t,label in [('off','old','GCなし → 旧方式'),('old','binding','旧方式 → 担当変更'),('binding','new','担当変更 → 新方式'),('old','new','旧方式 → 新方式'),('off','new','GCなし → 新方式')]:
    r=agg['A-P','CT2',b,t]
    data['stages'].append([label,r['changed']]+metrics(r))
for s in 'abcdefghijklmnop':
    j='wh_'+s
    g=[r for r in read('pairs.csv') if r['job'][-1]==s and r['job'][:2] in tags[:3] and r['base']=='old' and r['test']=='new']
    assert len(g)==3
    a,b=res[j,'old'],res[j,'new']
    data['detail'].append([s.upper(),a['rows'],b['sm'],delta(st.mean(float(r['delta_pt']) for r in g))]+[pct(r['saving_pct']) for r in g])
for name,t in zip(names,tags+['all']):
    r=agg['A-P',t,'old','new']
    q=agg['A-P',t,'off','new']
    data['settings'].append([name]+metrics(r)+[delta(q['delta_pt']),pct(q['gpu_saving_pct'])])
for n in ['1','100']:
    part=[r for r in life if r['repeats']==n]
    data['cost'].append([n+'回']+[f(st.geometric_mean(float(r[k]) for r in part)) for k in ['off','old','new']]+[gain(part,'new','old'),gain(part,'new','off')])
assert data['ct'][-1][-2]=='4.19%' and data['ct'][-1][-1]=='28 / 48'
try:
    pdf,warnings=typst.compile_with_warnings(here/'report.typ',sys_inputs={'tables':json.dumps(data,ensure_ascii=False)},timestamp=1797033600)
except typst.TypstError as exc:
    print(exc.diagnostic);raise
for warning in warnings:print(warning)
(here.parents[2]/'paper'/'gc_cache_wave.pdf').write_bytes(pdf)
