"""Measure matched GC-off/on pairs. Use a new output directory for a new run."""
from pathlib import Path
import csv,hashlib,os,sys,subprocess
root=Path(__file__).resolve().parents[3]
data=root/'results/gc_two_stage'
binary,out=map(lambda s:Path(s).resolve(),sys.argv[1:3])
out.mkdir(exist_ok=True,parents=True)
def folder(key,d):return Path(os.getenv(key,'/tmp/'+d))
model=folder('MODEL','gcapps')
samples=folder('SAMPLES','edge_public')
web=folder('WEB','public_gpu_eval')
num=folder('NUM','num_priority')
def commands(mode):
    yield 'sparse',[binary/'sparse',mode,'BerkStan',web/'BerkStan-0.bin','tmt_sym',num/'tmt_sym-0.bin']
    yield 'ncc',[binary/'ncc','pipeline',mode]
    yield 'llm',[binary/'llm','llm3_1024',mode,samples/'debug.bin']
    yield 'ct',[binary/'ct',model,'wh_l',mode,'tm_l',mode,'tl_l',mode]
def run(cmd):
    r=subprocess.run(cmd,text=True,capture_output=True)
    if r.returncode:
        print(r.stdout[-800:],r.stderr[-1500:])
        r.check_returncode()
    return r
def write(name,lines):
    p=out/name
    tmp=p.with_suffix('.tmp')
    tmp.write_text('\n'.join(lines)+'\n')
    tmp.replace(p)
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
inputs={p for g,c in commands('plan') for p in c if isinstance(p,Path) and p.suffix=='.bin'}|{model/(s+'.bin') for s in ('wh','mt','lm')}
orig={Path(v).name:k for k,v in (s.split('  ') for s in (data/'block_validation/locked.sha256').read_text().splitlines())}
assert all(digest(p)==orig[p.name] for p in inputs)
files=inputs|{cmd[0] for g,cmd in commands('plan')}|{binary/'bench.cuh',binary/'unit_cost.hpp',out/'plans.csv'}
def hashes():return [digest(p)+'  '+str(p) for p in sorted(files)]
if not (out/'locked.sha256').exists():
    assert not list(out.glob('*_time.csv')) and not list(out.glob('*_profile.csv'))
    plans=['group,job,method,sm,source,k,ab,bc,steps']
    for g,cmd in commands('plan'):
        plans.extend(g+','+v for v in run(cmd).stdout.splitlines() if v.count(',')==7)
    ref={(r['job'],r['method']):r for r in csv.DictReader((data/'adopted/placements/plans.csv').open())}
    assert len(plans)==1+7*25
    for r in csv.DictReader(plans):
        k=r['job'],r['method']
        if k in ref:
            assert r['steps']==ref[k]['steps']
            if r['method']=='hlf':assert r['sm'] in ['0',ref[k]['sm']]
    write('plans.csv',plans)
    write('locked.sha256',hashes())
assert (out/'locked.sha256').read_text().splitlines()==hashes()
plans=list(csv.DictReader((out/'plans.csv').open()))
fields=['lts__t_sectors_lookup_hit.sum','lts__t_sectors_lookup_miss.sum','dram__bytes_read.sum']
flags=('ncu --replay-mode app-range --clock-control none --cache-control none --metrics '+','.join(fields)+' --csv --page raw --print-units base').split()
for mode in ['time','profile']:
    for g,cmd in commands(mode):
        name=g+'_'+mode+'.csv'
        if (out/name).exists():continue
        profile=mode=='profile'
        expected={(r['job'],r['source']) for r in plans if r['group']==g and not(profile and r['method']=='serial')}
        print(mode,g,len(expected),'distinct plans',flush=True)
        r=run((flags if profile else [])+cmd)
        lines=r.stdout.splitlines()
        labels=[v for v in lines if tuple(v.split(',')[:2]) in expected]
        reps=3 if profile else 51
        n=reps*len(expected)
        if profile:
            raw=list(csv.DictReader(v for v in lines if v.startswith('"')))[1:]
            assert len(raw)==n and labels==labels[:n]*(len(labels)//n),(len(raw),n,len(labels))
            assert all(d['Kernel Name']=='range' and int(d['ID'])==i for i,d in enumerate(raw))
            labels=[v+','+','.join(str(int(d[k])) for k in fields) for v,d in zip(labels,raw)]
        else:
            assert {v for v in r.stderr.splitlines() if v.startswith('verified,')}=={'verified,'+j+','+m for j,m in expected}
            write(g+'_verified.log',r.stderr.splitlines())
        assert len(labels)==n and {tuple(v.split(',')[:3]) for v in labels}=={(j,m,str(i)) for j,m in expected for i in range(reps)}
        write(name,labels)
