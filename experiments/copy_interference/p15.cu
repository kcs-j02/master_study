// P15: repeat the original uninstrumented timings and trace starts separately.
#define COPY_BENCH_LIBRARY
#include "copy.cu"

struct Interval { unsigned long long start, stop; };
__global__ void copy_trace(const unsigned *src,unsigned *dst,int n,int reps,Interval *spans){
    auto start=now_ns();
    __syncthreads();
    for(int r=0;r<reps;r++)
        for(int i=blockIdx.x*blockDim.x+threadIdx.x;i<n;i+=blockDim.x*gridDim.x) {
            unsigned v=load_l2(src+i);
            asm volatile("st.global.cg.u32 [%0], %1;" :: "l"(dst+i),"r"(v):"memory");
        }
    __syncthreads();
    if(!threadIdx.x)spans[blockIdx.x]={start,now_ns()};
}

int main(int argc,char**argv){
    const bool trace=argc==2 && std::string(argv[1])=="trace";
    Bench b; b.init();
    Plan split=b.plan,plain{"plain",1};
    if(split.sm[0]!=56 || split.sm[1]!=58)return 2;
    CUdevice dev; CUdevResource full{};
    OK(cuDeviceGet(&dev,0));OK(cuDeviceGetDevResource(dev,&full,CU_DEV_RESOURCE_TYPE_SM));
    plain.init(dev,full);
    int limit,limitTrace;
    OK(cudaFuncSetAttribute(copy_trace,cudaFuncAttributePreferredSharedMemoryCarveout,100));
    OK(cudaOccupancyMaxActiveBlocksPerMultiprocessor(&limit,copy_pass,1024,0));
    OK(cudaOccupancyMaxActiveBlocksPerMultiprocessor(&limitTrace,copy_trace,1024,0));
    fprintf(stderr,"resident blocks per SM: copy=%d trace=%d\n",limit,limitTrace);
    if(limit!=2||limitTrace!=limit)return 3;
    struct Case {const char*name; Plan plan; Mode mode; unsigned grid;};
    std::vector<Case> cases={
        {"plain_serial",plain,SERIAL,114},{"gc_serial",split,SERIAL,114},{"gc_parallel",split,PARALLEL,114},
        {"plain_serial_112",plain,SERIAL,112},{"gc_serial_112",split,SERIAL,112},{"gc_parallel_112",split,PARALLEL,112}};
    for(auto &t:cases){
        t.plan.sm[0]=t.grid; t.plan.sm[1]=114; // grid only; actual GC partitions are fixed
        b.plan=t.plan;b.verify(t.mode,16,32);
    }
    fprintf(stderr,"verified all six configurations\n");
    Interval *devSpans; OK(cudaMalloc(&devSpans,114*sizeof(Interval)));
    std::mt19937 rng(1847);
    if(trace)puts("config,round,block,start_ns,stop_ns");
    else puts("config,blocks_a,blocks_b,mib,reps,mode,round,a_us,b_us,total_us,overlap_us,start_a_us,start_b_us");
    for(int k=-5;k<(trace?11:51);++k){
        std::shuffle(cases.begin(),cases.end(),rng);
        for(const auto&t:cases){
            b.plan=t.plan;
            if(!trace){
                if(k>=0)printf("%s,%u,114,",t.name,t.grid);
                b.run(t.mode,16,32,k);
                continue;
            }
            OK(cudaMemsetAsync(b.scratch,k&255,128*Mi,b.control));
            OK(cudaStreamSynchronize(b.control));
            gate<<<1,1,0,b.control>>>(150000u);
            OK(cudaEventRecord(b.ready,b.control));
            const bool rev=t.mode==PARALLEL && (k&1);
            if(rev)b.launch(1,16,32,b.ready);
            OK(cudaStreamWaitEvent(t.plan.a,b.ready,0));
            copy_trace<<<t.grid,1024,0,t.plan.a>>>(b.src[0],b.dst[0],16*Mi/4,32,devSpans);
            OK(cudaEventRecord(b.end[0],t.plan.a));
            if(!rev)b.launch(1,16,32,t.mode==SERIAL?b.end[0]:b.ready);
            OK(cudaGetLastError());
            for(auto ev:b.end)OK(cudaEventSynchronize(ev));
            if(k<0)continue;
            Interval host[114];OK(cudaMemcpy(host,devSpans,t.grid*sizeof(Interval),cudaMemcpyDeviceToHost));
            for(unsigned i=0;i<t.grid;i++)printf("%s,%d,%u,%llu,%llu\n",t.name,k,i,host[i].start,host[i].stop);
        }
    }
    OK(cudaFree(devSpans));
    plain.close();b.plan=split;b.close();
}
