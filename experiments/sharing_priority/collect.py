"""Paired fixed-plan comparisons, alternating normal and GC processes."""
import random
import subprocess
import sys
from pathlib import Path

WEB=['Google','BerkStan','Stanford','NotreDame']
NUM=['thermal2','tmt_sym','G3_circuit','parabolic_fem','atmosmodd','ASIC_680k','DIV2K']
APPS=WEB+NUM
TRIALS=8

def collect(exe,web,num,out):
    out.mkdir(exist_ok=True,parents=True)
    rng=random.Random(6701)
    for i in range(TRIALS):
        cases=APPS.copy()
        rng.shuffle(cases)
        for gc in ([0,48] if i%2 else [48,0]):
            path=out/f'compare-{gc}-{i}.log'
            if path.exists() and path.read_text().count('time,')==5*len(cases):
                continue
            cmd=[exe,str(gc),str(i)]
            for app in cases:
                cmd+=[app,'graph' if app in WEB else app,
                      (web if app in WEB else num)/f'{app}-0.bin']
            proc=subprocess.run(cmd,text=True,capture_output=True)
            if proc.returncode or proc.stdout.count('time,')!=5*len(cases):
                raise RuntimeError(f'{proc.stdout[-300:]} {proc.stderr[-1000:]}')
            path.write_text(proc.stdout)
            print(path,flush=True)

if __name__=='__main__':
    collect(*(Path(path).resolve() for path in sys.argv[1:]))
