"""Rebuild the 32-copy full-GPU baseline and matched-grid controls."""
import csv
from pathlib import Path
from statistics import median
import numpy as np

out=Path(__file__).resolve().parents[2]/'results/copy_interference/baseline'
sizes=[8,12,14,16,20,24,26,28,32]
configs=['plain','gc','gc_grid114']
modes=['serial','parallel']
def save(name,rows):
    with (out/name).open('w') as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

def key(r):
    return int(r['mib']),r['config'],r['mode'],int(r['round'])

def validate(rows,n):
    assert len(rows)==len(sizes)*len(configs)*len(modes)*n
    assert set(map(key,rows))=={(s,c,m,k) for s in sizes for c in configs for m in modes for k in range(n)}
    for r in rows:
        assert r['reps']=='32'
        assert (r['blocks_a'],r['blocks_b'])==(('56','58') if r['config']=='gc' else ('114','114'))
        a,b,t,o,sa,sb=[float(r[k+'_us']) for k in ['a','b','total','overlap','start_a','start_b']]
        assert abs(t-(max(a+sa,b+sb)-min(sa,sb)))<.004,r
        assert abs(o-max(0,min(a+sa,b+sb)-max(sa,sb)))<.004,r
        if r['mode']=='serial':assert o==0 and sa+a<=sb+.004,r
        elif r['config']!='plain':assert o>0,r

times=list(csv.DictReader((out/'timing.csv').open()))
validate(times,51)
t={key(r):r for r in times}
log=(out/'ncu.log').read_text().splitlines()
labels=list(csv.DictReader(s for s in log if s.startswith(('config,','plain,','gc,','gc_grid114,'))))
labels=[r for r in labels if r['config']!='config']
ranges=list(csv.DictReader(s for s in log if s.startswith('"')))[1:]
n=len(ranges)
assert n==162 and len(labels)%n==0 and len(labels)>=n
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
    for cfg in configs:
        for mode in modes:
            tag=cfg+'_'+mode
            for metric in ['total_us','a_us','b_us','overlap_us']:
                values=np.array([float(t[size,cfg,mode,k][metric]) for k in range(51)])
                row[tag+'_'+metric]=np.median(values)
                if metric=='total_us':durations[tag]=values
                if metric=='overlap_us':row[tag+'_overlap_count']=int((values>0).sum())
            for metric in ['l2_read_pct','dram_read_mib','dram_write_mib']:
                row[tag+'_'+metric]=median(c[size,cfg,mode,k][metric] for k in range(3))
    for name,base,test in [('primary','plain_serial','gc_parallel'),('grid114','plain_serial','gc_grid114_parallel'),
                           ('only_gc','plain_parallel','gc_grid114_parallel'),('only_parallel','plain_serial','plain_parallel'),
                           ('within_gc','gc_serial','gc_parallel')]:
        a,b=durations[base],durations[test]
        row[name+'_speedup']=np.median(a)/np.median(b)
        row[name+'_change_pct']=100*(np.median(b)/np.median(a)-1)
        boot=100*(np.median(b[pairs],axis=1)/np.median(a[pairs],axis=1)-1)
        row[name+'_lo'],row[name+'_hi']=np.percentile(boot,[2.5,97.5])
        row[name+'_faster_rounds']=int((a>b).sum())
    summaries.append({k:round(v,6) for k,v in row.items()})
save('summary.csv',summaries)
for r in summaries:
    print(*(f'{r[k]:.2f}' for k in ('mib','primary_speedup','primary_change_pct','primary_lo','primary_hi',
        'plain_serial_l2_read_pct','gc_parallel_l2_read_pct','plain_serial_dram_read_mib','gc_parallel_dram_read_mib',
        'grid114_change_pct','only_gc_change_pct','only_parallel_change_pct','plain_parallel_overlap_count')))
