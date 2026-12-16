"""Separate wall-clock experiment on the three CTranslate2 configurations."""
import csv,sys,statistics as st,subprocess,tempfile
from pathlib import Path
from collections import defaultdict
from summarize import tags,read,save

def build(root):
    # Keep the profiled executable and its source fingerprint unchanged.
    # Replace only the benchmark callback in a temporary translation unit.
    src=Path('../app_wave.cu').read_text()
    call='persistent::wave_execute(job,mode,rows,resident,v,tasks,reset,verify)'
    assert src.count(call)==1
    src=src.replace('#include "cache_wave/bench.cuh"','#include "cache_wave/lifetime.cuh"')
    src=src.replace(call,'persistent::lifetime(job,rows,resident,v,tasks)')
    with tempfile.TemporaryDirectory() as d:
        f=Path(d)/'lifetime.cu'
        f.write_text(src)
        subprocess.run(['nvcc','-O3','-std=c++17','-arch=sm_90','-DHYBRID_GC','-I..','-I'+str(root),
                        '-L/usr/local/cuda/lib64/stubs','-lcuda',str(f),'-o',str(root/'lifetime')],check=True)

def measure(root):
    subprocess.run(['sha256sum','--check','--quiet',str(Path('inputs.sha256').resolve())],cwd=root,check=True)
    for tag in tags[:3]:
        p=Path('raw')/f'{tag}_life.csv'
        if p.exists():continue
        print(tag,flush=True)
        cmd=[str(root/'lifetime'),str(root)]+[x for s in 'abcdefghijklmnop' for x in (tag+'_'+s,'hybrid-run')]
        data=subprocess.check_output(cmd,text=True)
        p.with_suffix('.tmp').write_text(data)
        p.with_suffix('.tmp').replace(p)

def summarize():
    trials=defaultdict(dict)
    for tag in tags[:3]:
        with open(f'raw/{tag}_life.csv') as f:
            for j,m,n,t,us in csv.reader(f):
                group=trials[j,m,int(n)]
                assert int(t) not in group and float(us)>0
                group[int(t)]=float(us)
    plan={r['job']:r for r in read('fixed.csv') if r['policy']=='new' and r['job'][:2] in tags[:3]}
    out=[]
    for n in [1,100]:
        for j,r in plan.items():
            row=dict(job=j,repeats=n)
            for m in ['off','old','new']:
                source='old' if m=='new' and r['source']=='old' else m
                t=trials[j,source,n]
                assert set(t)==set(range(21 if n==1 else 7))
                row[m]=st.median(t.values())
            out.append(row)
        for m in ['off','old']:
            print(n,m,100*(1-st.geometric_mean(r['new']/r[m] for r in out if r['repeats']==n)))
    assert len(out)==96
    save('lifetime.csv',out)

if __name__=='__main__':
    if 'build' in sys.argv:build(Path(sys.argv[1]).resolve())
    if 'measure' in sys.argv:measure(Path(sys.argv[1]).resolve())
    if len(sys.argv)==1 or 'measure' in sys.argv:summarize()
