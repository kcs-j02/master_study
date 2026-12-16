from analyze import *
d={(x['job'],x['method']):x for x in read('results.csv')}
a={(x['job'],x['method']):x for x in read('hierarchy.csv')}
times=defaultdict(list);counters=defaultdict(list)
for path in Path('cg').glob('??.csv'):
    with path.open() as file:
        for j,m,i,v,*rest in csv.reader(file):
            assert int(i)==len(times[j,m]) and abs(float(v)-max(map(float,rest)))<.0001
            times[j,m].append(float(v))
for path in Path('cg').glob('??_cache.csv'):
    for r in read(path):
        j,m=r['job'],r['source']
        h,l,rh,rl,ah,al,b,n=map(int,list(r.values())[3:])
        counters[j,m].append([100*h/(h+l),100*ah/(ah+al),b/1e6])
rows=[]
for j,m in sorted(d):
    if m not in ('half','new','pool') or j[:2] not in ('wh','tm','tl') or int(d[j,m]['streams'])<4:continue
    k=j,d[j,m]['source']
    if k not in counters and '--partial' in sys.argv:continue
    assert len(counters[k])==3 and len(times[k])==101
    l1,l2,dram=map(st.median,zip(*counters[k]))
    rows.append(dict(job=j,method=m,base_l1=float(a[j,m]['l1_pct']),cg_l1=l1,base_l2=float(a[j,m]['l2_pct']),
                     cg_l2=l2,base_read_MB=float(a[j,m]['read_MB']),cg_read_MB=dram,base_us=float(d[j,m]['gpu_us']),cg_us=st.median(times[k])))
summary=[]
for m in ['half','pool','new']:
    group=[r for r in rows if r['method']==m]
    if not group:continue
    z=dict(method=m,n=len(group))
    for k in list(rows[0])[2:]:
        z[k]=(st.geometric_mean if k.endswith('_us') else st.mean)(r[k] for r in group)
    summary.append(z)
    print(m,len(group),*[round(v,3) for v in list(z.values())[2:]])
if len(summary)==3:
    for r in summary[:2]:
        print('vs',r['method'],*[round(pct(summary[-1][k],r[k]),2) for k in ('base_us','cg_us')])
if '--partial' not in sys.argv:
    assert len(rows)==54
    save('cg/results.csv',rows);save('cg/aggregate.csv',summary)
