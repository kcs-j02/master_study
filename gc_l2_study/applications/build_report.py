"""Render a reproducible Japanese supplement from checked measurements."""
from pathlib import Path
import json, os, statistics as st
import typst
from summary import apps, parts, names
from report import read
here=Path(__file__).resolve().parent
os.chdir(here)
S={(r['job'],r['method']):r for r in read('results.csv')}
E={r['job']:r for r in read('effects.csv')}
A={(r['tag'],r['method']):r for r in read('aggregate.csv')}
assert len(S)==784 and len(E)==56 and len(A)==98
assert all(r['ncu']=='3' for r in E.values())
def num(x,n=2):return f'{float(x):.{n}f}'.replace('-','−')
def pct(x):return num(x)+'%'
def pair(r,k,n=2):
    return ' → '.join(num(r[p+'_'+k],n) for p in ['off','gc'])
def vals(tag):
    return [E[tag+'_'+f] for f in parts]
def count(rows,fn):return str(sum(fn(r) for r in rows))+'/8'
def over(r):
    return [pair(r,'l2'),pair(r,'MB'),pair(r,'ms',4),pct(r['gc_saving'])]
def at(tag,k):return pct(A[tag,k]['geometric_saving'])
data={}
control={r['job']:r for r in read('controls.csv')}
assert set(control)==set(E)
data['control']=[]
for t in apps:
    sub=[control[t+'_'+f] for f in parts]
    c=control[t+'_c']
    def gain(k):return pct(100*(1-st.geometric_mean(float(r['gc_ms'])/float(r[k+'_ms']) for r in sub)))
    data['control'].append([names[t]]+[num(c[k+'_ms'],4) for k in ('batch','off','gc')]+[gain('batch'),gain('off'),count(sub,lambda r:float(r['saving_batch'])>0)])
data['summary']=[]
for t in apps:
    rows=vals(t)
    data['summary'].append([names[t],count(rows,lambda r:float(r['gc_saving'])>0),count(rows,lambda r:int(r['three'])),count(rows,lambda r:int(r['three_margin'])),at(t,'off'),at(t,'serial')])
data['examples']=[[names[t]]+over(E[t+'_c']) for t in apps]
data['boldcase']=[[names[t]]+over(E[t+'_b']) for t in apps[:3]]
data['interval']=[]
for t in apps[:3]:
    j=t+'_c'
    def interval(p):
        return ' / '.join(num(S[j,p][k],4) for k in ('q1','ms','q3'))
    data['interval'].append([names[t],interval('off'),interval('proposed'),E[j]['wins']+'/101'])
data['bars']=[[names[t].split(' /')[0],*[num(E[t+'_c'][p+'_ms'],4) for p in ('off','gc')]] for t in apps[:3]]
data['detail']=[]
for p,label in [('off','GCなし'),('lpt','LPT'),('bounded','容量厳守'),('proposed','提案法')]:
    r=S['wh_c',p]
    data['detail'].append([label, r['lanes'],r['sm'].replace('shared','共有'),r['rounds'] if p!='off' else '—',pct(r['l2']),num(r['read_MB']),num(r['ms'],4)])
data['method']=[]
for p,label in [('serial','逐次'),('rr2','交互2本'),('grcuda','GrCUDA'),('off','同配置 GCなし'),('equal','均等'),('prop','行数比例'),('cpa','CPA'),('heft','HEFT'),('lpt','LPT'),('bounded','容量厳守'),('waves','回数最小'),('full','全SM使用'),('peak','ピーク評価')]:
    data['method'].append([label]+[at(t,p) for t in apps[:3]+['mx']]+[' / '.join(str(sum(int(A[t,p][k]) for t in apps[:3])) for k in ('faster','same','slower'))])
data['matrix']=[[f.upper(),E['wh_'+f]['rows']]+[num(E[t+'_'+f]['gc_saving'],1) for t in apps] for f in parts]
data['controls']=[[names[t],at(t,'cpa'),at(t,'heft'),at(t,'lpt'),at(t,'bounded'),at(t,'peak')] for t in apps]
data['counts']=[str(sum(int(r['three']) for t in apps[:3] for r in vals(t))),str(sum(int(r['three_margin']) for t in apps[:3] for r in vals(t))),str(sum(int(r['counter_pairs_improved'])==3 and float(r['gc_saving'])>0 for t in apps[:3] for r in vals(t)))]
for t in apps:
    data[t]=[[r['job'][-1].upper(),r['sm']]+over(r)+[r['counter_pairs_improved']+'/3'] for r in vals(t)]
assert all(A[t,'peak']['same']=='8' for t in apps[:3])
assert all(E[t+'_c']['three']=='1' and E[t+'_c']['wins']=='101' for t in apps[:3])
try:
    pdf,warnings=typst.compile_with_warnings(here/'report.typ',sys_inputs={'tables':json.dumps(data,ensure_ascii=False)},timestamp=1797033600)
except typst.TypstError as e:
    print(e.diagnostic)
    raise
for w in warnings:print(w)
(here.parents[1]/'paper'/'gc_applications_report.pdf').write_bytes(pdf)
