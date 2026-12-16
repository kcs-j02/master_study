"""Aggregate Nsight Compute data and CUDA event completion times, never mix profiling and timing."""
from pathlib import Path
import csv,math,statistics as st,sys
from collections import defaultdict
def read(p):
    with open(p) as f:return list(csv.DictReader(f))
def save(p,rows):
    with open(p,'w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader();w.writerows(rows)
def vec(s):return list(map(int,s.split('/')))
def pct(x,y):return 100*(x/y-1)
def load(partial=False):
    t=defaultdict(dict);stats=defaultdict(dict)
    for file in sorted(Path('raw').glob('*_timing.csv')):
        with file.open() as f:
            for j,m,i,*values in csv.reader(f):
                a=list(map(float,values))
                assert all(math.isfinite(x) and x>0 for x in a) and abs(a[0]-max(a[1:]))<.0001
                assert int(i) not in t[j,m]
                t[j,m][int(i)]=a
    for file in sorted(Path('raw').glob('*_profile.csv')):
        for r in read(file):
            j,m,i=r['job'],r['source'],int(r['i'])
            h,l,b,w,rh,rl,wh,wl,active,elapsed,inst,warps,eligible,longstall,blocks=[int(v) for v in list(r.values())[3:]]
            assert i not in stats[j,m] and min(inst,active,warps,rh,rl)>0
            stats[j,m][i]=dict(l2_pct=100*h/(h+l),hit_M=h/1e6,miss_M=l/1e6,read_hit_M=rh/1e6,read_miss_M=rl/1e6,
                               read_l2_pct=100*rh/(rh+rl),read_MB=b/1e6,write_MB=w/1e6,inst_M=inst/1e6,
                               active_Mcycles=active/1e6,warp_cycles_per_inst=warps/inst,eligible_per_active_cycle=eligible/active,
                               long_scoreboard_per_inst=longstall/inst,warps_per_active_cycle=warps/active)
    plans=read('plans.csv')
    core={'off','matched','old','half','new','swap','pool'}
    if not partial:
        assert set(t)=={(r['job'],r['source']) for r in plans}
        assert set(stats)=={(r['job'],r['source']) for r in plans if r['method'] in core}
    data={};lanes=[]
    for r in plans:
        j,m,key=r['job'],r['method'],(r['job'],r['source'])
        if (j,'new') not in stats and partial:continue
        n=len(vec(r['rows']))
        series=t[key]
        assert set(series)==set(range(101)) and all(len(x)==n+1 for x in series.values())
        values=sorted(x[0] for x in series.values())
        z=dict(r,streams=n,input_MB=256*int(r['vocab'])*4/1e6,gpu_us=values[50],q1_us=values[25],q3_us=values[75],
               tail_us=st.median(x[0]-sorted(x[1:])[-2] for x in series.values()))
        for k in range(n):
            index=vec(r['lanes']).index(k)
            lanes.append(dict(job=j,method=m,lane=k,task=index,rows=vec(r['rows'])[index],
                end_us=st.median(x[k+1] for x in series.values()),
                last_count=sum(abs(x[0]-x[k+1])<.0001 for x in series.values())))
        if key in stats:
            p=stats[key];assert set(p)=={0,1,2}
            z.update({field:st.median(u[field] for u in p.values()) for field in p[0]})
        data[j,m]=z
    return data,lanes
def summarize(partial=False):
    data,lanes=load(partial)
    jobs=sorted({j for j,m in data})
    former={(r['job'],r['base']):r for r in read('../wave_validation/pairs.csv') if r['test']=='new'}
    comparisons=[]
    for j in jobs:
        for m in ['half','off','old','matched','swap','pool']:
            x=data[j,m];y=data[j,'new']
            orig=former.get((j,'half_swap' if m=='swap' else m))
            was=int(float(orig['delta_pt'])>0 and float(orig['gpu_ratio'])>1) if orig else ''
            comparisons.append(dict(job=j,base=m,streams=x['streams'],prior_reversal=was,
                reversal=int(y['l2_pct']>x['l2_pct'] and y['gpu_us']>x['gpu_us']),
                base_us=x['gpu_us'],new_us=y['gpu_us'],time_pct=pct(y['gpu_us'],x['gpu_us']),
                l2_pt=y['l2_pct']-x['l2_pct'],hit_pct=pct(y['hit_M'],x['hit_M']),
                miss_pct=pct(y['miss_M'],x['miss_M']),dram_pct=pct(y['read_MB'],x['read_MB']),
                write_pct=pct(y['write_MB'],x['write_MB']),long_scoreboard_pct=pct(y['long_scoreboard_per_inst'],x['long_scoreboard_per_inst']),
                active_cycles_pct=pct(y['active_Mcycles'],x['active_Mcycles'])))
    group=[]
    for m in ['half','off','old','matched','swap','pool']:
        for name,subset in [('CT2-4/5',('wh','tm','tl')),('CT2-4',('wh','tm','tl')),('CT2-5',('wh','tm','tl')),('previous',())]:
            a=[r for r in comparisons if r['base']==m and ((name=='previous' and r['prior_reversal']==1) or
               (r['job'][:2] in subset and r['streams']>=4 and (name=='CT2-4/5' or r['streams']==int(name[-1]))))]
            if not a:continue
            row=dict(base=m,group=name,n=len(a),slower=sum(r['time_pct']>0 for r in a),reversal=sum(r['reversal'] for r in a),
                     l2_pt=st.mean(r['l2_pt'] for r in a))
            for k in a[0]:
                if k.endswith('_pct'):row[k]=100*(st.geometric_mean(1+r[k]/100 for r in a)-1)
            group.append(row)
            if name in ('CT2-4/5','previous'):print(m,name,*[round(x,2) for x in list(row.values())[2:]])
    if not partial:
        assert len(jobs)==54
        save('results.csv',list(data.values()));save('lanes.csv',lanes)
        save('comparisons.csv',comparisons);save('groups.csv',group)
if __name__=='__main__':summarize('--partial' in sys.argv)
