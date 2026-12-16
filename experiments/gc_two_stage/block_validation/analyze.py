"""Validate choices from launch descriptors, then analyze paired trials."""
from pathlib import Path
from collections import defaultdict
from statistics import median, geometric_mean, mean
from math import ceil
import sys,csv
import numpy as np
root=Path(sys.argv[1]).resolve()
def read(name):
    with (root/name).open() as f:return list(csv.DictReader(f))
def write(name,rows):
    with (root/name).open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
plan={(r['job'],r['method'],int(r['sm'])):r['source'] for r in read('plans.csv')}
choices={(r['job'],r['method']):(int(r['local_sm']),int(r['guard_sm'])) for r in read('choices.csv')}
layers=defaultdict(list)
for r in read('layers.csv'):
    layers[r['job'],r['method']].append(tuple(int(r[k]) for k in ('resident','total_blocks','aux_blocks')))
def cost(a,s):
    n=[ceil(b/(r*s)) for r,t,b in a]
    return sum(n),sum(max(k,ceil(t/(r*114))) for k,(r,t,b) in zip(n,a)),sum(k*r*s-b for k,(r,t,b) in zip(n,a))
widths=[56,48,64]
repeat='--repeat' in sys.argv
if repeat:
    assert (root/'layers.csv').read_bytes()==(root.parent/'layers.csv').read_bytes()
    assert (root/'plans.csv').read_bytes()==(root.parent/'plans.csv').read_bytes()
revised={}
for key,sel in choices.items():
    scores={s:cost(layers[key],s) for s in widths}
    local=min(widths,key=lambda s:(scores[s][0],scores[s][2]))
    guard=min([s for s in widths if scores[s][0]<=scores[56][0] and (s<=56 or scores[s][1]<scores[56][1])],key=lambda s:scores[s][1:])
    revised[key]=min(widths,key=lambda s:scores[s][1])
    assert sel==(local,revised[key] if repeat else guard),(key,sel,scores)
def trials(mode):
    data=defaultdict(dict)
    for path in root.glob('*_'+mode+'.csv'):
        for j,m,i,*raw in csv.reader(path.open()):
            assert int(i) not in data[j,m]
            data[j,m][int(i)]=tuple(map(float,raw))
    return data
raw=trials('time')
counters=trials('profile')
timeonly=repeat or '--time-only' in sys.argv
expected={(j,src) for (j,p,s),src in plan.items()}
assert set(raw)==expected,(len(raw),len(expected))
if not timeonly:assert set(counters)=={key for key in expected if key[1]!='serial0'}
gpu={}
samples={}
metrics={}
rng=np.random.default_rng(7411)
for j in sorted({j for j,m in raw}):
    # Resample 51 paired rounds independently within each fixed input.
    index=rng.integers(0,51,size=(5000,51))
    for jj,m in sorted(expected):
        if jj!=j:continue
        key=j,m
        assert set(raw[key])==set(range(51))
        a=np.array([raw[key][i][0]*1000 for i in range(51)])
        gpu[key]=float(np.median(a))
        samples[key]=np.median(a[index],axis=1)
        if timeonly or m=='serial0':continue
        assert set(counters[key])==set(range(3))
        c=list(counters[key].values())
        metrics[key]=median(100*h/(h+miss) for h,miss,b in c),median(b/1e6 for h,miss,b in c)
def interval(a,b):
    return list(np.quantile(100*(1-b/a),[.025,.975]))
def get(j,p,s):
    return (j,plan[j,p,s])
