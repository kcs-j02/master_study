#include "streams.cuh"
#include <set>
#include <iostream>

// Read SM IDs only in a standalone diagnostic, never in the application timing.
__device__ __forceinline__ unsigned long long now_ns(){
    unsigned long long t;asm volatile("mov.u64 %0, %%globaltimer;" : "=l"(t));return t;
}
__global__ void occupy(unsigned *ids, unsigned long long duration){
    unsigned id;asm volatile("mov.u32 %0, %%smid;" : "=r"(id));
    if(!threadIdx.x){
        ids[blockIdx.x]=id;
        auto start=now_ns();
        while(now_ns()-start<duration)__nanosleep(128);
    }
    __syncthreads();
}
int main(){
    OK(cudaSetDevice(0));
    constexpr int blocks=912;
    unsigned *dev;OK(cudaMalloc(&dev,6*blocks*sizeof(unsigned)));
    std::vector<unsigned> ids(6*blocks);
    int resident=0;OK(cudaOccupancyMaxActiveBlocksPerMultiprocessor(&resident,occupy,1024,0));
    if(resident!=2)return 2;
    std::cout<<"workers,trial,eligible_before,eligible_during,eligible_after,busy_distinct,free_distinct,after_release_distinct,worker_distinct,busy_overlap,idle_overlap,after_overlap,worker_ms,first_probe_ms,release_order\n";
    for(auto sm:std::vector<std::vector<int>>{{16},{8,16,24,8}}){
        int k=sm.size()+1;
        AuxiliaryGC group(k);
        cudaEvent_t first,initial;OK(cudaEventCreate(&first));OK(cudaEventCreate(&initial));
        for(int trial=0;trial<12;trial++){
            int before=group.available();group.create(sm);int during=group.available();
            group.start();OK(cudaEventRecord(initial,group.stream(0)));
            int offset=0;
            for(int j=1;j<k;j++){
                int count=sm[j-1]*resident;
                occupy<<<count,1024,0,group.stream(j)>>>(dev+offset,3000000+300000*(k-j));
                offset+=count;group.seal(j);
            }
            // Ensure workers are resident before the first primary probe.
            occupy<<<1,1024,0,group.stream(0)>>>(dev+5*blocks,100000);
            occupy<<<blocks,1024,0,group.stream(0)>>>(dev+blocks,40000);
            OK(cudaEventRecord(first,group.stream(0)));
            for(int j=1;j<k;j++)OK(cudaStreamSynchronize(group.stream(j)));
            // Idle workers are retained deliberately for this control.
            occupy<<<blocks,1024,0,group.stream(0)>>>(dev+2*blocks,40000);
            group.seal(0);
            auto done=group.finish(true);
            int after=group.available();
            occupy<<<blocks,1024,0,group.stream(0)>>>(dev+3*blocks,40000);
            OK(cudaStreamSynchronize(group.stream(0)));
            OK(cudaMemcpy(ids.data(),dev,4*blocks*sizeof(unsigned),cudaMemcpyDeviceToHost));
            float ms;OK(cudaEventElapsedTime(&ms,initial,first));
            std::set<unsigned> worker(ids.begin(),ids.begin()+offset);
            auto distinct=[&](int i){return std::set<unsigned>(ids.begin()+i*blocks,ids.begin()+(i+1)*blocks);};
            std::cout<<sm.size()<<','<<trial<<','<<before<<','<<during<<','<<after;
            for(int i=1;i<=3;i++)std::cout<<','<<distinct(i).size();
            std::cout<<','<<worker.size();
            for(int i=1;i<=3;i++){
                int shared=0;for(unsigned id:distinct(i))shared+=worker.count(id);
                std::cout<<','<<shared;
            }
            std::cout<<','<<done.last_worker_ms<<','<<ms<<',';
            for(int lane:done.order)std::cout<<lane;
            std::cout<<'\n';
        }
        OK(cudaEventDestroy(first));OK(cudaEventDestroy(initial));
    }
    OK(cudaFree(dev));
}
