"""Freeze geometry-based decisions before any timing. Resume by output file."""
import csv, hashlib, os, subprocess,sys
from pathlib import Path
here=Path(__file__).resolve().parent
base=here.parents[2]/'results/gc_two_stage'
bin=Path(sys.argv[1]).resolve()
out=Path(sys.argv[2]).resolve()
out.mkdir(parents=True,exist_ok=True)
def folder(key,d):return Path(os.getenv(key,'/tmp/'+d))
model=folder('MODEL','gcapps')
samples=folder('SAMPLES','edge_public')
def commands(mode):
    yield 'ncc',[bin/'ncc','pipeline',mode]
    for j in ('llm3_1024','llm192_1024','llm255_1024','opt255_512'):
        yield j,[bin/j[:3],j,mode,samples/'debug.bin']
    yield 'bag',[bin/'bag',mode]
    yield 'kodak',[bin/'kodak','gaussian',mode,samples/'kodak.bin']
    web=folder('WEB','public_gpu_eval')
    num=folder('NUM','num_priority')
    yield 'sparse',[bin/'sparse',mode]+[x for j in ('Google','BerkStan','atmosmodd','thermal2','tmt_sym','G3_circuit','parabolic_fem') for x in (j,(web if j in ('Google','BerkStan') else num)/(j+'-0.bin'))]
    for tag in ['wh','tm','tl']:
        yield tag,[bin/'ct',model]+[v for suffix in 'abcdefghijklmnop' for v in (tag+'_'+suffix,mode)]
def get(cmd):
    r=subprocess.run(cmd,text=True,capture_output=True)
    if r.returncode:
        print(r.stderr[-1500:],r.stdout[-300:])
        r.check_returncode()
    return r
def write(name,lines):
    p=out/name
    tmp=p.with_suffix('.tmp')
    tmp.write_text('\n'.join(lines)+'\n')
    tmp.replace(p)
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
inputs={p for g,c in commands('plan') for p in c if isinstance(p,Path) and p.suffix=='.bin'}|{model/(s+'.bin') for s in ('wh','mt','lm')}
orig={Path(v).name:k for k,v in (s.split('  ') for s in (base/'fixed.sha256').read_text().splitlines())}
assert all(digest(p)==orig[p.name] for p in inputs)
assert digest(here/'blocks.cuh')==digest(bin/'blocks.cuh')
fixed=out/'locked.sha256'
files=inputs|{cmd[0] for g,cmd in commands('plan')}|{bin/'bench.cuh',here/'blocks.cuh',out/'choices.csv',out/'plans.csv',out/'layers.csv'}
frontier=os.getenv('GC_FRONTIER')=='1'
repeat=frontier or os.getenv('GC_REPEAT')=='1'
rounds=os.getenv('GC_ROUNDS')=='1'
if rounds:
    assert frontier
    sys.path.insert(0,str(here.parent/'rounds'))
    import policies
    files.update([Path(policies.__file__),bin/'sweep_streams.cuh',out/'selection.csv',out/'scores.csv'])
grid='for(int sm=-104;sm<=112;sm+=8)' if rounds else 'for(int sm=0;sm<=112;sm+=8)'
assert frontier==(grid in (bin/'bench.cuh').read_text())
assert repeat==('#include "revised.cuh"' in (bin/'bench.cuh').read_text())
if repeat:
    assert digest(here/'revised.cuh')==digest(bin/'revised.cuh')
    files.add(here/'revised.cuh')
def hashes():
    return [digest(p)+'  '+str(p) for p in sorted(files)]
if not fixed.exists():
    assert not list(out.glob('*_time.csv')) and not list(out.glob('*_profile.csv'))
    plans=['group,job,method,sm,source,k,ab,bc,steps']
    choices=['job,method,local_sm,guard_sm']
    layers=['job,method,depth,resident,total_blocks,aux_blocks']
    for g,cmd in commands('plan'):
        r=get(cmd)
        plans.extend(g+','+v for v in r.stdout.splitlines() if v.count(',')==7)
        for line in r.stderr.splitlines():
            if line.startswith('choice,'):choices.append(line[7:])
            if line.startswith('layer,'):layers.append(line[6:])
    ref={(r['job'],r['method']):r['steps'] for r in csv.DictReader((base/'plans.csv').open())}
    assert (len(choices),len(plans))==((64,1828 if rounds else 1009) if frontier else (127,568))
    if frontier:
        original={r['job']:r['guard_sm'] for r in csv.DictReader((base/'block_validation/repeat/choices.csv').open()) if r['method']=='hlf'}
        assert {r['job']:r['guard_sm'] for r in csv.DictReader(choices)}==original
    for r in csv.DictReader(plans):assert r['steps']==ref[r['job'],r['method']]
    for n,lines in [('plans',plans),('choices',choices),('layers',layers)]:write(n+'.csv',lines)
    if rounds:policies.plans(out)
    write('locked.sha256',hashes())
assert fixed.read_text().splitlines()==hashes()
plans=list(csv.DictReader((out/'plans.csv').open()))
flags='ncu --replay-mode app-range --clock-control none --cache-control none --metrics lts__t_sectors_lookup_hit.sum,lts__t_sectors_lookup_miss.sum,dram__bytes_read.sum --csv --page raw --print-units base'.split()
for mode in (['time'] if repeat and not frontier else ['time','profile']):
    if rounds and mode=='profile':
        subset=policies.profile_set(out)
        os.environ['GC_PROFILE_SET']=str(out/'profile_set.txt')
    for g,cmd in commands(mode):
        name=g+'_'+mode+'.csv'
        if (out/name).exists():continue
        print(mode,g,flush=True)
        profile=mode=='profile'
        expected={(r['job'],r['source']) for r in plans if r['group']==g and not(profile and not frontier and r['method']=='serial')}
        if rounds and profile:expected &= subset
        r=get((flags if profile else [])+cmd)
        lines=r.stdout.splitlines()
        labels=[v for v in lines if tuple(v.split(',')[:2]) in expected]
        reps=3 if profile else 51
        n=reps*len(expected)
        if profile:
            raw=list(csv.DictReader(v for v in lines if v.startswith('"')))[1:]
            assert len(raw)==n and labels==labels[:n]*(len(labels)//n),(len(raw),n,len(labels))
            assert all(d['Kernel Name']=='range' and int(d['ID'])==i for i,d in enumerate(raw))
            fields=['lts__t_sectors_lookup_hit.sum','lts__t_sectors_lookup_miss.sum','dram__bytes_read.sum']
            labels=[v+','+','.join(str(int(d[k])) for k in fields) for v,d in zip(labels,raw)]
        else:
            assert {v for v in r.stderr.splitlines() if v.startswith('verified,')}=={'verified,'+j+','+m for j,m in expected}
            write(g+'_verified.log',r.stderr.splitlines())
        assert len(labels)==n and {tuple(v.split(',')[:3]) for v in labels}=={(j,m,str(i)) for j,m in expected for i in range(reps)}
        write(name,labels)
