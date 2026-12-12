"""Compare frozen launch plans by block. Reuse identical schedules once per block."""
from pathlib import Path
import statistics as st
import csv
import math
import sys
from collect import APPS,TRIALS
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scheduler_comparison'))
from analyze import paired_test,write_csv,apply_holm_correction

# Last field encodes stream numbers in A,B,C,D order.
PLANS={'rank':('ABCD','0101'),'bfirst':('BACD','0101'),
       'hlf':('ABCD','0100'),'scf':('BACD','1000'),'id':('BACD','1001')}
POLICIES=[*PLANS,'shared','probe']

def decode(folder):
    selector,probe,times={},{},{}
    for trial in range(TRIALS):
        for gc in (0,48):
            with (folder/'raw'/f'compare-{gc}-{trial}.log').open() as f:
                for row in csv.reader(f):
                    if not row or row[0] not in ('time','select','probe'):continue
                    kind,app,g,i,*v=row
                    assert app in APPS and (int(g),int(i))==(gc,trial)
                    if kind=='select':
                        ab,bc=map(int,v[:2])
                        assert v[2]==('bfirst' if ab>0 and ab>=bc else 'rank')
                        assert selector.setdefault(app,(ab,bc,v[2]))==(ab,bc,v[2])
                    elif kind=='probe':
                        assert trial==0 and (app,gc) not in probe
                        a,b=map(float,v[:2])
                        assert v[2]==('bfirst' if b<a else 'rank')
                        probe[app,gc]=(a,b,v[2])
                    else:
                        plan,order,mapping,*values=v
                        assert (order,mapping)==PLANS[plan]
                        assert len(values)==30 and min(map(float,values))>0
                        key=app,gc,trial,plan
                        assert key not in times
                        times[key]=st.mean(map(float,values))
    assert len(times)==len(PLANS)*len(APPS)*TRIALS*2
    return selector,probe,times

def old_effect(app):
    # Positive if removing the GC made the old A-first launch slower.
    root=Path(__file__).resolve().parents[2]/'results'
    for sub in ['web_priority','numeric_priority','numeric_priority/general']:
        with (root/sub/'summary.csv').open() as f:
            for row in csv.DictReader(f):
                if row['app']==app and row['metric']=='ms' and row['baseline']=='nogc':
                    return -float(row['relative_pct'])
    raise ValueError(app)

def report(out):
    selector,probe,times=decode(out)
    rows,decisions,summary,tests,interactions=[],[],[],[],[]
    for app in APPS:
        ab,bc,shared=selector[app]
        for gc in [0,48]:
            a,b,choice=probe[app,gc]
            decisions.append(dict(app=app,gc=gc,ab_bytes=ab,bc_bytes=bc,shared=shared,
                                  a_probe_ms=a,b_probe_ms=b,probe=choice))
            for i in range(TRIALS):
                for derived,plan in [('shared',shared),('probe',choice)]:
                    times[app,gc,i,derived]=times[app,gc,i,plan]
                rows.append(dict(app=app,gc=gc,trial=i,
                                 **{p:times[app,gc,i,p] for p in POLICIES}))
        def samples(gc,p):return [times[app,gc,i,p] for i in range(TRIALS)]
        def avg(gc,p):return st.mean(samples(gc,p))
        def saving(p,q):return 100*(1-avg(48,p)/avg(48,q))
        prior=old_effect(app)
        summary.append(dict(app=app,prior_gc_gain_pct=prior,prior_benefit=int(prior>0),
            **{f'{p}_{gc}_ms':avg(gc,p) for gc in [0,48] for p in POLICIES},
            shared_choice=shared,probe_choice=probe[app,48][2],
            shared_vs_hlf_pct=saving('shared','hlf'),shared_vs_rank_pct=saving('shared','rank'),
            shared_vs_scf_pct=saving('shared','scf'),probe_vs_hlf_pct=saving('probe','hlf'),
            gc_gain_same_order_pct=100*(1-avg(48,shared)/avg(0,shared))))
        for p,q in [('shared','hlf'),('shared','scf'),('shared','rank'),('probe','hlf'),
                    ('rank','bfirst'),('rank','hlf'),('shared','bfirst')]:
            gain,_,pv,lo,hi=paired_test(samples(48,q),samples(48,p))
            tests.append(dict(app=app,policy=p,baseline=q,gain_ms=gain,lower=lo,upper=hi,
                              gain_pct=saving(p,q),p_value=pv))
        # Positive if switching from B-first to A-first saves more time with GC.
        delta=lambda g:[b-a for a,b in zip(samples(g,'rank'),samples(g,'bfirst'))]
        effect,_,_,lo,hi=paired_test(delta(48),delta(0))
        interactions.append(dict(app=app,b_minus_a_normal_ms=st.mean(delta(0)),
            b_minus_a_gc_ms=st.mean(delta(48)),difference_ms=effect,lower=lo,upper=hi))
    apply_holm_correction(tests)
    write_csv(out/'decisions.csv',decisions)
    write_csv(out/'paired.csv',rows)
    write_csv(out/'summary.csv',summary)
    write_csv(out/'tests.csv',tests)
    write_csv(out/'interaction.csv',interactions)
    aggregates=[]
    for group in ['prior_benefit','other','all']:
        subset=[r for r in summary if group=='all' or r['prior_benefit']==(group=='prior_benefit')]
        for p in ['shared','probe','rank']:
            for q in ['hlf','scf','rank','bfirst','id']:
                ratios=[r[p+'_48_ms']/r[q+'_48_ms'] for r in subset]
                aggregates.append(dict(group=group,n=len(subset),policy=p,baseline=q,
                    geometric_gain_pct=100*(1-st.geometric_mean(ratios)),
                    faster=sum(v<1 for v in ratios),same=sum(v==1 for v in ratios),
                    slower=sum(v>1 for v in ratios)))
    write_csv(out/'aggregate.csv',aggregates)

if __name__=='__main__':report(Path(sys.argv[1]))
