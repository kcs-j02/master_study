"""Aggregate the independent HLFNET width sweep and the 32-pass copy test."""
import csv
import sys
from pathlib import Path
from statistics import mean, median, geometric_mean as gm
from collections import defaultdict, Counter
import numpy as np

out=Path(__file__).resolve().parents[3]/'results/gc_two_stage/frontier'
widths=range(8,113,8)
def read(name):
    with (out/name).open() as f:return list(csv.DictReader(f))
def save(name,rows):
    with (out/name).open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

def copy_test():
    time=read('copy.csv')
    log=(out/'copy_ncu.log').read_text().splitlines()
    labels=[r for r in csv.DictReader(s for s in log if s.startswith('mib,') or s[:1].isdigit()) if r['mib']!='mib']
    metrics=list(csv.DictReader(s for s in log if s.startswith('"')))[1:]
    def key(r):return int(r['mib']),r['mode'],int(r['round'])
    sizes=(8,16,28)
    modes=('A','B','serial','parallel')
    for records,n in [(time,51),(labels[:36],3)]:
        assert len(records)==12*n and {key(r) for r in records}=={(s,m,i) for s in sizes for m in modes for i in range(n)}
    assert len(metrics)==36 and list(map(key,labels))==list(map(key,labels[:36]))*(len(labels)//36)
    assert all((float(r['overlap_us'])>0)==(r['mode']=='parallel') and int(r['reps'])==32 for r in time+labels)
    stats=[]
    for i,(r,m) in enumerate(zip(labels,metrics)):
        assert m['Kernel Name']=='range' and int(m['ID'])==i
        row=dict(mib=int(r['mib']),mode=r['mode'],trial=int(r['round']),read_MB=int(m['dram__bytes_read.sum'])/1e6)
        for op,name in [('op_read_','read'),('','all')]:
            h,x=[int(m['lts__t_sectors_'+op+'lookup_'+k+'.sum']) for k in ('hit','miss')]
            row[name+'_l2']=100*h/(h+x)
        stats.append(row)
    save('copy_counters.csv',stats)
    rows=[]
    for s in sizes:
        for mode in modes:
            def mid(records,k):return median(float(r[k]) for r in records if int(r['mib'])==s and r['mode']==mode)
            rows.append(dict(mib=s,mode=mode,**{k:mid(time,k) for k in ('a_us','b_us','total_us','overlap_us')},
                             **{k:mid(stats,k) for k in ('read_l2','all_l2','read_MB')}))
    save('copy_summary.csv',rows)
    for r in rows: print(r)

def sweep():
    plans=read('plans.csv')
    choices={r['job']:int(r['guard_sm']) for r in read('choices.csv')}
    layers=read('layers.csv')
    jobs=list(choices)
    assert len(jobs)==63 and len(plans)==63*16
    assert set(choices.values())=={56,64}
    t,p=defaultdict(dict),defaultdict(dict)
    for g in sorted({r['group'] for r in plans}):
        for mode,values in [('time',t),('profile',p)]:
            with (out/(g+'_'+mode+'.csv')).open() as f:
                for job,arm,rep,*rest in csv.reader(f):
                    assert int(rep) not in values[job,arm]
                    if mode=='time':v=1000*float(rest[0])
                    else:
                        hit,miss,read_bytes=map(int,rest)
                        v=(100*hit/(hit+miss),read_bytes/1e6)
                    values[job,arm][int(rep)]=v
    assert set(t)==set(p)=={(z['job'],z['source']) for z in plans}
    data={}
    for j,a in t:
        assert set(t[j,a])==set(range(51)) and set(p[j,a])==set(range(3))
        l2,mb=map(median,zip(*p[j,a].values()))
        data[j,a]=dict(job=j,source=a,us=median(t[j,a].values()),l2_pct=l2,read_MB=mb)
    save('measurements.csv',list(data.values()))
    def score(j,w):
        return sum(max((int(z[k])+s*int(z['resident'])-1)//(s*int(z['resident'])) for k,s in [('total_blocks',114),('aux_blocks',w)]) for z in layers if z['job']==j)
    def arm(w):return 'hlf'+str(w)
    def best(j,ix):return min(widths,key=lambda w:median(t[j,arm(w)][i] for i in ix))
    rows=[]
    for j in jobs:
        w=choices[j]
        assert w==min((56,64),key=lambda x:score(j,x))
        assert len({z['steps'] for z in plans if z['job']==j and z['method']=='hlf'})==1
        opt=best(j,range(51))
        row=dict(job=j,estimate56=score(j,56),estimate64=score(j,64),chosen_sm=w,fastest_sm=opt)
        for k,a in [('serial','serial0'),('hlf','hlf0'),('fixed','hlf56'),('selected',arm(w)),('best',arm(opt))]:
            for metric in ('us','l2_pct','read_MB'):
                row[k+'_'+metric]=data[j,a][metric]
        row['gap_pct']=100*(row['selected_us']/row['best_us']-1)
        row['fixed_gap_pct']=100*(row['fixed_us']/row['best_us']-1)
        row['saving_vs_hlf_pct']=100*(1-row['selected_us']/row['hlf_us'])
        row['saving_vs_fixed_pct']=100*(1-row['selected_us']/row['fixed_us'])
        row['l2_vs_hlf_pt']=row['selected_l2_pct']-row['hlf_l2_pct']
        row['dram_vs_hlf_MB']=row['selected_read_MB']-row['hlf_read_MB']
        # Measure selection bias separately. Use even rounds to choose and odd rounds to test.
        candidate=best(j,range(0,51,2))
        def test(a):return median(t[j,arm(a)][i] for i in range(1,51,2))
        row['train_sm']=candidate
        row['holdout_gap_pct']=100*(test(w)/test(candidate)-1)
        rows.append(row)
    save('comparison.csv',rows)
    totals=[]
    for grp,subset in [('all',rows),('changed',[r for r in rows if r['chosen_sm']!=56]),('non_CT2',[r for r in rows if r['job'][:3] not in ('wh_','tm_','tl_')])]:
        for k in ('serial','hlf','fixed','selected','best'):
            def vals(m):return [r[k+'_'+m] for r in subset]
            def ratio(q,m):return gm(r[k+'_'+m]/r[q+'_'+m] for r in subset)
            totals.append(dict(group=grp,method=k,n=len(subset),speedup=1/ratio('serial','us'),l2_pct=mean(vals('l2_pct')),
                mean_read_MB=mean(vals('read_MB')),dram_saving_vs_hlf_pct=100*(1-ratio('hlf','read_MB')),
                saving_vs_hlf_pct=100*(1-ratio('hlf','us')),saving_vs_fixed_pct=100*(1-ratio('fixed','us')),
                gap_pct=100*(ratio('best','us')-1),faster_hlf=sum(r[k+'_us']<r['hlf_us'] for r in subset),
                triple=sum(r[k+'_us']<r['hlf_us'] and r[k+'_l2_pct']>r['hlf_l2_pct'] and r[k+'_read_MB']<r['hlf_read_MB'] for r in subset)))
    save('summary.csv',totals)
    print(*totals[:5],sep='\n')
    print('best frequencies',Counter(r['fastest_sm'] for r in rows))
    print('gap bins',[(x,sum(r['gap_pct']<=x for r in rows)) for x in (0,1,2,5,10,20)])
    print('held-out gap',100*(gm(1+r['holdout_gap_pct']/100 for r in rows)-1))
    print('fixed',Counter(np.sign(r['saving_vs_fixed_pct']) for r in rows))
    for r in sorted(rows,key=lambda x:-x['gap_pct'])[:5]:print(r['job'],r['chosen_sm'],r['fastest_sm'],r['gap_pct'])
    # Paired bootstrap of run-to-run variation, keeping the 63 inputs fixed.
    rng=np.random.default_rng(11456)
    intervals=[]
    for ref,arm0 in [('hlf',lambda r:'hlf0'),('fixed',lambda r:'hlf56')]:
        log_ratio=np.zeros(5000)
        for r in rows:
            j=r['job']
            idx=rng.integers(0,51,(5000,51))
            def resampled(a):return np.median(np.array([t[j,a][i] for i in range(51)])[idx],axis=1)
            log_ratio+=np.log(resampled(arm(r['chosen_sm']))/resampled(arm0(r)))
        lo,hi=np.percentile(100*(1-np.exp(log_ratio/len(rows))),[2.5,97.5])
        intervals.append(dict(reference=ref,saving_low=lo,saving_high=hi))
    save('intervals.csv',intervals)
    print(intervals)

if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]!='--copy-only':out=Path(sys.argv[1]).resolve()
    copy_test()
    if '--copy-only' not in sys.argv:sweep()
