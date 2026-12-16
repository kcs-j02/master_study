"""Check the separate event, trace and app-range measurements and publish their medians."""
import csv
import sys
from pathlib import Path
from statistics import median

out = Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[3]/'results/gc_two_stage/matrix_add/boundary'
keys = ('a','b_blocks','b_sm')
solo = (1,0,0)
conditions = [(a,b,56) for a in [0,1] for b in [440,448,449,456,512]]
conditions += [solo,(1,512,0),(1,512,64),(1,512,8)]

def key(r):
    return tuple(int(r[k]) for k in keys)

def check(rows, rounds, trace=False):
    expected = {(*c,i) for c in conditions if not trace or c!=solo for i in range(rounds)}
    labels = [(*key(r),int(r['round'])) for r in rows]
    assert len(rows)==len(expected) and set(labels)==expected
    for r in rows:
        a,b,w=key(r)
        assert r['first']==('B' if not a else 'A' if not b else 'AB'[int(r['round'])%2])
        if trace:
            assert 0<int(r['sm_used'])<=(w or 114) and float(r['start_span_us'])>=0
            assert max(0,b-8*(w or 114))<=int(r['late'])<b
        elif a and b:
            assert 0<float(r['overlap_us'])<=min(float(r['a_us']),float(r['b_us']))+.001
    return labels

def save(name,rows):
    with (out/name).open('w') as f:
        w=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

timing=list(csv.DictReader((out/'time.csv').read_text().splitlines()))
traces=list(csv.DictReader((out/'trace.csv').read_text().splitlines()))
check(timing,52)
check(traces,24,True)
log=(out/'ncu.log').read_text().splitlines()
assert not any('==ERROR==' in line for line in log)
lines=[l for l in log if l.startswith('a,b_blocks,') or l[:1].isdigit()]
starts=[i for i,l in enumerate(lines) if l.startswith('a,b_blocks,')]+[len(lines)]
passes=[list(csv.DictReader(lines[i:j])) for i,j in zip(starts,starts[1:])]
for mode,n,count in [('time',14,1),('trace',13,1),('profile',14,len(passes))]:
    text=(out/(mode+'.log')).read_text()
    assert text.count('verified all outputs for %d settings'%n)==count
    assert text.count('sm=114 resident=8 traced=8')==count
labels=check(passes[0],6)
assert all(check(p,6)==labels for p in passes[1:])
raw=list(csv.DictReader(l for l in log if l.startswith('"')))[1:]
assert len(raw)==len(labels)
counters=[]
for i,(r,t) in enumerate(zip(raw,passes[0])):
    assert int(r['ID'])==i and r['Kernel Name']=='range'
    a,b,w=key(t)
    assert int(r['sm__ctas_launched.sum'])==512*a+b
    h,m,rh,rm=[int(r['lts__t_sectors_'+suffix+'.sum']) for suffix in
               ('lookup_hit','lookup_miss','op_read_lookup_hit','op_read_lookup_miss')]
    c={k:t[k] for k in (*keys,'round','first')}
    c.update(l2_pct=100*h/(h+m),read_l2_pct=100*rh/(rh+rm),lookups=h+m,read_misses=rm,
             read_MB=int(r['dram__bytes_read.sum'])/1e6,max_cycles=int(r['sm__cycles_active.max']),
             max_blocks=int(r['sm__ctas_launched.max']),instructions=int(r['sm__inst_executed.sum']))
    counters.append(c)
save('counters.csv',counters)
results=[]
for cond in conditions:
    row=dict(zip(keys,cond))
    a,b,w=cond
    row['b_capacity']=8*(w or 114) if b else 0
    row['b_rounds']=(b+row['b_capacity']-1)//row['b_capacity'] if b else 0
    row['gpu_rounds']=(512*a+b+911)//912
    for data in [timing,traces,counters]:
        for field in list(data[0])[5:]:
            v=[float(r[field]) for r in data if key(r)==cond]
            row[field]=median(v) if v else ''
    for first in 'AB':
        values=[float(r['total_us']) for r in timing if key(r)==cond and r['first']==first]
        row['first_'+first+'_us']=median(values) if values else ''
    results.append(row)
save('summary.csv',results)
print('Verified %d times, %d traces, %d NCU ranges and %d cases.'%
      (len(timing),len(traces),len(counters),len(results)))
