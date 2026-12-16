"""Freeze all decisions, then measure each matched treatment independently."""
from pathlib import Path
import sys,csv,subprocess,hashlib,itertools
root=Path(sys.argv[1]).resolve()
jobs=[f'{t}_{s}' for t in ['wh','tm','tl','mt','mx','lm','qw'] for s in 'abcdefgh']
base=[str(root/'hybrid'),str(root)]
def args(group,mode):
    return base+[s for j in group for s in (j,'hybrid-'+mode)]
def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(path,data):
    p=Path(path);temp=p.with_suffix('.tmp')
    temp.write_text(data);temp.replace(p)
def record():
    from sys import path
    path.insert(0,str(Path(__file__).resolve().parents[3]/'nimble_dag_compare'))
    from scheduler import schedule
    plan=subprocess.check_output(args(jobs,'freeze'),text=True)
    save('fixed.csv','job,scheduler,policy,source,rows,lanes,order,peak,sm,vocab,active,l2,unit,aligned,budget\n'+plan)
    match=['job,nimble_lanes,existing_lanes,waits']
    for r in csv.DictReader(open('fixed.csv')):
        if r['policy']!='selected' or r['scheduler']!='existing':continue
        n=len(r['rows'].split('/'))
        streams,waits=schedule(n*2,[(i,n+i) for i in range(n)])
        lanes='/'.join(map(str,streams))
        assert not waits and lanes==r['lanes']
        match.append(f"{r['job']},{lanes},{r['lanes']},{len(waits)}")
    assert len(match)==len(jobs)+1
    save('matching.csv','\n'.join(match)+'\n')
    files=['fixed.csv','matching.csv','../app.cu','../hybrid/streams.cuh','../hybrid/bench.cuh','schedule.hpp','bench.cuh',
           '../../../existing_method/task_assignment.hpp','../../../nimble_dag_compare/scheduler.py']
    save('fixed.sha256',''.join(f'{digest(p)}  {p}\n' for p in files))
def profile(group):
    cmd='ncu --replay-mode app-range --clock-control none --cache-control none --metrics lts__t_sectors_lookup_hit.sum,lts__t_sectors_lookup_miss.sum,dram__bytes_read.sum --csv --page raw --print-units base'.split()
    result=subprocess.run(cmd+args(group,'counters'),text=True,stdout=subprocess.PIPE)
    if result.returncode:
        print(result.stdout[-1200:],file=sys.stderr)
        result.check_returncode()
    lines=result.stdout.splitlines()
    labels=[line for line in lines if line.split(',')[0] in group]
    counters=list(csv.DictReader(line for line in lines if line.startswith('"')))[1:]
    count=3*sum(r['job'] in group and r['policy']==r['source'] for r in csv.DictReader(open('fixed.csv')))
    assert len(counters)==count and labels and len(labels)%count==0,(len(counters),count,len(labels))
    assert labels==labels[:count]*(len(labels)//count)
    output=[]
    for i,r in enumerate(counters):
        assert r['Kernel Name']=='range' and int(r['ID'])==i
        nums=[int(r[m+'.sum']) for m in ('lts__t_sectors_lookup_hit','lts__t_sectors_lookup_miss','dram__bytes_read')]
        assert min(nums)>0
        output.append(labels[i]+','+','.join(map(str,nums)))
    return '\n'.join(output)+'\n'
if 'plan' in sys.argv:record()
subprocess.run(['sha256sum','--check','--quiet','fixed.sha256'],check=True)
for mode in ['time','profile']:
    if mode not in sys.argv:continue
    for i in range(0,len(jobs),8):
        group=jobs[i:i+8]
        p=Path('raw')/f'{group[0][:2]}_{mode}.csv'
        p.parent.mkdir(exist_ok=True)
        if p.exists() or Path(str(p)+'.gz').exists():continue
        print(mode,group[0],flush=True)
        if mode=='time':
            run=subprocess.run(args(group,'pair'),text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            if run.returncode:print(run.stderr,file=sys.stderr);run.check_returncode()
            save(p.with_suffix('.log'),run.stderr);save(p,run.stdout)
        else:save(p,profile(group))
