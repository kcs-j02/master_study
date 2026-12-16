#include "streams.cuh"
#include <set>
#include <iostream>

struct Record {unsigned id;unsigned long long start,stop;};
__device__ __forceinline__ unsigned long long ns(){
    unsigned long long t;asm volatile("mov.u64 %0, %%globaltimer;" : "=l"(t));return t;
}
__global__ void busy(Record* trace,unsigned long long duration){
    if(!threadIdx.x){
        unsigned sm;asm volatile("mov.u32 %0, %%smid;" : "=r"(sm));
        auto a=ns();while(ns()-a<duration)__nanosleep(128);
        trace[blockIdx.x]={sm,a,ns()};
    }
    __syncthreads();
}
int main(){
    OK(cudaSetDevice(0));
    constexpr int n=114*2*90;
    Record *data;OK(cudaMalloc(&data,(n+256)*sizeof(Record)));
    std::vector<Record> log(n+256);
    int b;OK(cudaOccupancyMaxActiveBlocksPerMultiprocessor(&b,busy,1024,0));
    if(b!=2)return 2;
    std::cout<<"workers,trial,release_policy,worker_ids,main_before,main_after,shared_before,shared_after,early_releases,order,main_ms,last_worker_ms\n";
    for(auto sm:std::vector<std::vector<int>>{{16},{8,16,24,8}}){
        int k=sm.size()+1;
        AuxiliaryGC group(k);
        for(int trial=0;trial<12;trial++)for(int j=0;j<2;j++){
            bool early=(trial+j)%2==0;
            group.create(sm);group.start();
            int offset=n;
            for(int lane=1;lane<k;lane++){
                int count=b*sm[lane-1];
                busy<<<count,1024,0,group.stream(lane)>>>(data+offset,3000000+300000*(k-lane));
                offset+=count;group.seal(lane);
            }
            busy<<<n,1024,0,group.stream(0)>>>(data,100000);
            group.seal(0);
            auto result=group.finish(early);
            OK(cudaMemcpy(log.data(),data,offset*sizeof(Record),cudaMemcpyDeviceToHost));
            unsigned long long start=0,first=~0ULL,last=0;
            std::set<unsigned> worker,pre,post;
            for(int i=n;i<offset;i++){
                auto t=log[i];worker.insert(t.id);
                start=std::max(start,t.start);first=std::min(first,t.stop);last=std::max(last,t.stop);
            }
            if(start>=first)return 3;
            for(int i=0;i<n;i++){
                auto t=log[i];
                if(t.start>=start && t.stop<first)pre.insert(t.id);
                if(t.start>last)post.insert(t.id);
            }
            int x=0,y=0;
            for(auto id:worker){x+=pre.count(id);y+=post.count(id);}
            std::cout<<k-1<<','<<trial<<','<<(early?"as_done":"end")<<','<<worker.size()
                     <<','<<pre.size()<<','<<post.size()<<','<<x<<','<<y<<','<<result.released_before_main_end<<',';
            for(auto lane:result.order)std::cout<<lane;
            std::cout<<','<<result.main_ms<<','<<result.last_worker_ms<<'\n';
        }
    }
    OK(cudaFree(data));
}
