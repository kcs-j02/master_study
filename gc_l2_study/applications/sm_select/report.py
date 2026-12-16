"""Regenerate the comparison report from the two disjoint sets of measurements."""
from pathlib import Path
import csv,json,statistics as st
import typst
from cases import ct,others,split
from analyze import read

here=Path(__file__).resolve().parent
names={'off':'GCなし','fair':'個別・均等','half':'共有・半分','merge':'共有・合算','split':'個別・半分',
       'depth':'共有・依存段数','reserve':'共有・本数補正'}
models=dict(zip(ct+others,['Whisper','OPUS-MT','SmolLM2','Marian 512','Marian 1024','GGML 小','GGML 大']))
def f(x):return f'{float(x):.2f}'.replace('-','−')
def pt(x):return ('+' if float(x)>0 else '')+f(x)
def pct(x):return f(x)+'%'
def count(r,key):return r[key]+' / '+r['n']
def lookup(stage):
    return {(r['job'],r['policy']):r for r in read(stage+'/results.csv')}
def agg(stage):
    return {(r['subset'],r['base'],r['method']):r for r in read(stage+'/aggregate.csv')}

a,b=lookup('screen'),lookup('confirm')
ar,br=agg('screen'),agg('confirm')
rank=read('screen/ranking.csv')
winner=Path('winner.txt').read_text().strip()
assert rank[0]['method']==winner=='half'
assert not {tuple(split(j)) for j,_ in a} & {tuple(split(j)) for j,_ in b}
def geo(results,m,key):
    return st.geometric_mean(float(r[key]) for (j,k),r in results.items() if k==m and j[:2] in ct)
def metrics(r):return [pt(r['delta_pt']),pct(r['dram_saving']),pct(r['gpu_saving'])]
data={k:[] for k in ['rank','bar','width','model','sensitivity','life','example','extra','apps','plans']}
for i,r in enumerate(rank):
    m=r['method']
    pos=str(i+1) if r['eligible']=='1' else '外'
    data['rank'].append([pos,names[m]]+metrics(r)+[r['triple'],r['margin']])
    plans=[]
    for n in range(2,6):
        sm={x['sm'] for (j,k),x in a.items() if k==m and len(split(j))==n}
        assert len(sm)==1
        plans.append(sm.pop())
    data['plans'].append([names[m]]+plans)
    subset=[p for p in read('screen/pairs.csv') if p['method']==m]
    counts=[sum(all(float(x[key])>0 and float(x[key])>=v for key in ['delta_pt','dram_saving','gpu_saving']) for x in subset) for v in [0,.5,1,2]]
    data['sensitivity'].append([names[m]]+[str(x) for x in counts])
for m in ['off','fair','merge','half']:
    data['bar'].append([names[m],f(geo(a,m,'gpu_us'))])
for n in [2,3,4,5,0]:
    k='CT2_'+str(n) if n else 'CT2'
    r=br[k,'off',winner]
    data['width'].append([str(n)+'本' if n else '全体',r['n']]+metrics(r)+[r['triple'],r['margin'],pct(br[k,'fair',winner]['gpu_saving'])])
for tag,name in models.items():
    r=br[tag,'off',winner]
    data['apps'].append([name]+metrics(r)+[r['faster'],r['triple'],r['margin']])
    if tag in ct:
        data['model'].append([name]+[pct(geo_) for geo_ in [r['base_l2'],r['l2']]]+
            [f(st.geometric_mean(float(x['gpu_us']) for (j,k),x in b.items() if j[:2]==tag and k==m)) for m in ['off','fair',winner]])
for n in ['1','100']:
    k='life'+n
    data['life'].append([n+'回']+[f(geo(b,m,k+'_us')) for m in ('off','fair',winner)]+
                        [pct(br['CT2',m,winner][k+'_saving']) for m in ['off','fair']])
for j in ['wh_z40','wh_z41','wh_z42','wh_z43']:
    row=[b[j,'off']['rows']]
    for k in ['l2_pct','dram_MB','gpu_us']:
        row.append(' → '.join(f(b[j,m][k]) for m in ['off',winner]))
    data['example'].append(row)
for label,k,base in [('main','CT2','off'),('old','CT2','fair'),('wide','CT2_45','off'),('all','all','off')]:
    r=br[k,base,winner]
    data[label]=dict(before=pct(r['base_l2']),after=pct(r['l2']),delta=pt(r['delta_pt']),dram=pct(r['dram_saving']),
                     time=pct(r['gpu_saving']),wins=count(r,'faster'),both=count(r,'both'),triple=count(r,'triple'),
                     margin=count(r,'margin'),n=r['n'])
try:
    pdf,warnings=typst.compile_with_warnings(here/'report.typ',sys_inputs={'tables':json.dumps(data,ensure_ascii=False)},timestamp=1797033600)
except typst.TypstError as exc:
    print(exc.diagnostic);raise
for w in warnings:print(w)
(here.parents[2]/'paper'/'gc_sm_selection.pdf').write_bytes(pdf)
