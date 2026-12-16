"""Validate profiler ranges, compare L2 hits, and cross-check the original traces."""
import csv
from pathlib import Path
from statistics import median

out = Path(__file__).resolve().parents[2]/'results/copy_interference/reuse'
log = (out/'ncu.log').read_text().splitlines()
configs = ['repeat114','fresh114','once114','repeat112']
sizes = (8,12,14,16,20,24,26,28,32)
labels = [tuple(line.split(',')) for line in log if any(','+c+',' in line for c in configs) and line[0].isdigit()]
ranges = list(csv.DictReader(line for line in log if line.startswith('"')))[1:]
expected = {(str(m),c,str(k)) for m in sizes for c in configs for k in range(5)}
n = len(expected)
assert len(ranges)==n and len(labels)>=n and len(labels)%n==0
assert set(labels[:n])==expected
for i in range(0,len(labels),n):
    assert labels[:n]==labels[i:i+n]
def save(file,rows):
    with (out/file).open('w') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
data=[]
for i,((size,cfg,k),r) in enumerate(zip(labels,ranges)):
    assert int(r['ID'])==i and r['Kernel Name']=='range'
    h,m=[int(r['lts__t_sectors_op_read_lookup_'+s+'.sum']) for s in ('hit','miss')]
    data.append(dict(mib=int(size),config=cfg,trial=int(k),hit=h,miss=m,
                     hit_pct=100*h/(h+m),dram_read_mib=int(r['dram__bytes_read.sum'])/2**20))
save('counters.csv',data)
summaries=[]
for size in sizes:
    with (out.parent/'block_compare'/str(size)/'blocks.csv').open() as f:
        traces=[r for r in csv.DictReader(f) if r['config']=='split114']
    gaps=[]
    for k in range(11):
        group=[r for r in traces if int(r['round'])==k]
        first_end=min(int(r['end_ns']) for r in group if r['task']=='A')
        late=[r for r in group if r['task']=='A' and int(r['start_ns'])>=first_end]
        assert {r['block'] for r in late}=={'112','113'}
        last_other=max(int(r['end_ns']) for r in group if r not in late)
        gaps.append((max(int(r['end_ns']) for r in late)-last_other)/1000)
    kib=sum(len(range(i,size*256,114)) for i in (112,113))*4
    row=dict(mib=size,late_input_kib=kib,late_only_us_original_trace=median(gaps))
    for cfg in configs:
        group=[r for r in data if r['mib']==size and r['config']==cfg]
        for key in ('hit_pct','dram_read_mib','hit','miss'):
            row[cfg+'_'+key]=median(r[key] for r in group)
    row['repeat_minus_fresh_pt']=row['repeat114_hit_pct']-row['fresh114_hit_pct']
    row['repeat_minus_112_pt']=row['repeat114_hit_pct']-row['repeat112_hit_pct']
    summaries.append({k:round(v,6) for k,v in row.items()})
save('summary.csv',summaries)
