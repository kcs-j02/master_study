"""Build the Japanese report from the checked per-condition measurements."""
from pathlib import Path
import json
import statistics as st
import typst
from summarize import read,ct,others,methods
from cases import sets
here=Path(__file__).resolve().parent

def f(x):return f'{float(x):.2f}'.replace('-','−')
def pct(x):return f(x)+'%'
def pt(x):return ('+' if float(x)>0 else '')+f(x)
def count(r,k):return r[k]+' / '+r['n']
def geo(js,m,k):return st.geometric_mean(float(res[j,m][k]) for j in js)

res={(r['job'],r['policy']):r for r in read('results.csv')}
agg={(r['subset'],r['base'],r['method']):r for r in read('aggregate.csv')}
def stat(g,a='off',b='pool'):return agg[g,a,b]
ctjobs=[j for j,m in res if j[:2] in ct and m=='pool']
c=stat('CT2')
assert len(ctjobs)==84 and c['faster']=='84' and pct(c['gpu_saving'])=='7.53%'
data=dict(l2before=pct(c['base_l2']),l2after=pct(c['l2']),delta=pt(c['delta_pt']),
          triple=c['triple'],both=c['both'],margin=c['margin'],dram=pct(c['dram_saving']))
labels=['GCなし','前回・個別GC','採用・共有GC']
data['bars']=[[label,f(geo(ctjobs,m,'gpu_us'))] for label,m in zip(labels,methods)]
data['width']=[]
data['host']=[]
data['metrics']=[]
for n in [2,3,4,5,0]:
    key='CT2_'+str(n) if n else 'CT2'
    title=str(n)+'本' if n else '計'
    r=stat(key)
    q=stat(key,'first')
    data['width'].append([title,r['n'],pct(stat(key,'off','first')['gpu_saving']),pct(r['gpu_saving']),
                          pct(q['gpu_saving']),count(q,'faster') if n!=2 else '同一'])
    data['metrics'].append([title,pct(r['base_l2']),pct(r['l2']),pt(r['delta_pt']),
                            pct(r['dram_saving']),pct(r['gpu_saving']),count(r,'triple')])
for n in (1,100):
    k='life'+str(n)
    data['host'].append([str(n)+'回']+[f(geo(ctjobs,m,k+'_us')) for m in methods]+[pct(c[k+'_saving']),pct(stat('CT2','first')[k+'_saving'])])
data['settings']=[]
for tag,name in zip(ct+others+['common7','all'],['Whisper','OPUS-MT','SmolLM2','Marian 512','Marian 1024','GGML 小','GGML 大','共通分割','全条件']):
    r=stat(tag)
    data['settings'].append([name,r['n'],pt(r['delta_pt']),pct(r['dram_saving']),count(r,'faster'),
                             pct(stat(tag,'first')['gpu_saving']),pct(r['gpu_saving'])])
data['layouts']=[]
for n in range(2,6):
    a,b=[k for k,v in sets.items() if len(v)==n]
    data['layouts'].append([str(n)+'本']+[' / '.join(map(str,sets[k])) for k in (a,b)]+[str(2*n)])
data['positions']=[]
for s,label in [('CT2_first','最大の処理が通常側'),('CT2_aux','最大の処理がGC側')]:
    a=stat(s)
    data['positions'].append([label,a['n'],pt(a['delta_pt']),pct(a['dram_saving']),pct(a['gpu_saving']),count(a,'triple')])
r=stat('CT2_changed','first')
data.update(diff=pt(r['delta_pt']),diffread=pct(r['dram_saving']),diffcount=count(r,'triple'))
data['lifetime']=[pct(c['life'+str(n)+'_saving']) for n in (1,100)]
try:
    pdf,warnings=typst.compile_with_warnings(here/'report.typ',sys_inputs={'tables':json.dumps(data,ensure_ascii=False)},timestamp=1797033600)
except typst.TypstError as e:
    print(e.diagnostic);raise
for w in warnings:print(w)
(here.parents[2]/'paper'/'gc_shared_sm.pdf').write_bytes(pdf)
