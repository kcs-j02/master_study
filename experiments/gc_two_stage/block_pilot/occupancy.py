"""Read static occupancy limits from existing sm_90 executables. No launches."""
import csv
import ctypes as c
from pathlib import Path
import subprocess
import sys
import tempfile

driver=c.CDLL('libcuda.so.1')

def call(name,*args):
    result=getattr(driver,name)(*args)
    if result:
        raise RuntimeError(name,result)

def probe(binaries):
    dev=c.c_int()
    ctx=c.c_void_p()
    call('cuInit',0)
    call('cuDeviceGet',c.byref(dev),0)
    call('cuDevicePrimaryCtxRetain',c.byref(ctx),dev)
    call('cuCtxSetCurrent',ctx)
    specs={
        'llm':{'softmax_forward_kernel4':(1024,128),'crossentropy_forward_kernel1':(256,0)},
        'ct':{'cunn_SoftMaxForward':(1024,4096),'score':(256,0)},
        'ncc':{k:(256,0) for k in ('smoothILi1E','smoothILi128E','sharpen','correlations','statsILb0','statsILb1','normalize','inverse')},
    }
    with tempfile.TemporaryDirectory() as tmp:
        for exe,kernels in specs.items():
            subprocess.run(['cuobjdump','-xelf','all',binaries/exe],cwd=tmp,check=True,stdout=subprocess.DEVNULL)
            found=set()
            for cubin in sorted(Path(tmp).glob(exe+'.*.sm_90.cubin')):
                names=subprocess.check_output(['nm',cubin]).splitlines()
                for name in [line.split()[-1] for line in names if b' T ' in line]:
                    for key,(threads,shared) in kernels.items():
                        if key.encode() not in name:
                            continue
                        mod,fn,limit=c.c_void_p(),c.c_void_p(),c.c_int()
                        call('cuModuleLoad',c.byref(mod),bytes(cubin))
                        call('cuModuleGetFunction',c.byref(fn),mod,name)
                        call('cuOccupancyMaxActiveBlocksPerMultiprocessor',c.byref(limit),fn,threads,c.c_size_t(shared))
                        call('cuModuleUnload',mod)
                        found.add(key)
                        yield [exe,key,threads,shared,limit.value]
            assert found==set(kernels),(exe,found)
    call('cuCtxSetCurrent',None)
    call('cuDevicePrimaryCtxRelease_v2',dev)

if __name__=='__main__':
    writer=csv.writer(sys.stdout,lineterminator='\n')
    writer.writerow(['app','kernel','threads','dynamic_shared_bytes','max_blocks_per_sm'])
    writer.writerows(probe(Path(sys.argv[1]).resolve()))
