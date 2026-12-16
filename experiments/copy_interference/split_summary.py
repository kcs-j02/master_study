"""Summarize same-split comparisons. CUDA timings and NCU counters are separate runs."""
import csv
from pathlib import Path
from statistics import median
import numpy as np

out=Path(__file__).resolve().parents[2]/'results/copy_interference/sm'
def write(name,rows):
    with (out/name).open('w') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)

def key(row):
    return int(row['sm_a']),int(row['reps']),row['mode'],int(row['round'])

def check(row):
    assert int(row['sm_a'])+int(row['sm_b'])==114 and row['mib']=='16'
    t,u,total,o,a,b=[float(row[k+'_us']) for k in ('a','b','total','overlap','start_a','start_b')]
    assert abs(total-(max(a+t,b+u)-min(a,b)))<.004,row
    assert abs(o-max(0,min(a+t,b+u)-max(a,b)))<.004,row
    assert (a+t<=b+.004 and o==0) if row['mode']=='serial' else o>0,row

splits=range(8,105,8)
modes=['serial','parallel']
def expected(n):
    return {(sm,r,m,k) for sm in splits for r in (1,32) for m in modes for k in range(n)}

timing=list(csv.DictReader((out/'timing.csv').open()))
assert len(timing)==len(expected(51)) and set(map(key,timing))==expected(51)
t={key(r):r for r in timing}
lines=(out/'ncu.log').read_text().splitlines()
ranges=list(csv.DictReader(s for s in lines if s.startswith('"')))[1:]
labels=list(csv.DictReader(s for s in lines if s.startswith('sm_a,') or s[:1].isdigit()))
labels=[r for r in labels if r['sm_a']!='sm_a']
n=len(ranges)
assert n==len(expected(3)) and set(map(key,labels[:n]))==expected(3)
assert list(map(key,labels))==list(map(key,labels[:n]))*(len(labels)//n)
for row in labels+timing:check(row)
metrics=[]
for i,(ev,c) in enumerate(zip(labels,ranges)):
    assert c['Kernel Name']=='range' and int(c['ID'])==i
    row={k:ev[k] for k in ('sm_a','sm_b','mib','reps','mode','round')}
    hit,miss=[int(c['lts__t_sectors_op_read_lookup_'+k+'.sum']) for k in ('hit','miss')]
    row.update(hits=hit,misses=miss,l2_read_pct=hit*100/(hit+miss),
               dram_read_mib=int(c['dram__bytes_read.sum'])/2**20,
               dram_write_mib=int(c['dram__bytes_write.sum'])/2**20,
               min_overlap_us=min(float(r['overlap_us']) for r in labels[i::n]))
    metrics.append(row)
write('counters.csv',metrics)
profile={key(r):r for r in metrics}
rng=np.random.default_rng(1847)
rows=[]
for reps in (1,32):
    for sm in splits:
        row=dict(sm_a=sm,sm_b=114-sm,mib=16,reps=reps)
        ix=rng.integers(0,51,(5000,51))
        for item in ('total','a','b'):
            col=item+'_us'
            serial,parallel=[np.array([float(t[sm,reps,m,k][col]) for k in range(51)]) for m in modes]
            row['serial_'+col]=np.median(serial)
            row['parallel_'+col]=np.median(parallel)
            ratios=np.median(serial[ix],axis=1)/np.median(parallel[ix],axis=1)
            row[item+'_speedup']=np.median(serial)/np.median(parallel)
            row[item+'_lo'],row[item+'_hi']=np.percentile(ratios,[2.5,97.5])
        for m in modes:
            for col in ('l2_read_pct','dram_read_mib','dram_write_mib'):
                row[m+'_'+col]=median(profile[sm,reps,m,k][col] for k in range(3))
        row['overlap_us']=median(float(t[sm,reps,'parallel',k]['overlap_us']) for k in range(51))
        rows.append({k:round(v,6) for k,v in row.items()})
write('summary.csv',rows)
for row in rows:
    print(row['reps'],row['sm_a'],*(f'{row[k]:.2f}' for k in ['total_speedup','total_lo','total_hi','serial_l2_read_pct','parallel_l2_read_pct','serial_dram_read_mib','parallel_dram_read_mib']))

# Diagnostic binary: sum block times on the same physical SM, excluding launch gaps.
from collections import defaultdict
blocks=defaultdict(dict)
windows=defaultdict(list)
owners={}
with (out/'blocks.csv').open() as fd:
    for rec in csv.DictReader(fd):
        sm,reps,k,part,start,stop=[int(rec[c]) for c in ['sm','reps','round','pass','start_ns','stop_ns']]
        task=rec['task']
        assert rec['sm']==rec['end_sm'] and stop>start
        assert owners.setdefault(sm,task)==task
        batch=blocks[sm,reps,rec['mode'],k]
        assert part not in batch
        batch[part]=stop-start
        windows[reps,rec['mode'],k,task].append((start,stop))
assert len(owners)==114 and list(owners.values()).count('A')==56
assert len(blocks)==114*2*2*51
for reps in (1,32):
    for k in range(51):
        for mode in modes:
            a,b=[windows[reps,mode,k,j] for j in ('A','B')]
            assert (max(z for _,z in a) <= min(z for z,_ in b)) if mode=='serial' else (min(max(z for _,z in w) for w in (a,b)) > max(min(z for z,_ in w) for w in (a,b)))
phys=[]
for sm in sorted(owners):
    row={'sm':sm,'task':owners[sm]}
    for reps in (1,32):
        for mode in modes:
            spans=[blocks[sm,reps,mode,k] for k in range(51)]
            assert all(set(s)==({0,1} if reps==1 else {0}) for s in spans)
            row[f'{mode}_{reps}_us']=median(sum(s.values()) for s in spans)/1000
        row[f'speedup_{reps}']=row[f'serial_{reps}_us']/row[f'parallel_{reps}_us']
    phys.append(row)
write('physical.csv',phys)
for reps in (1,32):
    for task in 'AB':
        v=[r[f'speedup_{reps}'] for r in phys if r['task']==task]
        print(reps,task,len(v),min(v),median(v),max(v))
