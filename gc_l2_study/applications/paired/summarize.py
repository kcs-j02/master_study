"""Verify scheduler equivalence, decision inputs, run coverage and raw counters."""
import csv,sys,statistics as st,math
from pathlib import Path
from collections import defaultdict
from fractions import Fraction
tags=['wh','tm','tl','mt','mx','lm','qw']
variants=['off','selected','equal','no_l2']
def read(name):
    with open(name) as f:return list(csv.DictReader(f))
def write(name,rows):
    with open(name,'w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader();w.writerows(rows)
def raw(path):
    with open(path) as f:return list(csv.reader(f))
def vec(x):return [int(i) for i in x.split('/')]
def check(r):
    n=len(vec(r['rows']));p=vec(r['peak']);k=len(p)-1
    z=vec(r['lanes'])
    assert z[:n]==z[n:] and vec(r['order'])==list(range(2*n))
    assert z[:n]==[i%(k+1) for i in range(n)]
    assert p==[max(t for t,j in zip(vec(r['rows']),z) if j==s) for s in range(k+1)]
    assert k+1==(n if r['scheduler']=='existing' else 2)
    a=int(r['active']);u=int(r['unit']);g=int(r['aligned'])//u
    budget=max(k,min(g,int(r['l2'])//(8*int(r['vocab'])*u*a)))
    assert u==8 and g==13 and budget==int(r['budget']) and k<=4
    if r['policy']=='off':assert r['sm']=='shared';return
    if r['policy']=='equal':groups=[g//k+int(s<g%k) for s in range(k)]
    else:
        # Independent construction by sorting marginal priorities once.
        options=[(-Fraction(p[i+1],q),i) for i in range(k) for q in range(1,math.ceil(p[i+1]/(u*a)))]
        groups=[1]*k
        for _,s in sorted(options)[:(budget if r['policy']=='selected' else g)-k]:groups[s]+=1
    assert vec(r['sm'])==[x*u for x in groups] and sum(groups)<=g
def gain(ratios):return 100*(1-st.geometric_mean(ratios))
def main(partial):
    plan=read('fixed.csv')
    assert len(plan)==336 and len(read('matching.csv'))==56
    assert all(r['existing_lanes']==r['nimble_lanes'] and r['waits']=='0' for r in read('matching.csv'))
    out=[];pairs=[];aggregate=[]
    for tag in tags:
        time=Path(f'raw/{tag}_time.csv');prof=Path(f'raw/{tag}_profile.csv')
        if partial and not time.exists():continue
        spec=[r for r in plan if r['job'].startswith(tag+'_')]
        for r in spec:check(r)
        expected={(r['job'],r['scheduler'],r['source']) for r in spec}
        ev=defaultdict(dict);meas=defaultdict(dict)
        for j,a,m,phase,i,gpu,wall in raw(time):
            key=(j,a,m,phase)
            assert int(i) not in ev[key]
            ev[key][int(i)]=(float(gpu),float(wall))
        counts={'verified':1,'warm':101,'life1':21,'life100':7}
        assert set(ev)=={(*k,p) for k in expected for p in counts}
        for key,values in ev.items():
            assert sorted(values)==list(range(counts[key[-1]]))
            if key[-1]!='verified':assert all(min(point)>0 for point in values.values())
        log=Path(f'raw/{tag}_time.log').read_text().splitlines()
        assert len(log)==8 and all(float(s.split('max_error=')[-1])<1e-4 for s in log)
        if not partial or prof.exists():
            for j,a,m,i,h,miss,d in raw(prof):
                key=(j,a,m)
                h,miss,d=map(int,(h,miss,d))
                assert int(i) not in meas[key] and min(h,miss,d)>0
                meas[key][int(i)]=(100*h/(h+miss),d/1e6)
            assert set(meas)==expected and all(sorted(x)==[0,1,2] for x in meas.values())
        index={}
        for r in spec:
            j,a,m=r['job'],r['scheduler'],r['policy'];key=(j,a,r['source'])
            l,d=map(st.median,zip(*meas[key].values())) if meas else ('','')
            z=sorted(x[0] for x in ev[key+('warm',)].values())
            vals=dict(q1=z[25],gpu_ms=z[50],q3=z[75],l2_pct=l,read_MB=d)
            for phase in ['warm','life1','life100']:
                vals[phase+'_us']=st.median(x[1] for x in ev[key+(phase,)].values())
            index[(j,a,m)]=dict(**r,**vals);out.append(index[j,a,m])
        for j,a in sorted({(r['job'],r['scheduler']) for r in spec}):
            base,s,e,u=[index[j,a,m] for m in variants]
            assert all(len({x[k] for x in (base,s,e,u)})==1 for k in ('order','rows','lanes','peak'))
            for row in [base,s,e,u]:assert row['sm']==index[j,a,row['source']]['sm']
            def series(m):return [ev[j,a,m,'warm'][i][0] for i in range(101)]
            delta=[x-y for x,y in zip(series('off'),series('selected'))]
            r=dict(job=j,scheduler=a,rows=s['rows'],lanes=s['lanes'],sm=s['sm'],off_ms=base['gpu_ms'],gc_ms=s['gpu_ms'],
                saving=100*(1-s['gpu_ms']/base['gpu_ms']),wins=sum(d>0 for d in delta),median_delta_us=1000*st.median(delta),
                off_l2=base['l2_pct'],gc_l2=s['l2_pct'],off_MB=base['read_MB'],gc_MB=s['read_MB'])
            for phase in ['life1','life100']:
                r['off_'+phase]=base[phase+'_us'];r['gc_'+phase]=s[phase+'_us']
                r[phase+'_saving']=100*(1-r['gc_'+phase]/r['off_'+phase])
            for label,b in [('equal',e),('no_l2',u)]:
                r[label+'_sm']=b['sm'];r[label+'_ms']=b['gpu_ms']
                r[label+'_saving']=100*(1-s['gpu_ms']/b['gpu_ms'])
            r['three']=int(r['gc_l2']>r['off_l2'] and r['gc_MB']<r['off_MB'] and r['saving']>0) if meas else ''
            pairs.append(r)
    for a in ['existing','cap2']:
        for name,ids in [('all',tags),('CT2',tags[:3])]+[(t,[t]) for t in tags]:
            sub=[r for r in pairs if r['scheduler']==a and r['job'][:2] in ids]
            if not sub:continue
            z=dict(scheduler=a,subset=name,n=len(sub),three=sum(r['three'] for r in sub) if all(r['three']!='' for r in sub) else '')
            for col in ['saving','life1_saving','life100_saving','equal_saving','no_l2_saving']:
                z[col]=gain([1-r[col]/100 for r in sub])
                z[col+'_wins']=sum(r[col]>0 for r in sub)
                z[col+'_ties']=sum(r[col]==0 for r in sub)
            aggregate.append(z)
            print(a,name,len(sub),z['saving_wins'],*[round(z[k],2) for k in ('saving','life1_saving','life100_saving','equal_saving','no_l2_saving')],z['three'])
    if not partial:assert len(out)==336 and len(pairs)==84
    write('results.csv',out);write('pairs.csv',pairs);write('aggregate.csv',aggregate)
if __name__=='__main__':main('--partial' in sys.argv)
