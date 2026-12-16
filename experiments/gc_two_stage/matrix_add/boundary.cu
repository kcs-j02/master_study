#include "common.cuh"

// Tracing is always a separate run. A single block's final store is followed
// by a barrier so its end time is not just the end time of warp 0.
struct Stamp { unsigned long long start, stop; unsigned sm; };
__device__ __forceinline__ unsigned long long timestamp(){
    unsigned long long t;
    asm volatile("mov.u64 %0, %%globaltimer;" : "=l"(t) :: "memory");
    return t;
}
__global__ void traced_add(const float* x,const float* y,float* z,int n,int passes,Stamp *trace) {
    if(threadIdx.x==0){
        unsigned sm;
        asm volatile("mov.u32 %0, %%smid;" : "=r"(sm));
        trace[blockIdx.x].start=timestamp();
        trace[blockIdx.x].sm=sm;
    }
    __syncthreads();
    add_elements(x,y,z,n,passes);
    __syncthreads();
    if(threadIdx.x==0) trace[blockIdx.x].stop=timestamp();
}
constexpr int n=2048*2048, passes=32;
struct Condition {bool a; int blocks,sm;};
int main(int argc,char**argv){
    const std::string mode=argc==2?argv[1]:"";
    const bool profile=mode=="profile", trace=mode=="trace";
    if(!profile&&!trace&&mode!="time")return 2;
    OK(cudaSetDevice(0));
    cudaDeviceProp prop{}; OK(cudaGetDeviceProperties(&prop,0));
    CUdevice dev; CUdevResource full{};
    OK(cuDeviceGet(&dev,0)); OK(cuDeviceGetDevResource(dev,&full,CU_DEV_RESOURCE_TYPE_SM));
    int resident=0,tracked=0;
    OK(cudaOccupancyMaxActiveBlocksPerMultiprocessor(&resident,add,threads,0));
    OK(cudaOccupancyMaxActiveBlocksPerMultiprocessor(&tracked,traced_add,threads,0));
    fprintf(stderr,"device=%s sm=%d resident=%d traced=%d mode=%s\n",prop.name,prop.multiProcessorCount,resident,tracked,mode.c_str());
    if(prop.multiProcessorCount!=114||resident!=8||tracked!=8)return 3;
    Stream normal{0},control{0};
    normal.init(dev,full); control.init(dev,full);
    std::array<Stream,4> aux={Stream{0},Stream{8},Stream{56},Stream{64}};
    for(auto &s:aux)s.init(dev,full);
    std::mt19937 input(125),order(8047);
    Task a,b; a.init(input); b.init(input);
    cudaEvent_t ready; OK(cudaEventCreate(&ready));
    void *flush; OK(cudaMalloc(&flush,flush_bytes));
    Stamp *stamps=nullptr;
    if(trace) OK(cudaMalloc(&stamps,grid*sizeof(Stamp)));
    std::vector<Condition> cases;
    if(!trace) cases.push_back({true,0,0}); // A alone
    for(int k:{440,448,449,456,512}){
        cases.push_back({false,k,56});
        cases.push_back({true,k,56});
    }
    for(int w:{0,64,8})cases.push_back({true,512,w});
    if(trace)puts("a,b_blocks,b_sm,round,first,start_span_us,late,sm_used,peak_per_sm");
    else puts("a,b_blocks,b_sm,round,first,a_us,b_us,total_us,overlap_us");
    const int rounds=profile?6:trace?24:52;
    for(int r=-6;r<rounds;r++){
        std::shuffle(cases.begin(),cases.end(),order);
        for(auto c:cases){
            auto it=std::find_if(aux.begin(),aux.end(),[&](const Stream &s){return s.limit==c.sm;});
            cudaStream_t sb=it->stream;
            if(r==-6){
                OK(cudaMemset(a.z,0xff,n*4)); OK(cudaMemset(b.z,0xff,n*4));
                OK(cudaDeviceSynchronize());
            }
            OK(cudaMemsetAsync(flush,r&255,flush_bytes,control.stream));
            OK(cudaStreamSynchronize(control.stream));
            if(profile&&r>=0)OK(cudaProfilerStart());
            OK(cudaLaunchHostFunc(control.stream,delay_release,nullptr));
            OK(cudaEventRecord(ready,control.stream));
            auto submit_b=[&](){
                OK(cudaStreamWaitEvent(sb,ready,0));
                OK(cudaEventRecord(b.start,sb));
                if(trace)traced_add<<<c.blocks,threads,0,sb>>>(b.x,b.y,b.z,n,passes,stamps);
                else add<<<c.blocks,threads,0,sb>>>(b.x,b.y,b.z,n,passes);
                OK(cudaGetLastError());
                OK(cudaEventRecord(b.stop,sb));
            };
            if(c.blocks&&(r&1))submit_b();
            if(c.a)a.enqueue(normal.stream,n,passes,ready);
            if(c.blocks&&!(r&1))submit_b();
            if(c.a)OK(cudaEventSynchronize(a.stop));
            if(c.blocks)OK(cudaEventSynchronize(b.stop));
            if(profile&&r>=0)OK(cudaProfilerStop());
            if(r==-6){if(c.a)a.check_result(n);if(c.blocks)b.check_result(n);}
            if(r<0)continue;
            char first=!c.a?'B':!c.blocks?'A':(r&1)?'B':'A';
            if(trace){
                std::vector<Stamp> t(c.blocks);
                OK(cudaMemcpy(t.data(),stamps,c.blocks*sizeof(Stamp),cudaMemcpyDeviceToHost));
                auto lo=t[0].start,hi=lo,end=t[0].stop;
                std::array<int,256> counts{};
                for(auto x:t){
                    if(x.stop<=x.start || x.sm>=counts.size())return 4;
                    lo=std::min(lo,x.start);hi=std::max(hi,x.start);end=std::min(end,x.stop);
                    counts[x.sm]++;
                }
                int late=0,used=0,peak=0;
                for(auto x:t)late+=x.start>=end;
                for(int count:counts){used+=count!=0;peak=std::max(count,peak);}
                printf("%d,%d,%d,%d,%c,%.6f,%d,%d,%d\n",int(c.a),c.blocks,c.sm,r,first,(hi-lo)*.001,late,used,peak);
            }else{
                double l=c.a?elapsed(ready,a.start):0,h=c.a?elapsed(ready,a.stop):0;
                double u=c.blocks?elapsed(ready,b.start):0,v=c.blocks?elapsed(ready,b.stop):0;
                double total=!c.a?v-u:!c.blocks?h-l:std::max(h,v)-std::min(l,u);
                printf("%d,%d,%d,%d,%c,%.6f,%.6f,%.6f,%.6f\n",int(c.a),c.blocks,c.sm,r,first,h-l,v-u,total,
                       std::max(0.,std::min(h,v)-std::max(l,u)));
            }
        }
    }
    fprintf(stderr,"verified all outputs for %zu settings\n",cases.size());
    for(auto &s:aux)s.close();
    normal.close();control.close();a.close();b.close();OK(cudaEventDestroy(ready));OK(cudaFree(flush));
    if(trace)OK(cudaFree(stamps));
}
