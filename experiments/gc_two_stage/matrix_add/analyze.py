"""Summarize unprofiled event times and distinct Nsight Compute app ranges."""
from pathlib import Path
from collections import defaultdict
from statistics import median,quantiles
import csv,sys
out=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[3]/'results/gc_two_stage/matrix_add'
def save(name,rows):
    with (out/name).open('w') as f:
        w=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
def key(r):return tuple(int(r[k]) for k in ('side','reps','b_sm'))
def label(r):return (*key(r),int(r['round']),r['first'])
conditions=[(n,r,w) for n in [1024,1536,2048,3072] for r in (1,32) for w in (0,56,64,8)]
def validate(rows,rounds):
    expected={(*k,i,'AB'[i%2]) for k in conditions for i in range(rounds)}
    assert len(rows)==len(expected) and {label(r) for r in rows}==expected
    assert all(0<float(r['overlap_us'])<=min(float(r['a_us']),float(r['b_us']))+.001 for r in rows)
def group(rows):
    g=defaultdict(list)
    for r in rows:g[key(r)].append(r)
    return g
timing=list(csv.DictReader((out/'time.csv').read_text().splitlines()))
validate(timing,52)
log=(out/'ncu.log').read_text().splitlines()
assert not any('==ERROR==' in l for l in log)
bench=[l for l in log if l.startswith('side,') or l[:1].isdigit()]
runs=[i for i,l in enumerate(bench) if l.startswith('side,')]+[len(bench)]
passes=[list(csv.DictReader(bench[i:j])) for i,j in zip(runs,runs[1:])]
for rows in passes:
    validate(rows,6)
    assert list(map(label,rows))==list(map(label,passes[0]))
assert (out/'device.log').read_text().count('verified both')==8
assert (out/'profile.log').read_text().count('verified both')==8*len(passes)
raw=list(csv.DictReader(l for l in log if l.startswith('"')))[1:]
assert len(raw)==len(passes[0])
counters=[]
for i,(labelrow,r) in enumerate(zip(passes[0],raw)):
    assert int(r['ID'])==i and r['Kernel Name']=='range'
    def hit(prefix):
        hits=int(r[prefix+'hit.sum'])
        return 100*hits/(hits+int(r[prefix+'miss.sum']))
    c={k:labelrow[k] for k in ['side','reps','b_sm','round','first']}
    c.update(l2_pct=hit('lts__t_sectors_lookup_'),read_l2_pct=hit('lts__t_sectors_op_read_lookup_'),
             read_MB=int(r['dram__bytes_read.sum'])/1e6,write_MB=int(r['dram__bytes_write.sum'])/1e6,
             blocks=int(r['sm__ctas_launched.sum']),max_blocks=int(r['sm__ctas_launched.max']),
             max_cycles=int(r['sm__cycles_active.max']),instructions=int(r['sm__inst_executed.sum']))
    assert c['blocks']==1024
    counters.append(c)
save('counters.csv',counters)
times,stats=group(timing),group(counters)
summary=[]
for k in conditions:
    n,reps,w=k
    row=dict(side=n,reps=reps,b_sm=w)
    for fld in ['a_us','b_us','total_us','overlap_us']:
        values=[float(r[fld]) for r in times[k]]
        row[fld]=median(values)
        if fld=='total_us':
            q=quantiles(values,n=4,method='inclusive')
            row.update(q25_us=q[0],q75_us=q[2])
    for fld in list(counters[0])[5:]:row[fld]=median(r[fld] for r in stats[k])
    summary.append(row)
save('summary.csv',summary)
for r in summary:
    print(*(round(r[k],2) for k in ['side','reps','b_sm','l2_pct','read_l2_pct','read_MB','max_blocks','max_cycles','a_us','b_us','total_us']))
