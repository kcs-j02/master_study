"""Build the revised slides from the locked retest and the separate NCU measurements."""
import csv, statistics as st
from pathlib import Path
import numpy as np
root=Path(__file__).resolve().parents[3]/'results/gc_two_stage'
dest=root/'adopted'
dest.mkdir(exist_ok=True)
def read(path):
    with (root/'summary'/path).open() as fp:return list(csv.DictReader(fp))
def save(name,rows):
    with (dest/name).open('w') as fp:
        w=csv.DictWriter(fp,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
def f(x,n=2):return f'{float(x):.{n}f}'.replace('-','−')
def reduction(a,b):return 100*(1-b/a)
def mean_reduction(pairs):return 100*(1-st.geometric_mean(t/b for b,t in pairs))
app_labels={
    'BerkStan': ('web-BerkStan','リンク集計','SNAP'),
    'tmt_sym': ('tmt_sym','最小二乗勾配','SuiteSparse'),
    'pipeline': ('NCC画像照合','前処理＋照合','合成画像1,024枚'),
    'llm3_1024': ('GPT-2 124M','llm.c 出力処理','128 / 64 / 64 行'),
    'wh_l': ('Whisper tiny.en','CTranslate2 出力処理','152 / 72 / 32 行'),
    'tm_l': ('OPUS-MT en-de','CTranslate2 出力処理','152 / 72 / 32 行'),
    'tl_l': ('SmolLM2-135M','CTranslate2 出力処理','152 / 72 / 32 行'),
}
def load(path):return read('../block_validation/'+path)
timing={(r['job'],r['method']):r for r in load('repeat/timing_check.csv')}
counters={(r['job'],r['method']):r for r in load('comparison.csv')}
jobs=[j for j,m in timing if m=='hlf']
assert len(timing)==len(counters)==126 and len(jobs)==63
def case(j,m):
    t=timing[j,m]; c=counters[j,m]
    s=t['revised_sm']
    assert s==c['revised_sm']==timing[j,'hlf']['revised_sm']
    serial,base,fixed,test=[float(t[k]) for k in ['serial_us','us_0','us_56','revised_us']]
    assert test==float(t['us_'+s])
    l0,l56,l1,d0,d56,d1=[float(c[k]) for k in ['L2_0','L2_56','L2_'+s,'MB_0','MB_56','MB_'+s]]
    triple=l1>l0 and d1<d0 and test<base
    return dict(job=j,method=m,sm=int(s),serial_us=serial,base_us=base,fixed_us=fixed,test_us=test,
                base_l2=l0,fixed_l2=l56,test_l2=l1,base_mb=d0,fixed_mb=d56,test_mb=d1,
                serial_speedup=1.,hlfnet_speedup=serial/base,hlfnet_gc_speedup=serial/test,
                l2_change_pt=l1-l0,dram_saving_pct=reduction(d0,d1),gc_saving_pct=reduction(base,test),
                vs56=reduction(fixed,test),triple=int(triple),eligible=int(triple and test<serial),
                shown_on_p9=int(m=='hlf' and j in app_labels))
cases={(j,m):case(j,m) for j,m in timing}
app_cases={j:cases[j,'hlf'] for j in jobs}
save('cases.csv',list(app_cases.values()))
groups={'Web':['Google','BerkStan'],'Matrix':['atmosmodd','thermal2','tmt_sym','G3_circuit','parabolic_fem'],
        'pipeline':['pipeline'],'gaussian':['gaussian'],'GPT2':[j for j in jobs if j.startswith(('llm','opt'))],
        'CT2':[j for j in jobs if j.startswith(('wh_','tm_','tl_'))],'bag512':['bag512'],'bag8192':['bag8192']}
assert sorted(sum(groups.values(),[]))==sorted(jobs)
groups.update(all63=jobs,changed10=[j for j in jobs if app_cases[j]['sm']==64],sparse7=groups['Web']+groups['Matrix'],p9=list(app_labels))
def aggregate(m,group):
    rows=[cases[j,m] for j in groups[group]]
    return dict(method=m,group=group,n=len(rows),l2pt=st.mean(r['l2_change_pt'] for r in rows),
       read_saving=mean_reduction((r['base_mb'],r['test_mb']) for r in rows),
       saving=mean_reduction((r['base_us'],r['test_us']) for r in rows),
       faster=sum(r['test_us']<r['base_us'] for r in rows),triple=sum(r['triple'] for r in rows),
       vs56=mean_reduction((r['fixed_us'],r['test_us']) for r in rows),
       l2pt_vs56=st.mean(r['test_l2']-r['fixed_l2'] for r in rows),
       dram_saving_vs56=mean_reduction((r['fixed_mb'],r['test_mb']) for r in rows),
       better=sum(r['test_us']<r['fixed_us'] for r in rows),worse=sum(r['test_us']>r['fixed_us'] for r in rows))
summary={(m,g):aggregate(m,g) for m in ['hlf','proposed'] for g in groups}
save('summary.csv',list(summary.values()))
def placement(j):
    h,p=cases[j,'hlf'],cases[j,'proposed']
    return dict(job=j,sm=h['sm'],hlf_us=h['test_us'],proposed_us=p['test_us'],saving=reduction(h['test_us'],p['test_us']),
                delta_l2=p['test_l2']-h['test_l2'],off=reduction(h['base_us'],p['base_us']),fixed=reduction(h['fixed_us'],p['fixed_us']))
placements={j:placement(j) for j in jobs}
save('placement.csv',list(placements.values()))
def ncc_diff():
    with (root/'block_validation/repeat/ncc_time.csv').open() as fp:
        a={(m,int(i)):float(t)*1000 for _,m,i,t in csv.reader(fp)}
    idx=np.random.default_rng(23518).integers(0,51,(5000,51))
    def diff(m):
        v=np.array([a[m,i] for i in range(51)])
        return np.median(v),np.median(v[idx],axis=1)
    d=np.array([1,-1,-1,1]) @ np.array([np.r_[diff(m)] for m in ('hlf64','proposed64','hlf0','proposed0')])
    return d[0],*np.percentile(d[1:],[2.5,97.5])
def extra_comparison():
    from collections import defaultdict
    plans={(r['job'],r['method']):r for r in read('../adopted/placements/plans.csv')}
    trials=defaultdict(dict)
    for r in read('../adopted/placements/time.csv'):
        trials[r['job'],r['source']][int(r['trial'])]=float(r['ms'])
    assert len(plans)==63*8 and all(set(v)==set(range(51)) for v in trials.values())
    ref={(r['job'],r['method']):r['steps'] for r in load('repeat/plans.csv')}
    for (j,m),r in plans.items():
        assert int(r['sm'])==app_cases[j]['sm']
        if m in ('hlf','proposed'):assert r['steps']==ref[j,m]
    def time(j,m):return st.median(trials[j,plans[j,m]['source']].values())
    rows=[]
    for m in ['parent','nimble','scf','rank','hlf','hlf_shared','edge']:
        t={j:(time(j,m),time(j,'proposed')) for j in jobs}
        wins=sum(a>b for a,b in t.values())
        same=sum(plans[j,m]['source']==plans[j,'proposed']['source'] for j in jobs)
        losses=sum(a<b for a,b in t.values())
        assert wins+same+losses==63
        rows.append(dict(base=m,saving=mean_reduction(t.values()),wins=wins,same=same,losses=losses,
                         pipeline=reduction(*t['pipeline']),gaussian=reduction(*t['gaussian'])))
    save('comparison.csv',rows)
    return rows
