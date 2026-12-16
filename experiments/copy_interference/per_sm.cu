// Supplemental measurement only. The two barriers, timer and stores affect duration.
#define COPY_BENCH_LIBRARY
#include "copy.cu"
struct Span {unsigned sm, end_sm; unsigned long long start,stop;};
__device__ __forceinline__ unsigned sm_id(){
    unsigned id;
    asm volatile("mov.u32 %0, %%smid;" : "=r"(id));
    return id;
}
template<bool read_only>
__global__ void timed(const unsigned *src, unsigned *dst,int reps,unsigned *seen,Span *traces){
    unsigned sm=sm_id();
    auto start=now_ns();
    __syncthreads();
    for(int r=0;r<reps;r++){
        for(int i=blockIdx.x*blockDim.x+threadIdx.x;i<16*Mi/4;i+=blockDim.x*gridDim.x){
            auto v=load_l2(src+i);
            if constexpr(read_only){
                if(v==0xffffffffu)atomicAdd(seen,1u);
            }else{
                asm volatile("st.global.cg.u32 [%0], %1;" :: "l"(dst+i),"r"(v) : "memory");
            }
        }
    }
    __syncthreads();
    if(!threadIdx.x){
        auto stop=now_ns();
        traces[blockIdx.x]={sm,sm_id(),start,stop};
    }
}
int main(){
    Bench b;
    b.init(56);
    Span *spans;
    OK(cudaMalloc(&spans,4*64*sizeof(Span)));
    OK(cudaFuncSetAttribute(timed<false>,cudaFuncAttributePreferredSharedMemoryCarveout,100));
    OK(cudaFuncSetAttribute(timed<true>,cudaFuncAttributePreferredSharedMemoryCarveout,100));
    std::mt19937 rng(1847);
    puts("reps,round,mode,task,pass,block,sm,end_sm,start_ns,stop_ns");
    for(int reps:{1,32}){
        for(int k=-5;k<51;k++){
            std::array<Mode,2> order={SERIAL,PARALLEL};
            std::shuffle(order.begin(),order.end(),rng);
            for(auto mode:order){
                OK(cudaMemsetAsync(b.scratch,k&255,128*Mi,b.control));
                gate<<<1,1,0,b.control>>>(150000u);
                OK(cudaEventRecord(b.ready,b.control));
                for(int c=0;c<2;c++){
                    int j=mode==PARALLEL?(c^(k&1)):c;
                    auto stream=j?b.plan.b:b.plan.a;
                    OK(cudaStreamWaitEvent(stream,j&&mode==SERIAL?b.end[0]:b.ready,0));
                    auto *span=spans+j*128;
                    timed<false><<<b.plan.sm[j],1024,0,stream>>>(b.src[j],b.dst[j],reps,b.seen[j],span);
                    if(reps==1)timed<true><<<b.plan.sm[j],1024,0,stream>>>(b.src[j],b.dst[j],1,b.seen[j],span+64);
                    OK(cudaEventRecord(b.end[j],stream));
                }
                OK(cudaGetLastError());
                for(auto event:b.end)OK(cudaEventSynchronize(event));
                if(k<0)continue;
                Span output[256];
                OK(cudaMemcpy(output,spans,sizeof(output),cudaMemcpyDeviceToHost));
                for(int j=0;j<2;j++)for(int p=0;p<(reps==1?2:1);p++)
                    for(unsigned i=0;i<b.plan.sm[j];i++){
                        const auto &s=output[128*j+64*p+i];
                        printf("%d,%d,%s,%c,%d,%u,%u,%u,%llu,%llu\n",reps,k,names[mode],'A'+j,p,i,s.sm,s.end_sm,s.start,s.stop);
                    }
            }
        }
    }
    for(int j=0;j<2;j++){
        std::vector<unsigned> data(16*Mi/4);
        OK(cudaMemcpy(data.data(),b.dst[j],16*Mi,cudaMemcpyDeviceToHost));
        if(!std::equal(data.begin(),data.end(),b.host[j].begin()))throw std::runtime_error("bad copy");
        unsigned count;
        OK(cudaMemcpy(&count,b.seen[j],sizeof(count),cudaMemcpyDeviceToHost));
        if(count!=112)throw std::runtime_error("wrong sentinel count");
    }
    OK(cudaFree(spans));b.close();
}
