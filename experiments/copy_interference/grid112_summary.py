"""Verify and aggregate the three 112-block modes used on P9 and P10."""
import csv
from pathlib import Path
from statistics import median
import numpy as np

out=Path(__file__).resolve().parents[2]/'results/copy_interference/grid112'
sizes=[8,12,14,16,20,24,26,28,32]
cases=[('plain','serial'),('plain','parallel'),('gc','parallel')]
def save(name,rows):
    with (out/name).open('w') as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

def key(r):
    return int(r['mib']),r['config'],r['mode'],int(r['round'])

def validate(rows,n):
    assert len(rows)==len(sizes)*len(cases)*n
    assert set(map(key,rows))=={(s,c,m,k) for s in sizes for c,m in cases for k in range(n)}
    for r in rows:
        assert r['reps']=='32'
        assert (r['blocks_a'],r['blocks_b'])==('112','112')
        a,b,t,o,sa,sb=[float(r[k+'_us']) for k in ['a','b','total','overlap','start_a','start_b']]
        assert abs(t-(max(a+sa,b+sb)-min(sa,sb)))<.004,r
        assert abs(o-max(0,min(a+sa,b+sb)-max(sa,sb)))<.004,r
        if r['mode']=='serial':assert o==0 and sa+a<=sb+.004,r
        else:assert o>0,r

times=list(csv.DictReader((out/'timing.csv').open()))
validate(times,51)
t={key(r):r for r in times}
log=(out/'ncu.log').read_text().splitlines()
labels=list(csv.DictReader(s for s in log if s.startswith(('config,','plain,','gc,'))))
labels=[r for r in labels if r['config']!='config']
ranges=list(csv.DictReader(s for s in log if s.startswith('"')))[1:]
n=len(ranges)
assert n==len(sizes)*len(cases)*3 and len(labels)%n==0 and len(labels)>=n
for start in range(0,len(labels),n):
    validate(labels[start:start+n],3)
    assert list(map(key,labels[start:start+n]))==list(map(key,labels[:n]))
counts=[]
for i,(l,c) in enumerate(zip(labels,ranges)):
    assert int(c['ID'])==i and c['Kernel Name']=='range'
    row={k:l[k] for k in ['mib','config','mode','round']}
    hits,misses=[int(c['lts__t_sectors_op_read_lookup_'+metric+'.sum']) for metric in ['hit','miss']]
    row.update(hits=hits,misses=misses,l2_read_pct=100*hits/(hits+misses),
               dram_read_mib=int(c['dram__bytes_read.sum'])/2**20,dram_write_mib=int(c['dram__bytes_write.sum'])/2**20,
               min_overlap_us=min(float(r['overlap_us']) for r in labels[i::n]))
    counts.append(row)
save('counters.csv',counts)
c={key(r):r for r in counts}
rng=np.random.default_rng(1847)
summaries=[]
for size in sizes:
    row=dict(mib=size)
    pairs=rng.integers(0,51,(5000,51))
    durations={}
    for cfg,mode in cases:
        tag=cfg+'_'+mode
        for metric in ['total_us','a_us','b_us','overlap_us']:
            values=np.array([float(t[size,cfg,mode,k][metric]) for k in range(51)])
            row[tag+'_'+metric]=np.median(values)
            if metric=='total_us':durations[tag]=values
            if metric=='overlap_us':row[tag+'_overlap_count']=int((values>0).sum())
        for metric in ['l2_read_pct','dram_read_mib','dram_write_mib']:
            row[tag+'_'+metric]=median(c[size,cfg,mode,k][metric] for k in range(3))
    for name,base,test in [('primary','plain_serial','gc_parallel'),
                           ('only_gc','plain_parallel','gc_parallel'),
                           ('only_parallel','plain_serial','plain_parallel')]:
        a,b=durations[base],durations[test]
        row[name+'_speedup']=np.median(a)/np.median(b)
        row[name+'_change_pct']=100*(np.median(b)/np.median(a)-1)
        boot=100*(np.median(b[pairs],axis=1)/np.median(a[pairs],axis=1)-1)
        row[name+'_lo'],row[name+'_hi']=np.percentile(boot,[2.5,97.5])
        row[name+'_faster_rounds']=int((a>b).sum())
    summaries.append({k:round(v,6) for k,v in row.items()})
save('summary.csv',summaries)
