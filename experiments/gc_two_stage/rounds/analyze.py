"""Check the H100 sweep, then compare precommitted policies and post-hoc optima."""
from collections import defaultdict
from statistics import mean,median,geometric_mean as gm
from pathlib import Path
import hashlib,csv,sys
import numpy as np
from policies import SHARED,SPLIT,save,read,choose

out=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[3]/'results/gc_two_stage/rounds'
for line in (out/'locked.sha256').read_text().splitlines():
    digest,p=line.split('  ',1)
    if Path(p).name in ('layers.csv','selection.csv','scores.csv','choices.csv','plans.csv'):
        assert hashlib.sha256((out/Path(p).name).read_bytes()).hexdigest()==digest
sel={r['job']:{k:int(v) for k,v in r.items() if k!='job'} for r in read(out/'selection.csv')}
jobs=list(sel)
assert len(jobs)==63
layers=defaultdict(list)
for z in read(out/'layers.csv'):
    a,t,r=map(int,(z['aux_blocks'],z['total_blocks'],z['resident']))
    layers[z['job']].append((t-a,a,r))
for j in jobs:assert choose(layers[j])[0]==sel[j]
plans=read(out/'plans.csv')
expected={(r['job'],r['source']) for r in plans}
wanted={tuple(x.split()) for x in (out/'profile_set.txt').read_text().splitlines()}
assert len(expected)==len(plans)==63*29 and wanted<=expected
verified={tuple(s.split(',')[1:]) for path in out.glob('*_verified.log') for s in path.read_text().splitlines() if s.startswith('verified,')}
assert expected==verified
for j in jobs:
    assert len({r['steps'] for r in plans if r['job']==j and r['method']=='hlf'})==1
def load(kind):
    data=defaultdict(dict)
    for path in sorted(out.glob('*_'+kind+'.csv')):
        with path.open() as f:
            for j,arm,rep,*raw in csv.reader(f):
                values=data[j,arm]
                assert int(rep) not in values
                if kind=='time':values[int(rep)]=1000*float(raw[0])
                else:
                    h,m,b=map(int,raw)
                    values[int(rep)]=(100*h/(h+m),b/1e6)
    return data
t=load('time')
assert set(t)==expected and all(set(v)==set(range(51)) for v in t.values())
c=load('profile')
assert set(c)==wanted and all(set(v)==set(range(3)) for v in c.values())
print('Verified',len(t),'timed configurations and',len(c),'profiled configurations.')
def med(j,a):return median(t[j,a].values())
def arm(w):return 'hlf'+str(w)
def best(j,sign,ix):
    return min((arm(sign*w) for w in (SHARED if sign>0 else SPLIT)),key=lambda a:median(t[j,a][i] for i in ix))
modes={'shared':1,'split':-1}
raw=[]
for j,a in sorted(t):
    l,b=map(median,zip(*c[j,a].values())) if (j,a) in c else ('','')
    raw.append(dict(job=j,source=a,us=med(j,a),l2_pct=l,read_MB=b))
save(out/'measurements.csv',raw)
values={(r['job'],r['source']):r for r in raw}
obs={}
detail=[]
for j in jobs:
    picks={'serial':'serial0','hlf':'hlf0'}
    for layout,sign in modes.items():
        for k,w in sel[j].items():picks[layout+'_'+k]=arm(sign*w)
        picks[layout+'_best']=best(j,sign,range(51))
    for k,a in picks.items():
        x=values[j,a]
        assert x['l2_pct']!=''
        width=abs(int(a[3:])) if a.startswith('hlf') else 0
        row=dict(method=k,main_sm=114-width if k.startswith('split') else 114,aux_gc_sm=width,**x)
        obs[j,k]=row
        detail.append(row)
save(out/'by_input.csv',detail)
def delta(x,y):
    return dict(time_saved_pct=100*(1-y['us']/x['us']),l2_change_pt=y['l2_pct']-x['l2_pct'],
                read_saved_pct=100*(1-y['read_MB']/x['read_MB']))
def compare(subset,base,test):
    pairs=[(obs[j,base],obs[j,test]) for j in subset]
    diff=[delta(x,y) for x,y in pairs]
    def gain(key):return 100*(1-gm(y[key]/x[key] for x,y in pairs))
    return dict(n=len(subset),time_saved_pct=gain('us'),l2_change_pt=mean(z['l2_change_pt'] for z in diff),
                read_saved_pct=gain('read_MB'),faster=sum(z['time_saved_pct']>0 for z in diff),
                same_arm=sum(x['source']==y['source'] for x,y in pairs),
                slower=sum(z['time_saved_pct']<0 for z in diff),
                triple=sum(min(z.values())>0 for z in diff))
