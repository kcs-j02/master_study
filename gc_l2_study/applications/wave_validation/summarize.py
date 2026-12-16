"""Rebuild the paired contrasts. Run from wave_validation, no GPU required."""
from collections import defaultdict
from pathlib import Path
import csv,math,statistics as st,sys

tags='wh tm tl mt mx lm qw'.split()
policies='off old binding new half matched half_swap'.split()
comparisons=[(x,'new') for x in policies if x!='new']+[('old','binding'),('half','half_swap'),('off','half'),('off','old')]
def read(file):
    with open(file) as f:return list(csv.DictReader(f))
def save(file,rows):
    with open(file,'w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader();w.writerows(rows)
def aggregate(label,group,rows):
    def mean(k):return st.mean(r[k] for r in rows)
    def saving(k):return 100*(1-st.geometric_mean(r[k] for r in rows))
    out=dict(group=group,subset=label,base=rows[0]['base'],test=rows[0]['test'],n=len(rows),
             base_l2=mean('base_l2'),test_l2=mean('test_l2'),delta_pt=mean('delta_pt'),
             dram_saving=saving('dram_ratio'),gpu_saving=saving('gpu_ratio'))
    for k in ('faster','equal','triple','margin','consistent'):
        out[k]=sum(r[k] for r in rows)
    if 'life1_ratio' in rows[0]:
        out['repeat_saving']=saving('repeat_ratio')
        for n in (1,100):out[f'life{n}_saving']=saving(f'life{n}_ratio')
    return out

def main(partial):
    plans={(r['job'],r['policy']):r for r in read('fixed.csv')}
    assert len(plans)==784
    observations=[];pairs=[];totals=[]
    for tag in tags:
        if partial and not all(Path(f'raw/{tag}_{k}_profile.csv').exists() for k in 'ai'):continue
        repeat=defaultdict(dict);series=defaultdict(dict);profile=defaultdict(dict);life=defaultdict(dict)
        expected={(j,m) for (j,m),r in plans.items() if j.startswith(tag+'_') and m==r['source']}
        for k in 'ai':
            prefix=f'raw/{tag}_{k}_'
            with open(prefix+'time.csv') as f:
                for j,m,i,v in csv.reader(f):
                    i=int(i)
                    assert i not in series[j,m]
                    if i==-1:assert v=='verified'
                    else:assert float(v)>0 and math.isfinite(float(v))
                    series[j,m][i]=v if i==-1 else float(v)*1000
            with open(prefix+'profile.csv') as f:
                for j,m,i,h,miss,d in csv.reader(f):
                    i,h,miss,d=map(int,(i,h,miss,d))
                    assert i not in profile[j,m] and min(h,miss,d)>0
                    profile[j,m][i]=(100*h/(h+miss),d/1e6)
            if not partial:
                with open(prefix+'time2.csv') as f:
                    for j,m,i,v in csv.reader(f):
                        i=int(i)
                        assert i not in repeat[j,m]
                        if i==-1:assert v=='verified'
                        else:assert float(v)>0 and math.isfinite(float(v))
                        repeat[j,m][i]=v if i==-1 else float(v)*1000
                with open(prefix+'life.csv') as f:
                    for j,m,n,i,v in csv.reader(f):
                        n,i,v=int(n),int(i),float(v)
                        assert (n,i) not in life[j,m] and v>0 and math.isfinite(v)
                        life[j,m][n,i]=v
        assert set(series)==set(profile)==expected
        if not partial:assert set(life)==set(repeat)==expected
        for s in 'abcdefghijklmnop':
            job=tag+'_'+s
            group={}
            for m in policies:
                r=plans[job,m]
                key=(job,r['source'])
                assert all(r[k]==plans[key][k] for k in ['order','lanes','sm','rows','active','vocab'])
                assert set(series[key])==set(range(-1,101)) and set(profile[key])=={0,1,2}
                times=sorted(series[key][i] for i in range(101))
                l2,mb=map(st.median,zip(*profile[key].values()))
                row=dict(r,gpu_us=times[50],q1_us=times[25],q3_us=times[75],l2_pct=l2,dram_MB=mb)
                if not partial:
                    assert set(repeat[key])==set(range(-1,101))
                    row['repeat_us']=st.median(repeat[key][i] for i in range(101))
                    assert set(life[key])=={(n,i) for n,q in [(1,21),(100,7)] for i in range(q)}
                    for n,q in [(1,21),(100,7)]:
                        row[f'life{n}_us']=st.median(life[key][n,i] for i in range(q))
                observations.append(row);group[m]=row
            assert group['new']['lanes']==group['matched']['lanes']==group['half_swap']['lanes']
            assert len({x['order'] for x in group.values()})==1
            for a,b in comparisons:
                x,y=group[a],group[b]
                i,j=(job,x['source']),(job,y['source'])
                t=y['gpu_us']/x['gpu_us'];d=y['dram_MB']/x['dram_MB'];delta=y['l2_pct']-x['l2_pct']
                consistent_runs=sum(profile[j][z][0]>profile[i][z][0] and profile[j][z][1]<profile[i][z][1] for z in range(3))
                p=dict(job=job,rows=x['rows'],base=a,test=b,base_sm=x['sm'],test_sm=y['sm'],base_l2=x['l2_pct'],
                    test_l2=y['l2_pct'],delta_pt=delta,base_MB=x['dram_MB'],test_MB=y['dram_MB'],dram_ratio=d,
                    base_us=x['gpu_us'],test_us=y['gpu_us'],gpu_ratio=t,gpu_saving=100*(1-t),
                    faster=int(t<1),equal=int(t==1),triple=int(t<1 and d<1 and delta>0),
                    margin=int(t<=.99 and d<=.99 and delta>=1),consistent=int(t<1 and consistent_runs==3),
                    wins=sum(series[j][z]<series[i][z] for z in range(101)))
                if not partial:
                    for k in ['life1','life100','repeat']:p[k+'_ratio']=y[k+'_us']/x[k+'_us']
                pairs.append(p)
    for g,letters in [('A-P','abcdefghijklmnop'),('A-H','abcdefgh'),('I-P','ijklmnop')]:
        for tag in tags+['CT2','all']:
            ts={'CT2':tags[:3],'all':tags}.get(tag,[tag])
            for a,b in comparisons:
                sub=[p for p in pairs if p['base']==a and p['test']==b and p['job'][:2] in ts and p['job'][-1] in letters]
                if partial and len(sub)<len(letters)*len(ts):continue
                assert len(sub)==len(letters)*len(ts)
                z=aggregate(tag,g,sub);totals.append(z)
                if g=='A-P' and (tag=='CT2' or (b=='new' and (a=='half' or tag=='all'))):
                    print(tag,a,b,*[round(z[k],2) for k in list(z)[7:]])
    if not partial:
        assert len(observations)==784 and len(pairs)==1120 and len(totals)==270
        by_width=[]
        for tag,ts in [('CT2',tags[:3]),('all',tags)]:
            for a,b in comparisons:
                for n in range(2,6):
                    sub=[r for r in pairs if r['base']==a and r['test']==b and r['job'][:2] in ts
                         and r['rows'].count('/')==n-1]
                    by_width.append(aggregate(tag,n,sub))
        save('by_width.csv',by_width)
        save('results.csv',observations);save('pairs.csv',pairs);save('aggregate.csv',totals)
if __name__=='__main__':main('--partial' in sys.argv)
