"""Freeze all decisions, then measure each matched treatment independently."""
from pathlib import Path
import sys,csv,subprocess,hashlib,itertools
root=Path(sys.argv[1]).resolve()
from cases import groups as batches
stage=sys.argv[2]
assert stage in ('screen','confirm')
groups=batches(stage)
binary='screen' if stage=='screen' else 'hybrid'
import os
Path(stage).mkdir(exist_ok=True)
os.chdir(stage)
jobs=[j for group in groups for j in group]
base=[str(root/binary),str(root)]
def args(group,mode):
    return base+[s for j in group for s in (j,'hybrid-'+stage+'-'+mode)]
def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(path,data):
    p=Path(path);temp=p.with_suffix('.tmp')
    temp.write_text(data);temp.replace(p)
def record():
    plan=subprocess.check_output(args(jobs,'freeze'),text=True)
    save('fixed.csv','job,policy,source,lanes,order,sm,total,unit,depth\n'+plan)
    files=['fixed.csv','../../app.cu','../../hybrid/streams.cuh','../../paired/bench.cuh',
           '../../paired/schedule.hpp','../../shared_gc/policy.hpp','../../shared_gc/splits.hpp',
           '../../dag_share/policy.hpp','../policy.hpp','../cases.py','../splits.hpp',
           '../criterion.py','../bench.cuh','../measure.py','../../../../existing_method/task_assignment.hpp']
    if stage=='confirm':
        winner=Path('../winner.txt').read_text().strip()
        chk=subprocess.check_output(base+[s for j in jobs for s in (j,'hybrid-plan')],text=True).splitlines()
        records=list(csv.DictReader(open("fixed.csv")))
        assert len(chk)==len(jobs)
        for j,line in zip(jobs,chk):
            r,=[r for r in records if r['job']==j and r['policy']==winner]
            assert line==f"{j},lanes={r['lanes']},main=shared,workers={r['sm']},rule={winner}"
        save('default.txt','\n'.join(chk)+'\n')
        files+=['default.txt','../winner.txt','../selected.hpp','../screen/ranking.csv']
    save('inputs.sha256',''.join(f'{digest(root/p)}  {p}\n' for p in ('wh.bin','mt.bin','lm.bin','qw.bin',binary)))
    files.append('inputs.sha256')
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
if 'plan' in sys.argv:
    if any(Path("raw").glob("*.csv*")):raise SystemExit("use a fresh raw directory before freezing")
    record()
subprocess.run(['sha256sum','--check','--quiet',str(Path('inputs.sha256').resolve())],cwd=root,check=True)
subprocess.run(['sha256sum','--check','--quiet','fixed.sha256'],check=True)
for mode in ['time','profile','life']:
    if mode not in sys.argv:continue
    for group in groups:
        if mode=='life' and group[0][:2] not in ('wh','tm','tl'):continue
        p=Path('raw')/f'{group[0]}_{mode}.csv'
        p.parent.mkdir(exist_ok=True)
        if p.exists() or Path(str(p)+'.gz').exists():continue
        print(mode,group[0],flush=True)
        if mode!='profile':
            run=subprocess.run(args(group,mode),text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            if run.returncode:print(run.stderr,file=sys.stderr);run.check_returncode()
            save(p.with_suffix('.log'),run.stderr);save(p,run.stdout)
        else:save(p,profile(group))
