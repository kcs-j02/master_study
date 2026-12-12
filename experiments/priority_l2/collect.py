"""Paired measurements. Nsight Compute range durations are excluded from timing."""
import argparse
import random
import subprocess
from pathlib import Path

APPS=('rec','graph','color','search')
POLICIES=('id','rank','submit','place')
SEED=110000003
STEP=40000003
BATCH=4
METRICS={
    'lts__t_sector_hit_rate.pct':'l2_pct',
    'lts__t_sector_op_read_hit_rate.pct':'read_hit_pct',
    'dram__bytes_read.sum':'read_bytes',
    'dram__bytes_write.sum':'write_bytes',
    'smsp__inst_executed.sum':'instructions',
    'sm__ctas_launched.sum':'blocks'
}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('binary',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('phase',choices=['timing','profile','trace'])
    args=p.parse_args()
    folder=args.out/args.phase
    folder.mkdir(parents=True,exist_ok=False)
    rng=random.Random(572)
    profiles=[(a,p) for a in APPS for p in POLICIES]
    rng.shuffle(profiles)
    def invoke(app,policy,i,n,reps):
        stem=folder/f'{app}-{policy}-{i}'
        profile=args.phase=='profile'
        cmd=[args.binary.resolve(),app,policy,'48','512',str(SEED+STEP*i),str(reps),str(int(profile)),str(n)]
        if profile:
            cmd=['ncu','--replay-mode','app-range','--csv','--page','raw','--cache-control','none',
                 '--clock-control','none','--metrics',','.join(METRICS),'--log-file',stem.with_suffix('.csv'),*cmd]
        if args.phase=='trace':
            cmd=['nsys','profile','--trace=cuda','--sample=none','--cpuctxsw=none','-o',stem,*cmd]
        run=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        stem.with_suffix('.log').write_text(run.stdout)
        verified=[int(s.split(',')[1]) for s in run.stdout.splitlines() if s.startswith('verified_ms,')]
        expected=[SEED+STEP*j for j in range(i,i+n)]
        if run.returncode or not verified or len(verified)%n or verified!=expected*(len(verified)//n):
            raise RuntimeError(f'{stem}: {run.stdout[-600:]}')
    if args.phase=='timing':
        for i in range(2*BATCH):
            rng.shuffle(profiles)
            for app,policy in profiles:
                invoke(app,policy,i,1,30)
            print('Timing pair',i+1,flush=True)
    if args.phase=='profile':
        for i,cases in [(0,profiles),(BATCH,profiles[::-1])]:
            for app,policy in cases:
                invoke(app,policy,i,BATCH,1)
                print(app,policy,i,flush=True)
    if args.phase=='trace':
        for app,policy in profiles:
            if policy!='place': invoke(app,policy,0,1,30)

if __name__=='__main__':
    main()
