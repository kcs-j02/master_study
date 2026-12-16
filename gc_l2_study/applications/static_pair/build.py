"""Use the original benchmark kernels and inputs, removing the occupancy path entirely."""
import sys,subprocess,tempfile
from pathlib import Path
root,public=map(lambda s:Path(s).resolve(),sys.argv[1:3])
here=Path(__file__).resolve().parent
flow=public/'Samples/5_Domain_Specific/HSOpticalFlow'
inc='#include "bench.cuh"\nusing static_pair::Task;\n'
s=(here.parent/'app.cu').read_text()
s=inc+s[s.index('#include <cuda_fp16.h>'):]
s=s[:s.index('#include "control.cuh"')]+s[s.index('int evaluate_app'):]
s=s[:s.index('    bool wave=')]+s[s.index('    int n,v;double expected;'):]
s=s[:s.index('    const void* fn=')]+s[s.index('    if(!logs && local)'):]
s=s[:s.index('    int resident=')]+s[s.index('    auto first='):]
s=s[:s.index('#ifdef SM_SWEEP')]+s[s.index('    std::vector<float> gold'):]
s=s[:s.index('    if(mode=="hybrid-wave-time"')]+'''    if(mode=="time"){\n'''+s[s.index('        first(0,n,0);'):]
s=s[:s.index('#ifdef HYBRID_GC')]+'''    static_pair::evaluate(job,mode,tasks,verify,reset);\n'''+s[s.rindex('    OK(cudaFree(in))'):]
s=s.replace('<<" active="<<resident','')
assert 'Occupancy' not in s
f=(here.parent.parent/'public_apps/flow.cu').read_text()
f=inc+'#include <cstring>\n'+f[f.index('#include "flowCUDA.cu"'):]
f=f.replace('evaluate("flow",mode,tasks,verify,reset);','static_pair::evaluate("flow",mode,tasks,verify,reset,31);')
with tempfile.TemporaryDirectory() as tmp:
    for name,code in [('outputs',s),('flow',f),('kesco',(here/'kesco.cu').read_text())]:
        unit=Path(tmp)/(name+'.cu');unit.write_text(code)
        cmd=['nvcc','-O3','-std=c++17','-arch=sm_90','-I'+str(here),'-I'+str(here.parent),'-I'+str(root),'-I'+str(public/'Common'),'-I'+str(flow),str(unit),'-L/usr/local/cuda/lib64/stubs','-lcuda','-o',str(root/('static_'+name))]
        subprocess.run(cmd,check=True)
