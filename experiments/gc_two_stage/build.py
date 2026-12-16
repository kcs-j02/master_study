"""Bind the same CUDA task bodies to the common executor, without old selection paths."""
import subprocess,sys,os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
here=Path(__file__).resolve().parent
gc=here.parents[1]/'gc_l2_study'
apps=gc/'applications'
pub=Path(os.getenv('SAMPLES','/tmp/edge_public'))
web=Path(os.getenv('WEB','/tmp/public_gpu_eval'))
model=Path(os.getenv('MODEL','/tmp/gcapps'))
out=Path(os.getenv('TWO_BIN','/tmp/gctwo'))
out.mkdir(exist_ok=True)
inc='#include "bench.cuh"\n'
s=(apps/'app.cu').read_text()
s=inc+s[s.index('#include <cuda_fp16.h>'):]
s=s[:s.index('#include "control.cuh"')]+s[s.index('int evaluate_app'):]
s=s[:s.index('    bool wave=')]+s[s.index('    int n,v;double expected;'):]
s=s[:s.index('    const void* fn=')]+s[s.index('    if(!logs && local)'):]
s=s[:s.index('    int resident=')]+s[s.index('    auto first='):]
s=s[:s.index('#ifdef SM_SWEEP')]+s[s.index('    std::vector<float> gold'):]
s=s[:s.index('    if(mode=="hybrid-wave-time"')]+'    if(mode=="time"){\n'+s[s.index('        first(0,n,0);'):]
s=s[:s.index('#ifdef HYBRID_GC')]+'    evaluate(job,mode,tasks,verify,reset);\n'+s[s.rindex('    OK(cudaFree(in))'):]
s=s.replace('<<" active="<<resident','')
l=(gc/'additional_apps/llm.cu').read_text()
l=inc+'#include "llm_kernels.cuh"\n'+l[l.index('int main'):]
l=l[:l.index('        int active=')]+l[l.index('        SOFTMAX<<<n,block'):]
l=l[:l.rindex('#ifdef CACHE_SCHEDULE')]+'    evaluate(job,mode,tasks,verify,reset);\n'+l[l.rindex('    OK(cudaFree(in))'):]
k=(gc/'public_apps/kodak.cu').read_text()
k=inc+k[k.index('#include "convolutionSeparable.cu"'):]
n=(gc/'edge/study.cu').read_text()
n=inc+n[:n.index('struct Run')]+n[n.index('int main'):n.index('    CUdevice dev;')]+n[n.index('    auto data='):n.index('    std::vector<cudaEvent_t> events')]
n+="""
    std::vector<Unit> tasks;
    for(int t=0;t<int(g.size());t++)tasks.push_back({g[t],[&,t](cudaStream_t st){launch(t,st);}});
    auto capture=[&](){
        std::vector<float> ref(3*size_all+outputs);
        int k=0;
        for(float* ptr:{h,v,sharp,out}){
            int len=ptr==out?outputs:size_all;
            OK(cudaMemcpy(ref.data()+k,ptr,len*4,cudaMemcpyDeviceToHost));k+=len;
        }
        return ref;
    };
    std::vector<float> gold;
    if(mode=="time"){for(auto& t:tasks)t.submit(0);OK(cudaDeviceSynchronize());gold=capture();}
    auto verify=[&](){if(capture()!=gold)throw std::logic_error("NCC");};
    auto reset=[&](){for(auto ptr:{h,v,sharp,out})OK(cudaMemset(ptr,0xff,(ptr==out?outputs:size_all)*4));};
    evaluate(job,mode,tasks,verify,reset);
    for(auto ptr:{x,h,v,sharp,w,dot,mu,ss,inv,out})OK(cudaFree(ptr));
}
"""
base=pub/'Samples/2_Concepts_and_Techniques'
dct=base/'dct8x8'
def build(name):
    files={'ct':s,'llm':l,'opt':l,'kodak':k,'ncc':n}
    args=[]
    if name in files:
        code=files[name].replace('std::vector<Task>','std::vector<Unit>')
        assert 'Occupancy' not in code
        source=out/(name+'.cu')
        source.write_text(code)
    else:source=here/(name+'.cu')
    if name=='kodak':args+=[str(dct/'BmpUtil.cpp'),str(dct/'DCT8x8_Gold.cpp')]
    if name=='ncc':args+=['-DNCC_IMAGES=1024']
    if name in ('llm','opt'):args+=['-DCACHE_SCHEDULE','-DGC_METHODS']
    if name=='opt':args+=['-DOPT']
    includes=[here,gc,apps,pub,model,here.parents[1],pub/'Common',dct,base/'convolutionSeparable',pub/'Samples/5_Domain_Specific/recursiveGaussian',gc/'edge']
    if name in ('bag','sparse'):includes=[web,Path(os.getenv('TASKFLOW_INC','/home/kobayashi/taskflow'))]+includes
    cmd=['nvcc','-O3','-arch=sm_90','-std=c++20' if name in ('bag','sparse') else '-std=c++17']+['-I'+str(x) for x in includes]+[str(source)]+args+['-L/usr/local/cuda/lib64/stubs','-lcuda','-o',str(out/name)]
    with (out/(name+'.log')).open('w') as log:subprocess.run(cmd,stdout=log,stderr=log,check=True)
    print(name,'OK',flush=True)
with ThreadPoolExecutor(3) as pool:
    list(pool.map(build,sys.argv[1:] or ['sparse','bag','ct','llm','opt','ncc','kodak']))
