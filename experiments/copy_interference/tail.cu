// Diagnostic experiment only. Use the unmodified copy kernel for times and NCU.
// The separate trace records per-block start and end times with two barriers.
#define COPY_BENCH_LIBRARY
#include "copy.cu"

struct Span { unsigned sm; unsigned long long start,stop; };
__global__ void traced(const unsigned *src, unsigned *dst,Span *spans){
    unsigned sm;
    asm volatile("mov.u32 %0, %%smid;" : "=r"(sm));
    auto start=now_ns();
    __syncthreads();
    for(int r=0;r<32;r++)
        for(int i=blockIdx.x*blockDim.x+threadIdx.x;i<16*Mi/4;i+=blockDim.x*gridDim.x){
            unsigned v=load_l2(src+i);
            asm volatile("st.global.cg.u32 [%0], %1;" :: "l"(dst+i),"r"(v) : "memory");
        }
    __syncthreads();
    if(threadIdx.x==0)spans[blockIdx.x]={sm,start,now_ns()};
}
struct Test { const char *name; Plan streams; unsigned a,b; };
int main(int argc,char** argv){
    std::string mode=argc==2?argv[1]:"time";
    bool trace=mode=="trace",profile=mode=="profile";
    Bench b; b.init();
    Plan split=b.plan,reverse=split,plain{"plain",1};
    std::swap(reverse.a,reverse.b);
    std::swap(reverse.sm[0],reverse.sm[1]);
    CUdevice dev; CUdevResource full{};
    OK(cuDeviceGet(&dev,0));OK(cuDeviceGetDevResource(dev,&full,CU_DEV_RESOURCE_TYPE_SM));
    if(full.sm.smCount!=114 || split.sm[0]!=56 || split.sm[1]!=58)
        throw std::runtime_error("unexpected SM partition");
    plain.init(dev,full);
    int maxBlocks,traceBlocks;
    OK(cudaFuncSetAttribute(traced,cudaFuncAttributePreferredSharedMemoryCarveout,100));
    OK(cudaOccupancyMaxActiveBlocksPerMultiprocessor(&maxBlocks,copy_pass,1024,0));
    OK(cudaOccupancyMaxActiveBlocksPerMultiprocessor(&traceBlocks,traced,1024,0));
    fprintf(stderr,"max blocks per SM: original=%d trace=%d\n",maxBlocks,traceBlocks);
    Span *device=nullptr;
    if(trace)OK(cudaMalloc(&device,228*sizeof(Span)));
    std::vector<Test> tests={
        {"plain114",plain,114,114},{"split114",split,114,114},{"swap114",reverse,114,114},
        {"split113_114",split,113,114},{"split112_114",split,112,114},
        {"plain112",plain,112,112},{"split112",split,112,112}};
    for(const auto& t:tests){
        b.plan=t.streams;
        b.plan.sm[0]=t.a;b.plan.sm[1]=t.b;
        b.verify(PARALLEL,16,32);
    }
    fprintf(stderr,"verified both outputs for all seven launch configurations\n");
    std::mt19937 rng(1847);
    if(trace)puts("config,round,task,block,sm,start_ns,end_ns");
    else puts("config,blocks_a,blocks_b,mib,reps,mode,round,a_us,b_us,total_us,overlap_us,start_a_us,start_b_us");
    for(int k=-5;k<(profile?3:trace?11:51);k++){
        std::shuffle(tests.begin(),tests.end(),rng);
        for(const auto& t:tests){
            b.plan=t.streams;
            b.plan.sm[0]=t.a;b.plan.sm[1]=t.b; // grid sizes, GC streams unchanged
            if(!trace){
                if(k>=0)printf("%s,%u,%u,",t.name,t.a,t.b);
                b.run(PARALLEL,16,32,k,profile && k>=0);
                continue;
            }
            OK(cudaMemsetAsync(b.scratch,k&255,128*Mi,b.control));
            OK(cudaStreamSynchronize(b.control));
            gate<<<1,1,0,b.control>>>(150000u);
            OK(cudaEventRecord(b.ready,b.control));
            for(int c=0;c<2;c++){
                int j=c^(k&1);
                auto s=j?b.plan.b:b.plan.a;
                OK(cudaStreamWaitEvent(s,b.ready,0));
                traced<<<b.plan.sm[j],1024,0,s>>>(b.src[j],b.dst[j],device+j*114);
                OK(cudaEventRecord(b.end[j],s));
            }
            OK(cudaGetLastError());
            for(auto event:b.end)OK(cudaEventSynchronize(event));
            if(k<0)continue;
            Span spans[228];
            OK(cudaMemcpy(spans,device,sizeof(spans),cudaMemcpyDeviceToHost));
            for(int j=0;j<2;j++)for(unsigned i=0;i<b.plan.sm[j];i++){
                auto &v=spans[j*114+i];
                printf("%s,%d,%c,%u,%u,%llu,%llu\n",t.name,k,'A'+j,i,v.sm,v.start,v.stop);
            }
        }
    }
    if(trace)OK(cudaFree(device));
    plain.close();b.plan=split;b.close();
}
