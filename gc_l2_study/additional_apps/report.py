"""Check scheduling, output verification logs and pairs, then build compact tables."""
from pathlib import Path
from csv import writer, DictReader
import sys, statistics as st
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'joint'))
import summarize as joint
joint.main()
read=joint.read
def emit(path,headers,rows):
    with open(path,'w') as f:
        w=writer(f,lineterminator='\n')
        w.writerow(headers.split())
        w.writerows(rows)
results=[]
for f in sorted(Path('.').glob('counters*/*.csv')):
    raw=list(DictReader(s for s in f.read_text().splitlines() if s.startswith('"')))
    assert len(raw)==2 and raw[1]['Kernel Name']=='range'
    hit,miss,r,w=(int(raw[1][k+'.sum']) for k in ['lts__t_sectors_lookup_hit','lts__t_sectors_lookup_miss','dram__bytes_read','dram__bytes_write'])
    name,policy=f.stem.rsplit('_',1)
    results.append([name,policy,f.parent.name,hit,miss,100*hit/(hit+miss),r/1e6,w/1e6])
emit('profile.csv','job policy run hit miss pct read_MB write_MB',results)
def stats(job,p):
    a=[row[5:] for row in results if row[:2]==[job,p]]
    return [len(a),*[round(st.median(col),5) for col in zip(*a)]] if a else [0,'','','']
summary={(r['job'],r['policy']):r for r in read('summary.csv')}
rows=[]
for r in read('effects.csv'):
    if r['selected']!='1':continue
    job=r['job']
    a,b=[summary[job,p+r['width']] for p in ('shared','joint')]
    assert int(a['n_profile'])==int(b['n_profile'])>0
    rows.append([job,r['sm'],a['n_profile'],a['l2_pct'],b['l2_pct'],a['dram_read_MB'],b['dram_read_MB'],
        summary[job,'one']['median_ms'],r['shared_ms'],r['gc_ms'],r['reduction_pct'],r['faster_trials']])
emit('comparison.csv','job sm n_profile l2_off l2_on read_off_MB read_on_MB serial_ms off_ms on_ms saving_pct wins',rows)
rows=[]
for f in sorted(Path('.').glob('controls_*.csv')):
    job=f.stem[9:]
    times={}
    log=Path(f'controls_check_{job}.log').read_text().splitlines()
    for r in read(f):
        p=r['policy']
        assert r['job']==job and p+' verified' in log
        d=times.setdefault(p,{})
        t=int(r['trial'])
        assert t not in d
        d[t]=float(r['ms'])
    base=times['shared2']
    for p in ['whole','one','shared2','sm24','sm40','sm58','sm72','sm88','sm104']:
        a=times[p]
        assert sorted(a)==list(range(101))
        q=sorted(a.values())
        rows.append([job,p,q[25],q[50],q[75],round(100*(1-q[50]/st.median(base.values())),3),
                     sum(a[i]<base[i] for i in base),*stats(job,p)])
emit('sweep.csv','job policy q1_ms median_ms q3_ms saving_pct wins n_profile l2_pct read_MB write_MB',rows)
