"""Measure only previously observed reversals, CT2 4-5 stream splits and one positive control."""
import csv,hashlib,subprocess,sys
from pathlib import Path
root=Path(sys.argv[1]).resolve()
raw=Path('raw')
raw.mkdir(exist_ok=True)
def read(p):
    with open(p) as f:return list(csv.DictReader(f))
def save(p,data):
    p=Path(p);temp=p.with_suffix('.tmp')
    temp.write_text(data);temp.replace(p)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
reversed_jobs={r['job'] for r in read('../wave_validation/pairs.csv')
               if r['test']=='new' and r['base'] in ('half','old','off','matched')
               and float(r['delta_pt'])>0 and float(r['gpu_ratio'])>1}
jobs=sorted(reversed_jobs|{t+'_'+s for t in ('wh','tm','tl') for s in 'defnop'}|{'wh_g'})
buckets=['wh_e wh_o wh_f wh_n wh_g'.split()]
rest=[j for j in jobs if j not in buckets[0]]
buckets+=[rest[i:i+7] for i in range(0,len(rest),7)]
def args(group,mode):
    exe=str(root/'diagnose')
    if len(group)==1:return [exe,group[0],mode,str(root)]
    return [exe,str(root)]+[k for j in group for k in [j,mode]]
if 'plan' in sys.argv:
    assert not list(raw.glob('*.csv'))
    subprocess.run(['sha256sum','--check','--quiet','fixed.sha256'],cwd='../wave_validation',check=True)
    for line in Path('../wave_validation/inputs.sha256').read_text().splitlines():
        h,f=line.split()
        if f!='hybrid':assert sha(root/f)==h
    header='job,method,source,rows,lanes,sm,active,vocab,rule\n'
    save('plans.csv',header+subprocess.check_output(args(jobs,'plans'),text=True))
    frozen={(r['job'],r['policy']):r for r in read('../wave_validation/fixed.csv')}
    for r in read('plans.csv'):
        m=r['method']
        if m in ('old','half','off','new','matched','swap'):
            prev=frozen[r['job'],'half_swap' if m=='swap' else m]
            assert all(prev[k]==r[k] for k in ['rows','lanes','sm','active','vocab'])
    save('inputs.sha256',''.join(f'{sha(root/f)}  {f}\n' for f in ['diagnose','kernels.cuh','wh.bin','mt.bin','lm.bin','qw.bin']))
    files=['plans.csv','bench.cuh','build.py','metrics.txt','measure.py','inputs.sha256',
           '../wave_validation/pairs.csv','../wave_validation/results.csv','../wave_validation/fixed.sha256']
    save('fixed.sha256',''.join(f'{sha(p)}  {p}\n' for p in files))
    print(len(reversed_jobs),'reversals (union),',len(jobs),'jobs',flush=True)
subprocess.run(['sha256sum','--quiet','-c',str(Path('inputs.sha256').resolve())],cwd=root,check=True)
subprocess.run(['sha256sum','--quiet','-c','fixed.sha256'],check=True)
plans=read('plans.csv')
metrics=Path('metrics.txt').read_text().splitlines()
def profile(group):
    cmd='ncu --replay-mode app-range --clock-control none --cache-control none --csv --page raw --print-units base --metrics'.split()+[','.join(metrics)]
    result=subprocess.run(cmd+args(group,'counters'),text=True,stdout=subprocess.PIPE)
    if result.returncode:print(result.stdout[-600:]);result.check_returncode()
    lines=result.stdout.splitlines()
    labels=[line for line in lines if line.split(',')[0] in group]
    counters=list(csv.DictReader(line for line in lines if line.startswith('"')))[1:]
    expected={(r['job'],r['source']) for r in plans if r['job'] in group and r['method'] in ('new','half','off','matched','swap','pool','old')}
    count=3*len(expected)
    assert len(counters)==count and labels and labels==labels[:count]*(len(labels)//count)
    assert set(labels)=={f'{j},{m},{i}' for j,m in expected for i in range(3)}
    out=['job,source,i,'+','.join(metrics)]
    for i,r in enumerate(counters):
        assert r['Kernel Name']=='range' and int(r['ID'])==i
        nums=[int(r[k]) for k in metrics]
        assert nums[-1]==256+len(next(x['rows'] for x in plans if x['job']==labels[i].split(',')[0]).split('/'))
        out.append(labels[i]+','+','.join(map(str,nums)))
    return '\n'.join(out)+'\n'
for idx,group in enumerate(buckets):
    for mode in ['timing','profile']:
        if mode not in sys.argv:continue
        p=raw/f'{idx:02d}_{mode}.csv'
        if p.exists():continue
        print(mode,group,flush=True)
        if mode=='timing':
            r=subprocess.run(args(group,mode),capture_output=True,text=True)
            if r.returncode:print(r.stderr[-800:]);r.check_returncode()
            expected={(x['job'],x['source']) for x in plans if x['job'] in group}
            assert {f'{j},{m},verified' for j,m in expected}=={s for s in r.stderr.splitlines() if s.endswith(',verified')}
            assert len(r.stdout.splitlines())==101*len(expected)
            save(p.with_suffix('.log'),r.stderr);save(p,r.stdout)
        else:save(p,profile(group))