rows=[]
for (j,p),(local,guard) in choices.items():
    t={s:gpu[get(j,p,s)] for s in (0,48,56,64)}
    best=min(widths,key=t.get)
    row=dict(job=j,method=p,local_sm=local,guard_sm=guard,fastest_sm=best,serial_us=gpu[get(j,'serial',0)])
    for s in [0,48,56,64]:
        row[f'us_{s}']=t[s]
        if not timeonly:row[f'L2_{s}'],row[f'MB_{s}']=metrics[get(j,p,s)]
    for label,s in [('local',local),('guard',guard)]:
        row[label+'_us']=t[s]
        row[label+'_saving_vs56']=100*(1-t[s]/t[56])
        row[label+'_lo'],row[label+'_hi']=interval(samples[get(j,p,56)],samples[get(j,p,s)])
        if not timeonly:
            l2,mb=metrics[get(j,p,s)]
            row[label+'_L2pt_vs56']=l2-row['L2_56']
            row[label+'_DRAM_saving_vs56']=100*(1-mb/row['MB_56'])
    rev=revised[j,p]
    row['revised_sm']=rev
    row['revised_us']=t[rev]
    row['revised_saving_vs56']=100*(1-t[rev]/t[56])
    row['revised_lo'],row['revised_hi']=interval(samples[get(j,p,56)],samples[get(j,p,rev)])
    row['revised_gap_to_fastest_pct']=100*(t[rev]/t[best]-1)
    if not timeonly:
        row['revised_L2pt_vs56']=row[f'L2_{rev}']-row['L2_56']
        row['revised_DRAM_saving_vs56']=100*(1-row[f'MB_{rev}']/row['MB_56'])
    row['guard_gap_to_fastest_pct']=100*(t[guard]/t[best]-1)
    row['guard_saving_vs0']=100*(1-t[guard]/t[0])
    row['guard_speedup_vs_serial']=row['serial_us']/t[guard]
    rows.append(row)
if repeat:
    rows=[{k:v for k,v in r.items() if not k.startswith('guard')} for r in rows]
write('timing_check.csv' if timeonly else 'comparison.csv',rows)
pilot={'pipeline','llm3_1024','wh_l','tm_l','tl_l'}
p9=pilot|{'BerkStan','tmt_sym'}
alljobs={j for j,p in choices}
assert len(alljobs)==63
ct={j for j in alljobs if j.startswith(('wh_','tm_','tl_'))}
sparse={'Google','BerkStan','atmosmodd','thermal2','tmt_sym','G3_circuit','parabolic_fem'}
groups={'all63':alljobs,'pilot5':pilot,'other58':alljobs-pilot,'p9':p9,'ct48':ct,'other15':alljobs-ct,'sparse7':sparse,'no_NCC':alljobs-{'pipeline'},'changed10':{j for j in alljobs if revised[j,'hlf']!=56}}
summary=[]
for p in ['hlf','proposed']:
    for g,js in groups.items():
        for a,b in [('0','56'),('0','guard'),('56','guard'),('56','local'),('local','guard'),('56','48'),('56','64'),('56','revised'),('0','revised'),('64','revised'),('48','revised')]:
            if repeat and 'guard' in (a,b):continue
            def opt(j,k):
                if k=='revised':return get(j,p,revised[j,p])
                s=int(k) if k.isdigit() else choices[j,p][int(k=='guard')]
                return get(j,p,s)
            pairs=[(opt(j,a),opt(j,b)) for j in sorted(js)]
            ratios=[gpu[y]/gpu[x] for x,y in pairs]
            diffs=[interval(samples[x],samples[y]) for x,y in pairs]
            reps=np.exp(np.mean([np.log(samples[y]/samples[x]) for x,y in pairs],axis=0))
            lo,hi=np.quantile((1-reps)*100,[.025,.975])
            result=dict(method=p,subset=g,base=a,test=b,n=len(js),saving=100*(1-geometric_mean(ratios)),lo=lo,hi=hi,
                  faster=sum(r<1 for r in ratios),same=sum(x==y for x,y in pairs),slower=sum(r>1 for r in ratios),
                  ci_faster=sum(l>0 for l,h in diffs),ci_slower=sum(h<0 for l,h in diffs))
            if not timeonly:
                l=[metrics[y][0]-metrics[x][0] for x,y in pairs]
                d=[metrics[y][1]/metrics[x][1] for x,y in pairs]
                result.update(l2pt=mean(l),dram_saving=100*(1-geometric_mean(d)),
                    triple=sum(i>0 and k<1 and r<1 for i,k,r in zip(l,d,ratios)))
            summary.append(result)
write('timing_groups.csv' if timeonly else 'groups.csv',summary)
for x in summary:
    if x['test']=='revised' and x['base']=='56':print(x['method'],x['subset'], *(round(x[k],3) for k in ['saving','lo','hi','faster','same','slower']))
