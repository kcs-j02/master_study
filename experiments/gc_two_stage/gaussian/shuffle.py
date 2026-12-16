"""Recompile the same seven plans, allowing a different launch order seed each run."""
import subprocess as sp,os,sys,csv
from pathlib import Path
out=Path('../../../results/gc_two_stage/gaussian')
bin=Path(os.getenv('TWO_BIN','/tmp/gctwo'))
pub=Path(os.getenv('SAMPLES','/tmp/edge_public'))
tmp=Path('/tmp/ga_shuffle')
tmp.mkdir(exist_ok=True)
base=pub/'Samples/2_Concepts_and_Techniques'
dct=base/'dct8x8'
if 'build' in sys.argv:
    # Relative includes are resolved by -I.. .
    src=Path('../bench.cuh').read_text()
    assert src.count('rng(80719)')==1
    (tmp/'bench.cuh').write_text(src.replace('rng(80719)','rng(std::stoul(std::getenv("GA_SEED")))'))
    (tmp/'kodak.cu').write_bytes((bin/'kodak.cu').read_bytes())
    inc=[Path('..').resolve(),pub/'Common',dct,base/'convolutionSeparable',pub/'Samples/5_Domain_Specific/recursiveGaussian']
    sp.run(['nvcc','-O3','-std=c++17','-arch=sm_90',*['-I'+str(i) for i in inc],tmp/'kodak.cu',dct/'BmpUtil.cpp',dct/'DCT8x8_Gold.cpp','-L/usr/local/cuda/lib64/stubs','-lcuda','-o',tmp/'kodak'],check=True)
else:
    for seed in range(80720,80732):
        fn=out/f'seed{seed}.csv'
        if fn.exists(): continue
        p=sp.run([tmp/'kodak','gaussian','time',pub/'kodak.bin'],env=dict(os.environ,GA_SEED=str(seed)),capture_output=True,text=True,check=True)
        assert len(p.stdout.splitlines())==357 and p.stderr.count('verified,gaussian,')==7
        fn.write_text(p.stdout)
