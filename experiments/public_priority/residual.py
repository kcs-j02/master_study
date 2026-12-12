"""Time the two-SpMV serial control. Validate all outputs with the CPU reference."""
import csv
import random
import statistics
import subprocess
import sys
from pathlib import Path

import numpy as np
from numeric_inputs import SOURCES,GENERAL
from collect import N

root,out=map(Path,sys.argv[1:3])
names=[*SOURCES,*GENERAL]
rng=random.Random(604)
rows=[]
for i in range(N):
    rng.shuffle(names)
    for name in names:
        dest=root/(name+'.residual')
        result=subprocess.run([root/'residual',name,root/f'{name}-0.bin',dest],
                              check=True,capture_output=True,text=True)
        line,=[l for l in result.stdout.splitlines() if l.startswith('residual_ms,')]
        times=list(map(float,line.split(',')[1:]))
        assert len(times)==30 and min(times)>0
        ref=np.fromfile(root/(name+'.ref'),dtype=np.float64)
        actual=np.fromfile(dest,dtype=np.float32)
        err=np.linalg.norm(actual-ref)/np.linalg.norm(ref)
        assert err<1e-5
        rows.append([name,i,statistics.mean(times),err,*times])
    print('residual',i,flush=True)
with (out/'residual.csv').open('w') as f:
    writer=csv.writer(f)
    writer.writerow(['app','trial','mean_ms','relative_l2_error',*[f'ms{i+1}' for i in range(30)]])
    writer.writerows(rows)
for name in names:
    print(name,statistics.mean(row[2] for row in rows if row[0]==name))
