"""Trace the unchanged time-mode binaries. Redirect timing records from the application separately."""
from pathlib import Path
import subprocess as sp,hashlib,csv
out=Path('../../../results/gc_two_stage/summary')
t=Path('/tmp/gctwo')
fixed=(out.parent/'fixed.sha256').read_text()
for job in ['wh_g','tl_g','opt255_512','thermal2','tmt_sym','G3_circuit','parabolic_fem']:
    if job in ('wh_g','tl_g'):
        cmd=[t/'ct',job,'time','/tmp/gcapps']
        inp=Path('/tmp/gcapps')/('wh.bin' if job=='wh_g' else 'lm.bin')
    elif job.startswith('opt'):
        inp=Path('/tmp/edge_public/debug.bin')
        cmd=[t/'opt',job,'time',inp]
    else:
        inp=Path('/tmp/num_priority')/(job+'-0.bin')
        cmd=[t/'sparse','time',job,inp]
    for f in [cmd[0],inp]:assert hashlib.sha256(f.read_bytes()).hexdigest() in fixed
    path='/tmp/gcsum_'+job
    print(job,flush=True)
    # Keep the application's stdout separate from nsys status messages.
    p=sp.run(['nsys','profile','-f','true','--sample=none','--cpuctxsw=none','--trace=cuda','--export=sqlite','-o',path,'bash','-c','exec "$@" > "'+path+'.csv"','trace',*cmd],text=True,capture_output=True)
    if p.returncode: print(p.stderr[-450:],p.stdout[-450:]);p.check_returncode()
    lines=Path(path+'.csv').read_text().splitlines()
    assert all(l.startswith(job+',') for l in lines) and len(lines)==51*p.stderr.count('verified,'+job+',')>0
    (out/(job+'_trace.csv')).write_text('\n'.join(lines)+'\n')
