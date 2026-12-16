from pathlib import Path
import csv,hashlib,os,subprocess,sys
def folder(k,d):return Path(os.getenv(k,'/tmp/'+d)).resolve()
pub=folder('SAMPLES','edge_public')
web=folder('WEB','public_gpu_eval')
num=folder('NUM','num_priority')
ct=folder('MODEL','gcapps')
bin=folder('TWO_BIN','gctwo')
out=Path(os.getenv('TWO_OUT','../../results/gc_two_stage')).resolve()
extra='extra' in sys.argv
if extra:
    bin=bin/'extra'
    out=out/'extra'
out.mkdir(exist_ok=True,parents=True)
webs=['Google','BerkStan']
nums=['atmosmodd','thermal2','tmt_sym','G3_circuit','parabolic_fem']
def commands(mode):
    yield 'sparse',[bin/'sparse',mode]+[v for j in webs+nums for v in (j,(web if j in webs else num)/(j+'-0.bin'))]
    yield 'ncc',[bin/'ncc','pipeline',mode]
    yield 'kodak',[bin/'kodak','gaussian',mode,pub/'kodak.bin']
    yield 'bag',[bin/'bag',mode]
    for j in ['llm192_1024','llm3_1024','llm255_1024','opt255_512']:
        yield j,[bin/j[:3],j,mode,pub/'debug.bin']
    for tag in ['wh','tm','tl']:
        yield tag,[bin/'ct',ct]+[v for suffix in 'abcdefghijklmnop' for v in (tag+'_'+suffix,mode)]
def get(args):
    p=subprocess.run(args,capture_output=True,text=True)
    if p.returncode:
        print(p.stderr[-700:],p.stdout[-300:],flush=True)
        p.check_returncode()
    return p
def write(path,s):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(s);tmp.replace(path)
def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
paths=[cmd[0] for j,cmd in commands('plan')]+[p for j,cmd in commands('plan') for p in cmd if isinstance(p,Path) and p.suffix=='.bin']
paths+=[ct/i for i in ('wh.bin','mt.bin','lm.bin','kernels.cuh')]+[pub/'llm_kernels.cuh',Path('bench.cuh'),Path('policy.hpp'),Path('sparse.cu'),Path('bag.cu'),Path('build.py')]
if extra:paths += [bin/'extra.cuh',Path('nimble.hpp'),Path('supplement.py')]
hashes=''.join(digest(p)+'  '+str(p)+'\n' for p in sorted(set(paths)))
def profile(cmd,expected):
    flags='ncu --replay-mode app-range --clock-control none --cache-control none --metrics lts__t_sectors_lookup_hit.sum,lts__t_sectors_lookup_miss.sum,dram__bytes_read.sum --csv --page raw --print-units base'.split()
    lines=get(flags+cmd).stdout.splitlines()
    data=list(csv.DictReader(s for s in lines if s.startswith('"')))[1:]
    labels=[s for s in lines if tuple(s.split(',')[:2]) in expected]
    n=3*len(expected)
    assert len(data)==n and labels and labels==labels[:n]*(len(labels)//n),(len(data),n,len(labels),lines[-1][:70])
    assert set(labels)=={f'{j},{m},{i}' for j,m in expected for i in range(3)}
    result=[]
    for i,r in enumerate(data):
        assert r['Kernel Name']=='range' and int(r['ID'])==i
        values=[int(r[k+'.sum']) for k in ('lts__t_sectors_lookup_hit','lts__t_sectors_lookup_miss','dram__bytes_read')]
        assert min(values)>0
        result.append(labels[i]+','+','.join(map(str,values)))
    return '\n'.join(result)+'\n'
fixed=out/'fixed.sha256'
if 'plan' in sys.argv:
    assert not list(out.glob('*_time.csv'))
    rows=['group,job,method,sm,source,k,ab,bc,steps']
    for key,cmd in commands('plan'):
        p=get(cmd)
        rows.extend(key+','+line for line in p.stdout.splitlines() if line.count(',')==7)
    write(out/'plans.csv','\n'.join(rows)+'\n')
    write(fixed,hashes+digest(out/'plans.csv')+'  plans.csv\n')
assert fixed.read_text()==hashes+digest(out/'plans.csv')+'  plans.csv\n'
plans=list(csv.DictReader(open(out/'plans.csv')))
assert len({r['job'] for r in plans})==63
for r in plans:
    if r['sm']!='0':
        assert any(t['job']==r['job'] and t['method']==r['method'] and t['sm']=='0' and t['steps']==r['steps'] for t in plans)
print('fixed',len(plans),'plans',flush=True)
for mode in ['time','profile']:
    if mode not in sys.argv:continue
    for g,cmd in commands(mode):
        path=out/(g+'_'+mode+'.csv')
        if path.exists():continue
        print(mode,g,flush=True)
        expected={(r['job'],r['source']) for r in plans if r['group']==g and (mode=='time' or (r['method'] in ('hlf','proposed','edge','hlf_shared') and not (extra and r['sm']=='56')))}
        if mode=='profile':
            write(path,profile(cmd,expected))
        else:
            p=get(cmd)
            assert {s for s in p.stderr.splitlines() if s.startswith('verified,')}=={'verified,'+j+','+m for j,m in expected}
            write(path.with_suffix('.log'),p.stderr)
            rows=[s for s in p.stdout.splitlines() if tuple(s.split(',')[:2]) in expected]
            assert len(rows)==len(expected)*51
            write(path,'\n'.join(rows)+'\n')
