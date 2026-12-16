"""Freeze and check the original 784 placements before measuring on H100."""
from pathlib import Path
import csv,subprocess,hashlib,sys
root=Path(sys.argv[1]).resolve()
tags='wh tm tl mt mx lm qw'.split()
groups=[[t+'_'+s for s in 'abcdefgh'] for t in tags]
jobs=sum(groups,[])
def args(group,mode):
    return [str(root/'pdf_compare'),str(root)]+[s for j in group for s in (j,'pdf-'+mode)]
def read(p):
    with open(p) as f:return list(csv.DictReader(f))
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,data):
    p=Path(p);tmp=p.with_suffix('.tmp')
    tmp.write_text(data);tmp.replace(p)
def freeze():
    if any(Path('raw').glob('*.csv')):raise RuntimeError('use a clean copy for new measurements')
    for line in Path('../inputs.log').read_text().splitlines():
        assert sha(root/(line.split()[0]+'.bin'))==line.split()[-1]
    header='job,method,source,rows,lanes,order,sm,active,vocab,total,unit\n'
    save('fixed.csv',header+subprocess.check_output(args(jobs,'freeze'),text=True))
    new={(r['job'],r['method']):r for r in read('fixed.csv')}
    old=read('../results.csv')
    assert len(new)==896 and len(old)==784
    for r in old:
        for k in ['rows','lanes','order','sm','active','vocab']:
            assert r[k]==new[r['job'],r['method']][k],(r['job'],r['method'],k,r[k],new[r['job'],r['method']][k])
    for j in jobs:
        a,b=new[j,'half'],new[j,'grcuda']
        assert all(a[k]==b[k] for k in ['lanes','order','rows'])
        assert (a['sm'],b['sm'])==('pool56','shared')
    print('Verified input hashes, 784 PDF plans and 56 matched GC controls',flush=True)
    save('inputs.sha256',''.join(f'{sha(root/p)}  {p}\n' for p in ['wh.bin','mt.bin','lm.bin','qw.bin','kernels.cuh','pdf_compare']))
    files=['fixed.csv','inputs.sha256','build.py','bench.cuh','measure.py','../app.cu','../results.csv','../inputs.log',
           '../../methods/policy.hpp','../../joint/runner.cuh','../../joint/joint.hpp','../dag_share/policy.hpp',
           '../sm_select/policy.hpp','../sm_select/selected.hpp','../hybrid/streams.cuh','../../../paper/gc_applications_report.pdf']
    save('fixed.sha256',''.join(f'{sha(f)}  {f}\n' for f in files))
def profile(group):
    cmd='ncu --replay-mode app-range --clock-control none --cache-control none --metrics lts__t_sectors_lookup_hit.sum,lts__t_sectors_lookup_miss.sum,dram__bytes_read.sum --csv --page raw --print-units base'.split()
    result=subprocess.run(cmd+args(group,'counters'),text=True,stdout=subprocess.PIPE)
    if result.returncode:
        print(result.stdout[-1200:],file=sys.stderr)
        result.check_returncode()
    lines=result.stdout.splitlines()
    labels=[line for line in lines if line.split(',')[0] in group]
    counters=list(csv.DictReader(line for line in lines if line.startswith('"')))[1:]
    count=3*sum(r['job'] in group and r['method']==r['source'] for r in csv.DictReader(open('fixed.csv')))
    assert len(counters)==count and labels and len(labels)%count==0,(len(counters),count,len(labels))
    assert labels==labels[:count]*(len(labels)//count)
    output=[]
    for i,r in enumerate(counters):
        assert r['Kernel Name']=='range' and int(r['ID'])==i
        nums=[int(r[m+'.sum']) for m in ('lts__t_sectors_lookup_hit','lts__t_sectors_lookup_miss','dram__bytes_read')]
        assert min(nums)>0
        output.append(labels[i]+','+','.join(map(str,nums)))
    return '\n'.join(output)+'\n'
if 'plan' in sys.argv:freeze()
subprocess.run(['sha256sum','--check','--quiet',str(Path('inputs.sha256').resolve())],cwd=root,check=True)
subprocess.run(['sha256sum','--check','--quiet','fixed.sha256'],check=True)
Path('raw').mkdir(exist_ok=True)
for mode in ['time','profile']:
    if mode not in sys.argv:continue
    for group in groups:
        path=Path('raw')/f'{group[0][:2]}_{mode}.csv'
        if path.exists():continue
        print(mode,group[0],flush=True)
        if mode=='time':
            run=subprocess.run(args(group,mode),text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            if run.returncode:print(run.stderr,file=sys.stderr);run.check_returncode()
            save(path.with_suffix('.log'),run.stderr)
            save(path,run.stdout)
        else:save(path,profile(group))
