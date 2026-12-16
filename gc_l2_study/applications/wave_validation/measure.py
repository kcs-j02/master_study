"""Freeze all decisions, then measure each matched treatment independently."""
from pathlib import Path
import sys,csv,subprocess,hashlib
root=Path(sys.argv[1]).resolve()
jobs=[f'{t}_{s}' for t in ['wh','tm','tl','mt','mx','lm','qw'] for s in 'abcdefghijklmnop']
base=[str(root/'hybrid'),str(root)]
def args(group,mode):
    return base+[s for j in group for s in (j,'hybrid-check-'+mode)]
def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(path,data):
    p=Path(path);temp=p.with_suffix('.tmp')
    temp.write_text(data);temp.replace(p)
def record():
    plan=subprocess.check_output(args(jobs,'freeze'),text=True)
    save('fixed.csv','job,policy,source,rows,lanes,order,sm,vocab,active,l2,total,unit,aligned,shared,waves,rule\n'+plan)
    spec={(r['job'],r['policy']):r for r in csv.DictReader(open('fixed.csv'))}
    assert len(spec)==7*112
    old=list(csv.DictReader(open('../cache_wave/fixed.csv')))
    assert len(old)==448
    for r in old:
        current=spec[r['job'],r['policy']]
        for key in ('rows','lanes','order','sm','vocab','active','l2','total','unit','aligned','waves','source'):
            assert r[key]==current[key],(key,r,current)
        if r['policy']=='new':assert r==current
    for name,opt in [('new','hybrid-wave-plan'),('half','hybrid-half-plan')]:
        lines=subprocess.check_output(base+[w for j in jobs for w in (j,opt)],text=True).splitlines()
        assert len(lines)==len(jobs)
        for j,line in zip(jobs,lines):
            r=spec[j,name]
            suffix=("rule={rule},waves={waves},shared_chain={shared}".format(**r) if name=='new' else 'rule=half')
            assert line==f"{j},lanes={r['lanes']},main=shared,workers={r['sm']},"+suffix,(j,line)
        save(name+'.txt',chr(10).join(lines)+chr(10))
    print("Verified 448 historical plans and 224 production plans.",flush=True)
    for line in Path('../pdf_comparison/inputs.sha256').read_text().splitlines():
        h,f=line.split()
        if f!='pdf_compare':assert digest(root/f)==h
    files=['fixed.csv','new.txt','half.txt','measure.py','bench.cuh','../app.cu',
           '../hybrid/streams.cuh','../paired/schedule.hpp','../paired/bench.cuh',
           '../cache_wave/policy.hpp','../cache_wave/splits.hpp','../cache_wave/bench.cuh',
           '../sm_select/policy.hpp','../sm_select/selected.hpp','../shared_gc/policy.hpp',
           '../dag_share/policy.hpp','../cache_wave/fixed.csv','../pdf_comparison/inputs.sha256',
           '../../../existing_method/task_assignment.hpp','../../../existing_method/task_graph_construction.hpp']
    save('inputs.sha256',''.join(f'{digest(root/p)}  {p}\n' for p in ('wh.bin','mt.bin','lm.bin','qw.bin','kernels.cuh','hybrid')))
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
for mode in ['time','profile','time2','life']:
    if mode not in sys.argv:continue
    for i in range(0,len(jobs),8):
        group=jobs[i:i+8]
        p=Path('raw')/f'{group[0]}_{mode}.csv'
        p.parent.mkdir(exist_ok=True)
        if p.exists() or Path(str(p)+'.gz').exists():continue
        print(mode,group[0],flush=True)
        if mode!='profile':
            run=subprocess.run(args(group,'time' if mode=='time2' else mode),text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            if run.returncode:print(run.stderr,file=sys.stderr);run.check_returncode()
            expected_fields=5 if mode=='life' else 4
            assert run.stdout and all(len(row)==expected_fields for row in csv.reader(run.stdout.splitlines()))
            if run.stderr:save(p.with_suffix('.log'),run.stderr)
            save(p,run.stdout)
        else:save(p,profile(group))
