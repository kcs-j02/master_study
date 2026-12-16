"""Profile each full DAG separately, with CUDA range boundaries in hybrid_bench."""
import csv,io,subprocess,sys
from pathlib import Path
root=Path(sys.argv[1]); job=sys.argv[2]
args='ncu --replay-mode app-range --clock-control none --cache-control none --metrics lts__t_sectors_lookup_hit.sum,lts__t_sectors_lookup_miss.sum,dram__bytes_read.sum --csv --page raw --print-units base'.split()
result=subprocess.run(args+[str(root/'hybrid'),job,'hybrid-profile',str(root)],text=True,stdout=subprocess.PIPE)
if result.returncode:
    print(result.stdout[-1400:],file=sys.stderr)
    result.check_returncode()
lines=result.stdout.splitlines()
ranges=[r.split(',') for r in lines if r.startswith(job+',')]
data=list(csv.DictReader(line for line in lines if line.startswith('"')))[1:]
n=int(next(r['candidates'] for r in csv.DictReader(open('fixed.csv')) if r['job']==job))
assert len(data)==3*(n+1) and len(ranges)%len(data)==0 and ranges,(len(ranges),len(data),result.stdout[:380])
for i in range(0,len(ranges),len(data)):assert ranges[i:i+len(data)]==ranges[:len(data)]
out=csv.writer(sys.stdout,lineterminator='\n')
for i,r in enumerate(data):
    assert int(r['ID'])==i and r['Kernel Name']=='range'
    metrics=[int(r[m+'.sum']) for m in ['lts__t_sectors_lookup_hit','lts__t_sectors_lookup_miss','dram__bytes_read']]
    assert min(metrics)>0
    out.writerow(ranges[i]+metrics)
