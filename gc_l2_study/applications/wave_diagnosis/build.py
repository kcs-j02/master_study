"""Compile the original session, saving all the existing completion event times."""
from pathlib import Path
import sys,subprocess,tempfile
root=Path(sys.argv[1]).resolve()
here=Path(__file__).resolve().parent
src=here.parent
app=(src/'app.cu').read_text()
streams=(src/'hybrid/streams.cuh').read_text()
paired=(src/'paired/bench.cuh').read_text()
def change(t,a,b):
    assert t.count(a)==1,a
    return t.replace(a,b)
# No new GPU commands, events, or changes to the submitted kernels.
streams=change(streams,'float max_ms=0;', 'int index=0;float max_ms=0;')
streams=change(streams,'max_ms=std::max(max_ms,ms);','lane_us[index++]=1000.0*ms;max_ms=std::max(max_ms,ms);')
streams=change(streams,'#include "../../gc_streams.cuh"','#include "../gc_streams.cuh"\ninline double lane_us[5];')
paired=change(paired,'#include "schedule.hpp"','#include "paired/schedule.hpp"')
paired=change(paired,'#include "../hybrid/streams.cuh"','#include "observed.cuh"')
app=app[:app.index('#ifdef HYBRID_GC')]+'#include "wave_diagnosis/bench.cuh"\n'+app[app.index('int evaluate_app'):]
app=app[:app.index('#ifdef HYBRID_GC')]+'diagnose(job,mode,rows,resident,v,tasks,reset,verify);\n'+app[app.rindex('    OK(cudaFree(in))'):]
app=change(app,'if(mode=="hybrid-wave-time"','if(mode=="timing"||mode=="hybrid-wave-time"')
with tempfile.TemporaryDirectory() as d:
    p=Path(d)
    for name,t in [('observed.cuh',streams),('paired.cuh',paired),('diagnose.cu',app)]:
        (p/name).write_text(t)
    subprocess.run(['nvcc','-O3','-std=c++17','-arch=sm_90','-DHYBRID_GC','-I'+str(p),'-I'+str(src),
                    '-I'+str(root),'-L/usr/local/cuda/lib64/stubs','-lcuda',str(p/'diagnose.cu'),'-o',str(root/'diagnose')],check=True)
