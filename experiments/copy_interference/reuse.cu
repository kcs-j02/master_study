// Diagnostic controls for the late A blocks. The original copy kernel is unchanged.
#define COPY_BENCH_LIBRARY
#include "copy.cu"

enum Choice { FULL, FRESH, ONCE, EVEN };
const char* labels[]={"repeat114","fresh114","once114","repeat112"};

// On 114-block launches, measured A blocks 112 and 113 start late.
// FRESH uses distinct read addresses for the first 31 passes of just these blocks.
// Keep the last pass unchanged to verify the same final output in every case.
__global__ void probe(const unsigned* src,unsigned* dst,int n,const unsigned* spare,int choice){
    const bool late=blockIdx.x>=112;
    const int passes=late && choice==ONCE ? 1:32;
    for(int r=0;r<passes;r++){
        const unsigned* p=src;
        if(late && choice==FRESH && r<31) p=spare+(2*r)*1024;
        for(int i=blockIdx.x*blockDim.x+threadIdx.x;i<n;i+=blockDim.x*gridDim.x){
            unsigned v=load_l2(p+i);
            asm volatile("st.global.cg.u32 [%0], %1;"::"l"(dst+i),"r"(v):"memory");
        }
    }
}
int main(){
    Bench b;b.init();
    if(b.plan.sm[0]!=56 || b.plan.sm[1]!=58)return 2;
    unsigned *spare;
    OK(cudaMalloc(&spare,Max+64*4096));
    OK(cudaMemcpy(spare,b.host[0].data(),Max,cudaMemcpyHostToDevice));
    OK(cudaMemcpy(spare+Max/4,b.host[1].data(),64*4096,cudaMemcpyHostToDevice));
    OK(cudaFuncSetAttribute(probe,cudaFuncAttributePreferredSharedMemoryCarveout,100));
    int resident=0;
    OK(cudaOccupancyMaxActiveBlocksPerMultiprocessor(&resident,probe,1024,0));
    if(resident!=2)return 3;
    std::mt19937 rng(505);
    puts("mib,config,trial");
    for(int size:{8,12,14,16,20,24,26,28,32}){
        int n=size*Mi/4;
        std::array<int,4> order={FULL,FRESH,ONCE,EVEN};
        for(int trial=-3;trial<5;trial++){
            std::shuffle(order.begin(),order.end(),rng);
            for(int choice:order){
                int grid=choice==EVEN?112:114;
                if(trial==-3)for(auto dst:b.dst)OK(cudaMemset(dst,0,size*Mi));
                OK(cudaMemsetAsync(b.scratch,trial&255,128*Mi,b.control));
                OK(cudaStreamSynchronize(b.control));
                if(trial>=0){
                    printf("%d,%s,%d\n",size,labels[choice],trial);
                    OK(cudaProfilerStart());
                }
                gate<<<1,1,0,b.control>>>(3000000u);
                OK(cudaEventRecord(b.ready,b.control));
                for(int k=0;k<2;k++){
                    int j=k^(trial&1);
                    auto stream=j?b.plan.b:b.plan.a;
                    OK(cudaStreamWaitEvent(stream,b.ready,0));
                    OK(cudaEventRecord(b.begin[j],stream));
                    probe<<<grid,1024,0,stream>>>(b.src[j],b.dst[j],n,spare,j?FULL:choice);
                    OK(cudaEventRecord(b.end[j],stream));
                }
                OK(cudaGetLastError());
                for(auto ev:b.end)OK(cudaEventSynchronize(ev));
                if(trial>=0)OK(cudaProfilerStop());
                float ab,ba;
                OK(cudaEventElapsedTime(&ab,b.begin[0],b.end[1]));
                OK(cudaEventElapsedTime(&ba,b.begin[1],b.end[0]));
                if(ab<=0 || ba<=0)return 4;
                if(trial==-3)for(int j=0;j<2;j++){
                    std::vector<unsigned> result(n);
                    OK(cudaMemcpy(result.data(),b.dst[j],size*Mi,cudaMemcpyDeviceToHost));
                    if(!std::equal(result.begin(),result.end(),b.host[j].begin()))return 5;
                }
            }
        }
        fprintf(stderr,"verified size=%d outputs, 2 blocks per SM, overlap\n",size);
    }
    OK(cudaFree(spare));b.close();
}
