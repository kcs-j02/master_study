"""Build a separate remeasurement with a fixed 48-SM budget and a Nimble control."""
import os,subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
here=Path(__file__).resolve().parent
gc=here.parents[1]/'gc_l2_study'
src=Path(os.getenv('TWO_BIN','/tmp/gctwo'))
dest=src/'extra'
dest.mkdir(exist_ok=True)
pub=Path(os.getenv('SAMPLES','/tmp/edge_public'))
web=Path(os.getenv('WEB','/tmp/public_gpu_eval'))
apps=Path(os.getenv('MODEL','/tmp/gcapps'))
base=pub/'Samples/2_Concepts_and_Techniques'
dct=base/'dct8x8'
# Keep original measurement paths. The sole extra full-budget contrast is Nimble.
h=(here/'bench.cuh').read_text().replace('#include "policy.hpp"','#include "nimble.hpp"')
h=h.replace('"serial","parent"','"serial","nimble","parent"')
h=h.replace('auto z=daginfo.make(policy,share);','auto z=policy=="nimble"?stage::nimble(daginfo):daginfo.make(policy,share);')
h=h.replace('if((sm&&policy=="serial")||(sm==48&&(!share.bc||policy=="parent"||policy=="scf"||policy=="rank")))continue;',
            'if(sm&&policy=="serial")continue;')
h=h.replace('policy=="serial"?0:half','policy=="serial"?0:48')
h=h.replace('if(it!=source.end() && it->second==r->name)','if(sm!=half && it!=source.end() && it->second==r->name)')
h=h.replace('80719','31521')
assert 'sm==48&&' not in h and 'sm!=half' in h
(dest/'extra.cuh').write_text(h)
def build(name):
    f=here/(name+'.cu') if name in ('bag','sparse') else src/(name+'.cu')
    code=f.read_text().replace('#include "bench.cuh"','#include "extra.cuh"')
    assert '#include "extra.cuh"' in code
    unit=dest/(name+'.cu');unit.write_text(code)
    inc=[here,gc,gc/'applications',pub,apps,here.parents[1],pub/'Common',dct,base/'convolutionSeparable',pub/'Samples/5_Domain_Specific/recursiveGaussian',gc/'edge']
    if name in ('bag','sparse'):inc=[web,Path(os.getenv('TASKFLOW_INC','/home/kobayashi/taskflow'))]+inc
    args={'ncc':['-DNCC_IMAGES=1024'],'llm':['-DCACHE_SCHEDULE','-DGC_METHODS'],'opt':['-DCACHE_SCHEDULE','-DGC_METHODS','-DOPT'],
          'kodak':[str(dct/'BmpUtil.cpp'),str(dct/'DCT8x8_Gold.cpp')]}.get(name,[])
    cmd=['nvcc','-O3','-arch=sm_90','-std=c++20' if name in ('sparse','bag') else '-std=c++17']+['-I'+str(x) for x in inc]+[str(unit)]+args+['-L/usr/local/cuda/lib64/stubs','-lcuda','-o',str(dest/name)]
    with (dest/(name+'.log')).open('w') as log:subprocess.run(cmd,stdout=log,stderr=log,check=True)
    print(name,'OK',flush=True)
with ThreadPoolExecutor(3) as pool:
    list(pool.map(build,['sparse','bag','ct','llm','opt','ncc','kodak']))
