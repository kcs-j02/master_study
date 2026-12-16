"""Build the comparison with gc_applications_report.pdf from verified rerun data."""
from pathlib import Path
import json
import statistics as st
import typst
from summarize import read,methods,names,tags,parts
here=Path(__file__).resolve().parent
titles=dict(zip(tags,['Whisper / CT2','OPUS-MT / CT2','SmolLM2 / CT2','Marian 512','Marian 1024','GGML 小','GGML 大']))
a={(r['subset'],r['base'],r['test']):r for r in read('aggregate.csv')}
p={(r['job'],r['base'],r['test']):r for r in read('pairs.csv')}
results={(r['job'],r['method']):r for r in read('results.csv')}
follow=read('repeat_h/results.csv')
def f(x,n=2):return f'{float(x):.{n}f}'.replace('-','−')
def pct(x):return f(x)+'%'
def delta(x):
    if abs(float(x))<.005:return '≈0.00'
    return ('+' if float(x)>0 else '')+f(x)
def get(tag,base='grcuda',method='half'):return a[tag,base,method]
def pair(j,base='grcuda',method='half'):return p[j,base,method]
def duo(r,key,n=2):return f(r['base_'+key],n)+' → '+f(r['test_'+key],n)
def detail(r):return [duo(r,'l2'),duo(r,'MB'),duo(r,'ms',4),pct(r['saving'])]
def cnt(r,key):return r[key]+'/'+r['n']
def compare(r):return [delta(r['delta_pt']),pct(r['dram_saving']),pct(r['saving'])]
assert len(results)==896 and len(follow)==35 and len(a)==144
assert pct(get('CT2')['saving'])=='6.13%' and get('CT2')['triple']=='15'
data={k:[] for k in ['summary','bars','H','follow','matrix','ct2','former','matched','details','layout','other','counts','ctmetrics']}
for t in tags:
    r=get(t)
    data['summary'].append([titles[t]]+compare(r)+[cnt(r,'faster'),cnt(r,'triple'),cnt(r,'margin')])
    h=pair(t+'_h')
    data['H'].append([titles[t]]+detail(h)+[h['paired_counter_improvements']+'/3'])
    sub=[x for x in follow if x['job']==t+'_h']
    assert len(sub)==5
    med=lambda k:st.median(float(x[k]) for x in sub)
    data['follow'].append([titles[t],delta(med('delta_pt')),pct(med('dram_saving')),pct(med('saving'))]+[str(sum(int(x[k]) for x in sub))+'/5' for k in ('triple','margin')])
    data['matched'].append([titles[t]]+[pct(get(t,x,y)['saving']) for x,y in [('grcuda','half'),('off','proposed'),('proposed','half'),('batch','half')]])
    data['counts'].append([titles[t],cnt(r,'both'),cnt(r,'triple'),cnt(r,'consistent'),cnt(r,'margin')])
    if t in tags[:3]:
        data['ctmetrics'].append([titles[t]]+detail(r))
for m in methods[:-1]:
    r=get('CT2',m)
    data['matrix'].append([names[m]]+[f(get(t,m)['saving'],1) for t in tags]+[f(r['saving'],1)])
    data['ct2'].append([names[m],f(r['base_ms'],4)]+compare(r)+[cnt(r,'faster'),cnt(r,'triple')])
for m in ['serial','batch','grcuda','proposed','half']:
    ms=get('CT2',m)['base_ms'] if m!='half' else get('CT2')['test_ms']
    data['bars'].append([names[m],f(ms,4)])
for t in tags:
    sub=[]
    for s in parts:
        r=pair(t+'_'+s)
        sub.append([s.upper()]+detail(r)+[r['paired_counter_improvements']+'/3',r['wins']])
    data['details'].append(dict(title=titles[t],rows=sub,marks=[i+1 for i,s in enumerate(parts) if pair(t+'_'+s)['margin']=='1']))
for s in parts:
    r=pair('wh_'+s)
    data['layout'].append([s.upper(),r['rows']]+[f(pair(t+'_'+s)['saving'],1) for t in tags])
for key in ('all','CT2'):
    r=get(key)
    data[key]=dict(before=pct(r['base_l2']),after=pct(r['test_l2']),faster=cnt(r,'faster'),
                   triple=cnt(r,'triple'),margin=cnt(r,'margin'),consistent=cnt(r,'consistent'),
                   delta=delta(r['delta_pt']),dram=pct(r['dram_saving']),time=pct(r['saving']))
multi=next(r for r in read('by_width.csv') if r['subset']=='CT2' and r['auxiliary']=='2-4')
data['multi']=dict(faster=cnt(multi,'faster'),triple=cnt(multi,'triple'),delta=delta(multi['delta_pt']),
                   dram=pct(multi['dram_saving']),time=pct(multi['saving']))
try:
    pdf,warnings=typst.compile_with_warnings(here/'report.typ',sys_inputs={'tables':json.dumps(data,ensure_ascii=False)},timestamp=1797033600)
except typst.TypstError as exc:
    print(exc.diagnostic);raise
for w in warnings:print(w)
(here.parents[2]/'paper'/'gc_half_applications.pdf').write_bytes(pdf)
