"""Validate and summarize the common seven-input GC experiment."""
import csv,statistics as st,sys
from collections import defaultdict
from pathlib import Path
directory=Path(__file__).resolve().parents[3]/'results/gc_two_stage/adopted/method_cases'
# HLFNET, HEFT and PEFT have identical plans on this set with the unit cost model.
methods={
    'parent':'親ストリーム継承','nimble':'Nimble式','scf':'SCFNET','rank':'段数＋件数',
    'hlf':'HLFNET・HEFT・PEFT','cpop':'CPOP','rr':'ラウンドロビン',
    'hlf_shared':'HLFNET＋共有判定','edge':'依存辺優先のみ','proposed':'提案配置'}
jobs=['BerkStan','tmt_sym','pipeline','llm3_1024','wh_l','tm_l','tl_l']
def collect(folder):
    with (folder/'plans.csv').open() as fp:plans=list(csv.DictReader(fp))
    mapping={}
    unique={}
    for r in plans:
        j,m,s=r['job'],r['method'],int(r['sm'])
        key=j,r['source']
        assert key==unique.setdefault((j,r['steps'],s),key)
        assert (j,m,bool(s)) not in mapping
        mapping[j,m,bool(s)]=r
    assert len(set(unique.values()))==len(unique)==57
    times=defaultdict(dict)
    counters=defaultdict(dict)
    for path in folder.glob('*_time.csv'):
        with path.open() as fp:
            for j,m,i,v in csv.reader(fp):
                assert int(i) not in times[j,m] and float(v)>0
                times[j,m][int(i)]=float(v)*1000
    for path in folder.glob('*_profile.csv'):
        with path.open() as fp:
            for j,m,i,h,k,b in csv.reader(fp):
                assert int(i) not in counters[j,m]
                counters[j,m][int(i)]=(100*int(h)/(int(h)+int(k)),int(b)/1e6)
    verified={tuple(l.split(',')[1:]) for p in folder.glob('*_verified.log') for l in p.read_text().splitlines() if l.startswith('verified,')}
    assert verified==set(unique.values())==set(times)
    assert set(counters)=={k for k in times if k[1]!='serial0'}
    assert all(set(v)==set(range(51)) for v in times.values())
    assert all(set(v)==set(range(3)) for v in counters.values())
    def metrics(r):
        key=r['job'],r['source']
        return (st.median(times[key].values()), *map(st.median,zip(*counters[key].values())))
    rows=[]
    for m in [*methods,'heft','peft']:
        for j in jobs:
            a,b=[mapping[j,m,t] for t in [False,True]]
            assert a['steps']==b['steps'] and a['k']==b['k']
            assert b['sm']==mapping[j,'hlf',True]['sm']
            if m in ['heft','peft'] or j in jobs[3:]:
                assert all(mapping[j,m,v]['source']==mapping[j,'hlf',v]['source'] for v in [False,True])
            serial=st.median(times[j,'serial0'].values())
            off,l0,d0=metrics(a)
            on,l1,d1=metrics(b)
            rows.append(dict(method=m,job=j,sm=int(b['sm']),off_source=a['source'],on_source=b['source'],
                serial_us=serial,base_us=off,test_us=on,serial_speedup=1.,base_speedup=serial/off,test_speedup=serial/on,
                base_l2=l0,test_l2=l1,l2_change_pt=l1-l0,base_mb=d0,test_mb=d1,dram_saving_pct=100*(1-d1/d0),
                gc_saving_pct=100*(1-on/off),triple=int(on<off and l1>l0 and d1<d0)))
    return rows
def summarize(rows):
    totals={}
    for name in dict.fromkeys(r['method'] for r in rows):
        group=[r for r in rows if r['method']==name]
        assert len(group)==7
        totals[name]=dict(method=name,faster=sum(r['test_us']<r['base_us'] for r in group),
            triple=sum(r['triple'] for r in group),faster_than_serial=sum(r['test_us']<r['serial_us'] for r in group),
            l2_change_pt=st.mean(r['l2_change_pt'] for r in group),
            dram_saving_pct=100*(1-st.geometric_mean(r['test_mb']/r['base_mb'] for r in group)),
            gc_saving_pct=100*(1-st.geometric_mean(r['test_us']/r['base_us'] for r in group)))
    return totals
def save(p,rows):
    with p.open('w',newline='') as fp:
        w=csv.DictWriter(fp,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
if __name__=='__main__':
    folder=Path(sys.argv[1]) if len(sys.argv)>1 else directory
    rows=collect(folder)
    save(folder/'pairs.csv',rows)
    save(folder/'summary.csv',list(summarize(rows).values()))
