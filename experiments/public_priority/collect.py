"""One batch per MovieLens cohort or DIV2K image, repeated launches on web-Google."""
import argparse
import random
import subprocess
from pathlib import Path

APPS=('movie','graph','image')
METHODS=('rank','id','submit','serial')
CONTROLS=('rank','place','nogc','serial')
WEB_METHODS=('rank','id','submit','nogc','serial')
METRICS={'lts__t_sector_hit_rate.pct':'l2_pct','lts__t_sector_op_read_hit_rate.pct':'read_hit_pct',
         'dram__bytes_read.sum':'dram_bytes','dram__bytes_write.sum':'write_bytes',
         'smsp__inst_executed.sum':'instructions','sm__ctas_launched.sum':'blocks'}
N=8

def collect(root,out,phase,controls=False,web=False,numeric=False,general=False):
    apps,methods=APPS,CONTROLS if controls else METHODS
    if web:
        from web_inputs import WEB
        apps,methods=WEB,WEB_METHODS
    if numeric or general:
        from numeric_inputs import CASES,GENERAL
        numeric=True
        apps,methods=(GENERAL if general else CASES),WEB_METHODS
    folder=out/phase
    folder.mkdir(parents=True,exist_ok=False)
    rng=random.Random(604)
    def invoke(app,policy,i,n):
        stem=folder/f'{app}-{policy}-{i}'
        inputs=[root/f'{app}-{0 if numeric or web or app=="graph" else j}.bin' for j in range(i,i+n)]
        prof=phase=='profile'
        driver='numeric' if numeric else ('web_driver' if web else 'driver')
        if general:
            driver='general'
        cmd=[root/driver,'graph' if web else app,
             'rank' if policy=='nogc' else policy,
             '0' if policy in ('serial','nogc') else '48',
             '1' if prof else '30',str(int(prof)),'-',*inputs]
        if prof:
            cmd=['ncu','--replay-mode','app-range','--csv','--page','raw',
                 '--clock-control','none','--cache-control','none','--metrics',','.join(METRICS),
                 '--log-file',stem.with_suffix('.csv'),*cmd]
        if phase=='trace':
            cmd=['nsys','profile','--trace=cuda','--sample=none','--cpuctxsw=none','-o',stem,*cmd]
        r=subprocess.run(cmd,text=True,capture_output=True)
        stem.with_suffix('.log').write_text(r.stdout+r.stderr)
        indices=[int(l.split(',')[1]) for l in r.stdout.splitlines() if l.startswith('verified_ms,')]
        if r.returncode or not indices or indices!=list(range(n))*(len(indices)//n):
            raise RuntimeError(f'{stem} {r.stdout[-200:]} {r.stderr[-500:]}')
    cases=[(app,mode) for app in apps for mode in methods
           if phase=='timing' or mode!='serial' or ((controls or web or numeric) and phase=='profile')]
    if phase=='timing':
        for i in range(N):
            rng.shuffle(cases)
            for app,mode in cases: invoke(app,mode,i,1)
            print(phase,i,flush=True)
    if phase=='profile':
        rng.shuffle(cases)
        batch=N if numeric else 4
        for i in range(0,N,batch):
            for app,mode in cases:
                invoke(app,mode,i,batch)
                print(phase,app,mode,i,flush=True)
            cases.reverse()
    if phase=='trace':
        for app,mode in cases:invoke(app,mode,0,1)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('out',type=Path)
    parser.add_argument('phase',choices=['timing','trace','profile'])
    study=parser.add_mutually_exclusive_group()
    study.add_argument('--controls',action='store_true')
    study.add_argument('--web',action='store_true')
    study.add_argument('--numeric',action='store_true')
    study.add_argument('--general',action='store_true')
    args=parser.parse_args()
    collect(args.root.resolve(),args.out,args.phase,args.controls,args.web,args.numeric,args.general)
