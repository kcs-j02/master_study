from pathlib import Path
import subprocess,sys,csv,hashlib
root,public=[Path(x).resolve() for x in sys.argv[1:3]]
raw=Path('raw');raw.mkdir(exist_ok=True)
stg={m:Path(f'../../../benchmarks/KESCO/BENCHMARK_{n}/{n}.stg').resolve() for m,n in [('image','image_processing'),('ml','machine_learning')]}
groups=[['image'],['ml'],['flow']]+[[t+'_'+s for s in 'abcdefghijklmnop'] for t in 'wh tm tl mt mx lm qw'.split()]
def cmd(g,mode):
    if g[0]=='flow':return [str(root/'static_flow'),'flow',mode,str(public/'Samples/5_Domain_Specific/HSOpticalFlow/data')]
    if g[0] in stg:return [str(root/'static_kesco'),g[0],mode,str(stg[g[0]])]
    return [str(root/'static_outputs'),str(root)]+[x for j in g for x in (j,mode)]
def get(args):
    p=subprocess.run(args,capture_output=True,text=True)
    if p.returncode:
        print(p.stderr[-900:],p.stdout[-540:])
        p.check_returncode()
    return p
def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,s):
    p=Path(p);tmp=p.with_suffix('.tmp')
    tmp.write_text(s);tmp.replace(p)
def read(p):
    with open(p) as f:return list(csv.DictReader(f))
def hashes(files):return ''.join(f'{digest(p)}  {p}\n' for p in files)
subprocess.run(['sha256sum','--quiet','-c',str(Path('../../public_apps/inputs.sha256').resolve())],cwd=public,check=True)
for line in Path('../wave_validation/inputs.sha256').read_text().splitlines():
    h,f=line.split()
    if f!='hybrid':assert digest(root/f)==h
if 'plan' in sys.argv:
    assert not list(raw.glob('*.csv'))
    save('plans.csv','job,method,source,k,rank,regular,sm,tasks,waits,lanes\n'+''.join(get(cmd(g,'plan')).stdout for g in groups))
    old={(r['job'],r['policy']):r for r in read('../wave_validation/fixed.csv')}
    plans={(r['job'],r['method']):r for r in read('plans.csv')}
    assert len(plans)==460
    for group in groups:
        for j in group:
            for a,b in [('base','gc'),('priority','both')]:
                x,y=plans[j,a],plans[j,b]
                assert x['sm']=='0' and y['sm']=='56'
                assert all(x[k]==y[k] for k in ['lanes','waits','regular','tasks','k'])
                if len(group)>1:
                    assert x['lanes']==old[j,'off']['lanes']==old[j,'half']['lanes']
                    assert (x['source'],y['source'])==('base','gc')
    save('binaries.sha256',''.join(f'{digest(root/f)}  {f}\n' for f in ['static_outputs','static_flow','static_kesco','wh.bin','mt.bin','lm.bin','qw.bin','kernels.cuh']))
    files=['plans.csv','binaries.sha256','build.py','bench.cuh','policy.hpp','kesco.cu','../app.cu','../hybrid/streams.cuh','../shared_gc/policy.hpp','../../public_apps/flow.cu','../../public_apps/inputs.sha256','../../../existing_method/task_assignment.hpp','../../../benchmarks/common/kesco_benchmark_kernels.cuh']
    files+=[str(p.relative_to(Path.cwd().parents[2])) for p in stg.values()]
    files=[('../../../'+p if p.startswith('benchmarks/') else p) for p in files]
    save('fixed.sha256',hashes(files))
    print('Verified 115 DAGs, 460 plans',flush=True)
subprocess.run(['sha256sum','--quiet','-c','fixed.sha256'],check=True)
subprocess.run(['sha256sum','--quiet','-c',str(Path('binaries.sha256').resolve())],cwd=root,check=True)
spec=read('plans.csv')
def profile(g,expected):
    args='ncu --replay-mode app-range --clock-control none --cache-control none --metrics lts__t_sectors_lookup_hit.sum,lts__t_sectors_lookup_miss.sum,dram__bytes_read.sum --csv --page raw --print-units base'.split()
    lines=get(args+cmd(g,'counters')).stdout.splitlines()
    data=list(csv.DictReader(x for x in lines if x.startswith('"')))[1:]
    labels=[x for x in lines if x.split(',')[0] in g]
    n=3*len(expected)
    assert len(data)==n and labels and labels==labels[:n]*(len(labels)//n),(len(data),n,len(labels))
    assert set(labels)=={f'{j},{m},{i}' for j,m in expected for i in range(3)}
    result=[]
    for i,r in enumerate(data):
        assert r['Kernel Name']=='range' and int(r['ID'])==i
        values=[int(r[k+'.sum']) for k in ('lts__t_sectors_lookup_hit','lts__t_sectors_lookup_miss','dram__bytes_read')]
        assert min(values)>0
        result.append(labels[i]+','+','.join(map(str,values)))
    return '\n'.join(result)+'\n'
for g in groups:
    if 'outputs' in sys.argv and len(g)==1:continue
    if 'joins' in sys.argv and len(g)>1:continue
    expected={(r['job'],r['source']) for r in spec if r['job'] in g}
    for mode in ('time','profile'):
        path=raw/f'{g[0]}_{mode}.csv'
        if mode not in sys.argv or path.exists():continue
        print(mode,g[0],flush=True)
        if mode=='time':
            r=get(cmd(g,'time'))
            assert {x for x in r.stderr.splitlines() if x.endswith(',verified')}=={f'{j},{m},verified' for j,m in expected}
            lines=[s for s in r.stdout.splitlines() if tuple(s.split(',')[:2]) in expected]
            extra=[s for s in r.stdout.splitlines() if tuple(s.split(',')[:2]) not in expected]
            assert len(lines)==len(expected)*(101 if len(g)>1 else 31 if g[0]=='flow' else 21),(len(lines),extra[:4])
            r.stderr+=''.join(s+'\n' for s in extra)
            r.stdout='\n'.join(lines)+'\n'
            save(path.with_suffix('.log'),r.stderr)
            save(path,r.stdout)
        else:save(path,profile(g,expected))
