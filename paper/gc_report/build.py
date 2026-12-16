"""Rebuild the report from the published trial logs. Run with Python 3 + typst 0.15.2."""
from pathlib import Path
import csv, json, statistics as st, subprocess, sys, tempfile
import typst
here=Path(__file__).resolve().parent
src=here.parents[1]/'gc_l2_study'/'methods'
def read(name):
    with (src/name).open(encoding='utf-8') as f:return list(csv.DictReader(f))
def num(x,d=2):return f'{float(x):.{d}f}'.replace('-','−')
def overall(p,normalize):
    ratios=[]
    for j in jobs:
        r=S[j,p]
        ratios.append(1.0 if normalize and int(r['same_plan']) else float(S[j,'proposed']['ms'])/float(r['ms']))
    result=100*(1-st.geometric_mean(ratios))
    if normalize:assert round(result,3)==float(A[p]['geometric_saving_pct'])
    return result
def pct(a):return num(a)+'%'
def ms(r):return num(r['ms'],4)
def jobkey(j):
    r=S[j,'proposed']
    return (j.startswith('opt'),len(r['rows'].split('/')),list(map(int,r['rows'].split('/'))))
# Reproduce the original summary in a scratch directory. Preserve the published files.
with tempfile.TemporaryDirectory() as tmp:
    for glob in ['*_times.csv','*_plans.csv','*.log','prof[123]']:
        for f in src.glob(glob):(Path(tmp)/f.name).symlink_to(f)
    subprocess.run([sys.executable,src/'report.py'],cwd=tmp,check=True)
    for file in ['aggregate.csv','gc_effect.csv','summary.csv','profile.csv']:
        assert (Path(tmp)/file).read_bytes()==(src/file).read_bytes(),file
S={(r['job'],r['method']):r for r in read('summary.csv')}
A={r['method']:r for r in read('aggregate.csv') if r['subset']=='all'}
E={r['job']:r for r in read('gc_effect.csv')}
jobs=sorted(E,key=jobkey)
assert len(jobs)==18 and len(S)==252 and len(read('profile.csv'))==76
assert sum(int(r['all_three']) for r in E.values())==13
assert A['off']['shorter']=='14' and A['bounded']['same']=='12' and A['bounded']['shorter']=='6'
labels=dict(serial='逐次実行',rr2='2本交互',grcuda='親を継承',off='同一配置・GCなし',equal='均等配分',prop='行数比例',cpa='CPA',heft='HEFT',lpt='LPT',bounded='容量厳守',waves='回数優先',full='全SM使用',peak='旧試作',proposed='提案法')
data={}
data['all']=[[labels[p],A[p]['shorter'],A[p]['same'],A[p]['longer'],pct(overall(p,True)),pct(overall(p,False))] for p in labels if p!='proposed']
data['gc']=[];data['times']=[];data['different']=[]
for i,j in enumerate(jobs,1):
    a,b,u=S[j,'off'],S[j,'proposed'],S[j,'bounded']
    code=f'{i:02}' + ('+' if b['subset']=='extra' else '')
    data['gc'].append([code,b['rows'].replace('/','＋'),a['ncu'],num(a['l2'])+' → '+num(b['l2']),num(a['read_MB'],1)+' → '+num(b['read_MB'],1),ms(a),ms(b),pct(a['saving_pct'])])
    data['times'].append([code,b['sm'],b['idle']]+[ms(S[j,p]) for p in ('serial','cpa','heft','lpt','bounded','proposed')])
    if not int(u['same_plan']):
        data['different'].append([code,b['rows'].replace('/','＋'),u['rounds']+' → '+b['rounds'],ms(u),ms(b),pct(u['saving_pct']),u['wins']])
    assert a["order"]==b['order'] and a['lanes']==b['lanes']
def metric(r,key,d=2):
    return num(r[key],d) if r[key] else '—'
for section,job,policies in [
 ('case','llm401_1024',['off','bounded','proposed']),
 ('three','llm3_1024',['serial','grcuda','off','cpa','heft','bounded','proposed']),
 ('spread','llm401_1024',['serial','off','cpa','heft','lpt','bounded','proposed'])]:
    data[section]=[]
    for p in policies:
        r=S[job,p]
        if section=='spread':
            vals=[num(r[k],4) for k in ('q1','ms','q3')]+[r['wins'] or '—']
        else:vals=[r['sm'] if r['sm']!='shared' else '共有',metric(r,'l2'),metric(r,'read_MB'),ms(r)]
        data[section].append([labels[p]]+vals)
# Numerical checks on the highlighted comparisons and the raw telemetry.
assert [pct(S['llm401_1024',p]['saving_pct']) for p in ('off','bounded')]==['21.40%','4.53%']
assert [pct(S['llm3_1024',p]['saving_pct']) for p in ('off','serial')]==['12.08%','10.56%']
assert num(overall('bounded',False))=='2.28'
diff=[float(S[j,'proposed']['ms'])/float(S[j,'bounded']['ms']) for j in jobs if not int(S[j,'bounded']['same_plan'])]
assert num(100*(1-st.geometric_mean(diff)))=='6.86'
for (j,p),r in S.items():
    rows=[x for x in read('profile.csv') if x['job']==j and x['method']==p]
    assert len(rows)==int(r['ncu'])
    if p=='off':
        assert len(rows)==(3 if j in ('llm3_1024','llm401_1024','llm501_1024','opt255_512') else 1)
        assert r['ncu']==S[j,'proposed']['ncu']
    if rows:
        assert round(st.median(100*int(a['hits'])/(int(a['hits'])+int(a['misses'])) for a in rows),4)==float(r['l2'])
        assert round(st.median(int(a['read_bytes'])/1e6 for a in rows),5)==float(r['read_MB'])
try:pdf,warnings=typst.compile_with_warnings(here/'report.typ',sys_inputs={'tables':json.dumps(data,ensure_ascii=False)},timestamp=1797033600)
except typst.TypstError as e:
    print(e.diagnostic)
    raise
for w in warnings:print(w)
(here.parent/'gc_scheduling_report.pdf').write_bytes(pdf)
