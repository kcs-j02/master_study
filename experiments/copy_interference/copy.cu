#include "../../gc_l2_study/gc_streams.cuh"
#include <cstdint>
#include <stdexcept>

// Bypass L1. The reread checks a unique sentinel to keep the load live in SASS.
__device__ __forceinline__ unsigned load_l2(const unsigned *p) {
    unsigned v;
    asm volatile("ld.global.cg.u32 %0, [%1];" : "=r"(v) : "l"(p) : "memory");
    return v;
}
__global__ void copy_pass(const unsigned *src, unsigned *dst, int n, int reps) {
    for(int r=0;r<reps;r++)
        for(int i=blockIdx.x*blockDim.x+threadIdx.x;i<n;i+=blockDim.x*gridDim.x) {
            unsigned v=load_l2(src+i);
            asm volatile("st.global.cg.u32 [%0], %1;" :: "l"(dst+i),"r"(v) : "memory");
        }
}
__global__ void reread_pass(const unsigned *src,int n, unsigned *seen) {
    for(int i=blockIdx.x*blockDim.x+threadIdx.x;i<n;i+=blockDim.x*gridDim.x)
        if(load_l2(src+i)==0xffffffffu) atomicAdd(seen,1u);
}
__device__ __forceinline__ unsigned long long now_ns() {
    unsigned long long t;
    asm volatile("mov.u64 %0, %%globaltimer;" : "=l"(t));
    return t;
}
// Queue the measured work before the release event to avoid host submission skew.
__global__ void gate(unsigned delay_ns) {
    auto t=now_ns();
    while(now_ns()-t<delay_ns) {}
}
enum Mode {A_ONLY, B_ONLY, SERIAL, PARALLEL};
const char* names[]={"A","B","serial","parallel"};
constexpr int Mi=1024*1024, Max=32*Mi;
struct Bench {
    Plan plan{"gc",2};
    cudaStream_t control{};
    cudaEvent_t ready{},begin[2]{},end[2]{};
    unsigned *src[2]{},*dst[2]{},*scratch{},*seen[2]{};
    std::vector<unsigned> host[2];
    bool sweep=false;
    void init(unsigned first=0){
        OK(cudaSetDevice(0));
        cudaDeviceProp prop{};OK(cudaGetDeviceProperties(&prop,0));
        CUdevice dev; CUdevResource full{};
        OK(cuDeviceGet(&dev,0));OK(cuDeviceGetDevResource(dev,&full,CU_DEV_RESOURCE_TYPE_SM));
        sweep=first!=0;
        if(!sweep)plan.init(dev,full);
        else {
            if(full.sm.smCount!=114 || first%full.sm.smCoscheduledAlignment ||
               first<full.sm.minSmPartitionSize || first+full.sm.minSmPartitionSize>full.sm.smCount)
                throw std::runtime_error("unexpected GC allocation");
            CUdevResource part[2]{};
            unsigned count=1;
            OK(cuDevSmResourceSplitByCount(part,&count,&full,part+1,0,first));
            if(count!=1)throw std::runtime_error("GC split failed");
            for(int j=0;j<2;j++){
                CUdevResourceDesc desc;
                OK(cuDevResourceGenerateDesc(&desc,part+j,1));
                OK(cuGreenCtxCreate(&plan.g[j],desc,dev,CU_GREEN_CTX_DEFAULT_STREAM));
                OK(cuGreenCtxStreamCreate(j?&plan.b:&plan.a,plan.g[j],CU_STREAM_NON_BLOCKING,0));
                CUdevResource actual{};
                OK(cuGreenCtxGetDevResource(plan.g[j],&actual,CU_DEV_RESOURCE_TYPE_SM));
                plan.sm[j]=actual.sm.smCount;
                if(plan.sm[j]!=(j?full.sm.smCount-first:first))throw std::runtime_error("GC sizes changed");
            }
        }
        fprintf(stderr,"device=%s sm=%d l2_bytes=%d alignment=%u A=%u B=%u\n",prop.name,prop.multiProcessorCount,
                prop.l2CacheSize,full.sm.smCoscheduledAlignment,plan.sm[0],plan.sm[1]);
        OK(cudaStreamCreateWithFlags(&control,cudaStreamNonBlocking));
        OK(cudaEventCreate(&ready));
        OK(cudaMalloc(&scratch,128*Mi));
        std::mt19937 rng(9637);
        for(int j=0;j<2;j++){
            OK(cudaEventCreate(begin+j));OK(cudaEventCreate(end+j));
            OK(cudaMalloc(src+j,Max));OK(cudaMalloc(dst+j,Max));
            host[j].resize(Max/4);
            for(auto &x:host[j])do{x=rng();}while(x==0xffffffffu);
            host[j][7]=0xffffffffu;
            OK(cudaMalloc(seen+j,sizeof(unsigned)));
            OK(cudaMemset(seen[j],0,sizeof(unsigned)));
            OK(cudaMemcpy(src[j],host[j].data(),Max,cudaMemcpyHostToDevice));
        }
        OK(cudaFuncSetAttribute(copy_pass,cudaFuncAttributePreferredSharedMemoryCarveout,100));
        OK(cudaFuncSetAttribute(reread_pass,cudaFuncAttributePreferredSharedMemoryCarveout,100));
    }
    void launch(int j,int size,int reps,cudaEvent_t wait) {
        auto s=j?plan.b:plan.a;
        int n=size*Mi/4;
        OK(cudaStreamWaitEvent(s,wait,0));
        OK(cudaEventRecord(begin[j],s));
        copy_pass<<<plan.sm[j],1024,0,s>>>(src[j],dst[j],n,reps);
        if(reps==1) reread_pass<<<plan.sm[j],1024,0,s>>>(src[j],n,seen[j]);
        OK(cudaEventRecord(end[j],s));
    }
    void run(Mode mode,int size,int reps,int round,bool profile=false){
        // Equalize prior cache history across modes. This is outside both measured ranges.
        OK(cudaMemsetAsync(scratch,round&255,128*Mi,control));
        OK(cudaStreamSynchronize(control));
        if(profile)OK(cudaProfilerStart());
        gate<<<1,1,0,control>>>(profile ? 3000000u : 150000u);
        OK(cudaEventRecord(ready,control));
        bool rev=mode==PARALLEL && (round&1);
        if(rev)launch(1,size,reps,ready);
        if(mode!=B_ONLY)launch(0,size,reps,ready);
        if(!rev && mode!=A_ONLY)launch(1,size,reps,mode==SERIAL?end[0]:ready);
        OK(cudaGetLastError());
        if(mode!=B_ONLY)OK(cudaEventSynchronize(end[0]));
        if(mode!=A_ONLY)OK(cudaEventSynchronize(end[1]));
        if(profile)OK(cudaProfilerStop());
        if(round<0)return;
        float t[2]{},lo[2]{},hi[2]{};
        for(int j=0;j<2;j++){
            if((j==0 && mode==B_ONLY)||(j==1 && mode==A_ONLY))continue;
            OK(cudaEventElapsedTime(lo+j,ready,begin[j]));
            OK(cudaEventElapsedTime(hi+j,ready,end[j]));
            OK(cudaEventElapsedTime(t+j,begin[j],end[j]));
        }
        float start=mode==A_ONLY?lo[0]:mode==B_ONLY?lo[1]:std::min(lo[0],lo[1]);
        float span=std::max(hi[0],hi[1])-start;
        float overlap=std::max(0.f,std::min(hi[0],hi[1])-std::max(lo[0],lo[1]));
        if(sweep)printf("%u,%u,",plan.sm[0],plan.sm[1]);
        printf("%d,%d,%s,%d,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f\n",size,reps,names[mode],round,
            t[0]*1000.,t[1]*1000.,span*1000.,overlap*1000.,lo[0]*1000.,lo[1]*1000.);fflush(stdout);
    }
    void verify(Mode mode,int size,int reps){
        for(int j=0;j<2;j++)OK(cudaMemset(dst[j],0,size*Mi));
        for(int j=0;j<2;j++)OK(cudaMemset(seen[j],0,sizeof(unsigned)));
        OK(cudaDeviceSynchronize());
        run(mode,size,reps,-1);
        std::vector<unsigned> out(size*Mi/4);
        for(int j=0;j<2;j++){
            if((j==0&&mode==B_ONLY)||(j==1&&mode==A_ONLY))continue;
            unsigned actual=0;
            OK(cudaMemcpy(&actual,seen[j],sizeof(unsigned),cudaMemcpyDeviceToHost));
            if(actual!=(reps==1?1u:0u))throw std::runtime_error("reread sentinel failed");
            OK(cudaMemcpy(out.data(),dst[j],size*Mi,cudaMemcpyDeviceToHost));
            if(!std::equal(out.begin(),out.end(),host[j].begin()))throw std::runtime_error("bad output");
        }
    }
    void close(){
        for(int j=0;j<2;j++){
            OK(cudaFree(seen[j]));OK(cudaFree(src[j]));OK(cudaFree(dst[j]));OK(cudaEventDestroy(begin[j]));OK(cudaEventDestroy(end[j]));
        }
        OK(cudaFree(scratch));OK(cudaEventDestroy(ready));OK(cudaStreamDestroy(control));plan.close();
    }
};
#ifndef COPY_BENCH_LIBRARY
int main(int argc,char** argv){
    bool profile=argc>1&&std::string(argv[1])=="profile";
    bool smoke=argc>1&&std::string(argv[1])=="smoke";
    if(argc==2 && (std::string(argv[1])=="split" || std::string(argv[1])=="split-profile")){
        profile=std::string(argv[1])=="split-profile";
        puts("sm_a,sm_b,mib,reps,mode,round,a_us,b_us,total_us,overlap_us,start_a_us,start_b_us");
        std::mt19937 order(1847);
        std::vector<unsigned> splits;
        for(unsigned a=8;a<=104;a+=8)splits.push_back(a);
        std::shuffle(splits.begin(),splits.end(),order);
        for(unsigned a:splits){
            Bench probe;probe.init(a);
            for(int passes:{1,32}){
                std::array<Mode,2> pair={SERIAL,PARALLEL};
                for(auto mode:pair)probe.verify(mode,16,passes);
                fprintf(stderr,"verified A=%u reps=%d size=16 both modes\n",a,passes);
                for(int k=-5;k<(profile?3:51);k++){
                    std::shuffle(pair.begin(),pair.end(),order);
                    for(auto mode:pair)probe.run(mode,16,passes,k,profile&&k>=0);
                }
            }
            probe.close();
        }
        return 0;
    }
    Bench b;b.init();
    std::mt19937 rng(1847);
    puts("mib,reps,mode,round,a_us,b_us,total_us,overlap_us,start_a_us,start_b_us");
    std::vector<int> sizes=smoke?std::vector<int>{16}:std::vector<int>{8,12,14,16,20,24,26,28,32};
    for(int reps:{1,32})for(int size:sizes){
        std::vector<Mode> modes={A_ONLY,B_ONLY,SERIAL,PARALLEL};
        for(auto m:modes)b.verify(m,size,reps);
        fprintf(stderr,"verified reps=%d size=%d all four modes\n",reps,size);
        for(int r=-5;r<(profile?3:smoke?3:51);r++){
            std::shuffle(modes.begin(),modes.end(),rng);
            for(auto m:modes)b.run(m,size,reps,r,profile&&r>=0);
        }
    }
    b.close();
}
#endif
