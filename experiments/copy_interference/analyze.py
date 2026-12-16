"""Rebuild tables only from recorded timings and Nsight Compute application ranges."""
import csv
from pathlib import Path
from statistics import median
import numpy as np

out=Path(__file__).resolve().parents[2]/'results/copy_interference'
def save(name,rows):
    with (out/name).open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def key(row):
    return int(row['mib']),int(row['reps']),row['mode'],int(row['round'])

def check(row):
    a,b,t,ov,sa,sb=(float(row[c]) for c in ('a_us','b_us','total_us','overlap_us','start_a_us','start_b_us'))
    if row['mode'] in ('serial','parallel'):
        assert abs(t-(max(sa+a,sb+b)-min(sa,sb))) < .002
        assert abs(ov-max(0.,min(sa+a,sb+b)-max(sa,sb))) < .002
        if row['mode']=='serial':assert ov==0 and sa+a<=sb+.002
        else:assert ov>0, row
    else:assert abs(t-(a if row['mode']=='A' else b))<.002

sizes=(8,12,14,16,20,24,26,28,32)
modes=('A','B','serial','parallel')
def expected(rounds):
    return {(s,r,m,k) for s in sizes for r in (1,32) for m in modes for k in range(rounds)}

timing=list(csv.DictReader((out/'timing.csv').open()))
assert len(timing)==len(expected(51)) and set(map(key,timing))==expected(51)
for row in timing:check(row)
t={key(row):row for row in timing}
log=(out/'ncu.log').read_text().splitlines()
labels=list(csv.DictReader(s for s in log if s.startswith('mib,') or s[:1].isdigit()))
labels=[row for row in labels if row['mib']!='mib']
counters=list(csv.DictReader(s for s in log if s.startswith('"')))[1:]
n=len(counters)
assert n==len(expected(3)) and set(map(key,labels[:n]))==expected(3)
assert list(map(key,labels))==list(map(key,labels[:n]))*(len(labels)//n)
for row in labels:check(row)
prof=[]
for i,(l,c) in enumerate(zip(labels,counters)):
    assert c['Kernel Name']=='range' and int(c['ID'])==i
    rec={k:l[k] for k in ('mib','reps','mode','round')}
    for metric in ['lts__t_sectors_op_read_lookup_hit','lts__t_sectors_op_read_lookup_miss',
                   'lts__t_sectors_lookup_hit','lts__t_sectors_lookup_miss','dram__bytes_read','dram__bytes_write']:
        rec[metric]=int(c[metric+'.sum'])
    for op,name in [('op_read_','read'),('','all')]:
        h,m=[rec['lts__t_sectors_'+op+'lookup_'+k] for k in ('hit','miss')]
        rec['l2_'+name+'_pct']=100*h/(h+m)
    rec['dram_read_mib']=rec['dram__bytes_read']/2**20
    rec['min_profile_overlap_us']=min(float(row['overlap_us']) for row in labels[i::n])
    prof.append(rec)
p={key(row):row for row in prof}
save('counters.csv',prof)
rng=np.random.default_rng(6219)
rows=[]
for reps in [1,32]:
    for size in sizes:
        def seq(mode,col):
            return np.array([float(t[size,reps,mode,k][col]) for k in range(51)])
        row=dict(mib=size,reps=reps)
        for mode in modes:
            for col in ['total_us','a_us','b_us','overlap_us']:
                if mode in ('A','B') and col!='total_us':continue
                row[mode+'_'+col]=np.median(seq(mode,col))
            for col in ['l2_read_pct','l2_all_pct','dram_read_mib']:
                row[mode+'_'+col]=median(p[size,reps,mode,k][col] for k in range(3))
        def ratio(a,b,func):
            ix=rng.integers(0,51,(5000,51))
            q=func(np.median(a[ix],axis=1)/np.median(b[ix],axis=1))
            return (func(np.median(a)/np.median(b)),*np.percentile(q,[2.5,97.5]))
        for k,vals in [('saving_pct',ratio(seq('parallel','total_us'),seq('serial','total_us'),lambda x:100*(1-x))),
                       ('a_ratio',ratio(seq('parallel','a_us'),seq('A','total_us'),lambda x:x))]:
            for suffix,x in zip(['','_lo','_hi'],vals):row[k+suffix]=x
        row['parallel_faster_rounds']=int(sum(seq('parallel','total_us')<seq('serial','total_us')))
        row['min_overlap_us']=min(seq('parallel','overlap_us'))
        rows.append({k:round(v,6) for k,v in row.items()})
save('summary.csv',rows)
for r in rows:
    print(*(f'{r[k]:.2f}' for k in ('reps','mib','serial_total_us','parallel_total_us','saving_pct','saving_pct_lo','saving_pct_hi','a_ratio','serial_l2_read_pct','parallel_l2_read_pct','serial_dram_read_mib','parallel_dram_read_mib','parallel_faster_rounds')))
