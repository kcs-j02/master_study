"""A batch of 256 vs the original split with and without GC, all remeasured."""
from summary import apps,parts,st,write
from report import read
from collections import defaultdict
times=defaultdict(dict)
for r in read('control_times.csv'):
    t=times[r['job'],r['method']]
    i=int(r['trial'])
    assert i not in t and float(r['ms'])>0
    t[i]=float(r['ms'])
assert len(times)==56*3
data=[]
for tag in apps:
    rel=[];fixed=[]
    for part in parts:
        job=tag+'_'+part
        a,b,c=[times[job,m] for m in ('batch','off','proposed')]
        assert all(sorted(vals)==list(range(101)) for vals in (a,b,c))
        x,y,z=[st.median(vals.values()) for vals in (a,b,c)]
        rel.append(z/x);fixed.append(z/y)
        data.append(dict(job=job,batch_ms=x,off_ms=y,gc_ms=z,saving_batch=100*(1-z/x),saving_off=100*(1-z/y),
                         wins_batch=sum(c[i]<a[i] for i in c),wins_off=sum(c[i]<b[i] for i in c)))
    print(tag,'batch',sum(x<1 for x in rel),round(100*(1-st.geometric_mean(rel)),2),'off',sum(x<1 for x in fixed),round(100*(1-st.geometric_mean(fixed)),2))
write('controls.csv',data)
