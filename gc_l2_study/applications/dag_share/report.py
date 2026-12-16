import json,statistics as st
from pathlib import Path
import typst
from summarize import read,ct,others
here=Path(__file__).resolve().parent
def f(x):return f'{float(x):.2f}'.replace('-','−')
def pct(x):return f(x)+'%'
def change(r):return [('+' if float(r['delta_pt'])>0 else '')+f(r['delta_pt']),pct(r['dram_saving'])]
agg={(r['subset'],r['method']):r for r in read('aggregate.csv') if r['base']=='off'}
res={(r['job'],r['policy']):r for r in read('results.csv')}
r=agg['CT2','first']
assert r['n']=='90' and pct(r['gpu_saving'])=='2.60%' and r['triple']=='48'
data=dict(before=pct(r['base_l2']),after=pct(r['l2']),matched=pct(agg['matched','first']['gpu_saving']))
data.update({key:[] for key in ['width','bars','order','examples','settings','host']})
for i in [2,3,4,5,0]:
    a=agg['CT2_'+str(i) if i else 'CT2','first']
    data['width'].append([str(i)+'本' if i else '全体',a['n']]+change(a)+[pct(a['gpu_saving']),a['faster'],a['triple']])
for m,label in [('off','GCなし'),('dag','最後が通常側'),('first','先頭が通常側')]:
    data['bars'].append([label,f(res['wh_a',m]['gpu_us'])])
for g,title in [('normal','元順'),('reverse','逆順'),('CT2','全体')]:
    for m,label in [('first','先頭'),('dag','最後')]:
        a=agg[g,m]
        data['order'].append([title+'・'+label,a['n']]+change(a)+[pct(a['gpu_saving']),a['triple']+' / '+a['n']])
for j,label in [('b','192＋64'),('br','64＋192'),('g','224＋32'),('gr','32＋224')]:
    x,y=(res['wh_'+j,m] for m in ('off','first'))
    data['examples'].append([label]+[f(x[k])+' → '+f(y[k]) for k in ['l2_pct','dram_MB','gpu_us']]+[pct(100*(1-float(y['gpu_us'])/float(x['gpu_us'])))])
for t,label in zip(ct+others,['Whisper','OPUS-MT','SmolLM2','Marian 512','Marian 1024','GGML 小','GGML 大']):
    a=agg[t,'first']
    data['settings'].append([label,a['n']]+change(a)+[a['faster'],a['triple'],pct(a['gpu_saving'])])
for n in ['1','100']:
    vals=[st.geometric_mean(float(row['life'+n+'_us']) for (j,m),row in res.items() if m==p and j[:2] in ct) for p in ['off','first']]
    data['host'].append([n+'回']+[f(x) for x in vals]+[pct(r['life'+n+'_saving'])])
try:
    pdf,warnings=typst.compile_with_warnings(here/'report.typ',sys_inputs={'tables':json.dumps(data,ensure_ascii=False)},timestamp=1797033600)
except typst.TypstError as e:
    print(e.diagnostic);raise
for warning in warnings:print(warning)
(here.parents[2]/'paper'/'gc_dag_share.pdf').write_bytes(pdf)