ct=[j for j in jobs if j.startswith(('wh_','tm_','tl_'))]
groups={'all':jobs,'ct2':ct,'non_ct2':[j for j in jobs if j not in ct],
    'different':[j for j in jobs if sel[j]['rounds']!=sel[j]['proposed']],
    'proposed64':[j for j in jobs if sel[j]['proposed']==64],
    'rounds64':[j for j in jobs if sel[j]['rounds']==64],
    'rounds_lt56':[j for j in jobs if sel[j]['rounds']<56],
    'sparse':[r['job'] for r in plans if r['source']=='serial0' and r['group']=='sparse']}
summary=[]
for group,subset in groups.items():
    for k in picks:
        ref='split_best' if k.startswith('split') else 'shared_best'
        rows=[obs[j,k] for j in subset]
        summary.append(dict(group=group,method=k,serial_speedup=gm(obs[j,'serial']['us']/obs[j,k]['us'] for j in subset),
            avg_l2_pct=mean(x['l2_pct'] for x in rows),avg_read_MB=mean(x['read_MB'] for x in rows),
            oracle_gap_pct=-compare(subset,ref,k)['time_saved_pct'],
            **compare(subset,'hlf',k)))
save(out/'summary.csv',summary)
contrasts=[(prefix+'_'+base,prefix+'_proposed') for prefix in modes for base in ('even','smart','rounds','rounds_local')]
contrasts += [('split_'+k,'shared_'+k) for k in ('even','smart','rounds','proposed')]
contrasts += [('split_rounds','shared_proposed'),('hlf','shared_proposed')]
pairs=[]
for group,subset in groups.items():
    for base,test in contrasts:
        pairs.append(dict(group=group,base=base,test=test,**compare(subset,base,test)))
save(out/'contrasts.csv',pairs)
save(out/'rounds_vs_proposed.csv',[dict(job=j,rounds_sm=sel[j]['rounds'],proposed_sm=sel[j]['proposed'],
    rounds_us=obs[j,'shared_rounds']['us'],proposed_us=obs[j,'shared_proposed']['us'],
    **delta(obs[j,'shared_rounds'],obs[j,'shared_proposed'])) for j in jobs])
# Select fastest width on even-numbered rounds only and test it on odd rounds.
gaps=[]
for prefix,sign in modes.items():
    for k in ('even','smart','rounds','rounds_local','proposed'):
        ratios=[]
        for j in jobs:
            a=obs[j,prefix+'_'+k]['source']
            b=best(j,sign,range(0,51,2))
            def hold(arm_name):return median(t[j,arm_name][i] for i in range(1,51,2))
            ratios.append(hold(a)/hold(b))
        gaps.append(dict(layout=prefix,policy=k,holdout_gap_pct=100*(gm(ratios)-1),within_5_pct=sum(x<=1.05 for x in ratios)))
save(out/'heldout.csv',gaps)
# Resample round IDs together across the two arms per input. Fixed input set.
rng=np.random.default_rng(2012114)
ci=[]
for base,test in [('shared_rounds','shared_proposed'),('split_rounds','split_proposed'),
                  ('shared_even','shared_proposed'),('hlf','shared_proposed')]:
    acc=np.zeros(3000)
    for j in jobs:
        a,b=[obs[j,k]['source'] for k in (base,test)]
        if a==b:continue
        idx=rng.integers(0,51,(len(acc),51))
        def resample(arm_name):
            return np.median(np.array([t[j,arm_name][i] for i in range(51)])[idx],axis=1)
        acc+=np.log(resample(b)/resample(a))
    lo,hi=np.percentile(100*(1-np.exp(acc/len(jobs))),[2.5,97.5])
    ci.append(dict(base=base,test=test,low=lo,high=hi))
save(out/'time_intervals.csv',ci)
for row in pairs:
    if row['group']=='all':print(row)
# Post-hoc sensitivity to tie breaking: exact half (57) or the rounded
# Even width (56) with smaller auxiliary widths first on equal distance.
scores=read(out/'scores.csv')
ties=[]
for target in (57,56):
    for layout,sign in modes.items():
        ratios=[]
        changed=0
        for j in jobs:
            opts=[r for r in scores if r['job']==j and int(r['rounds_feasible'])]
            item=min(opts,key=lambda r:(int(r['aux_rounds'])+int(r['main_rounds']),
                      abs(target-int(r['aux_sm'])),int(r['aux_sm'])))
            w=int(item['aux_sm'])
            changed+=int(w!=sel[j]['rounds'])
            ratios.append(med(j,arm(sign*sel[j]['proposed']))/med(j,arm(sign*w)))
        if target==57:assert changed==0
        ties.append(dict(layout=layout,target=target,changed=changed,
                    time_saved_pct=100*(1-gm(ratios)),faster=sum(x<1 for x in ratios),
                    slower=sum(x>1 for x in ratios)))
save(out/'ties.csv',ties)
