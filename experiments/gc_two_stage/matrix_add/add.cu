#include "common.cuh"

int main(int argc,char**argv){
    const bool profile=argc==2 && std::string(argv[1])=="profile";
    if(argc>1&&!profile)return 2;
    OK(cudaSetDevice(0));
    cudaDeviceProp prop{}; OK(cudaGetDeviceProperties(&prop,0));
    CUdevice dev; CUdevResource full{};
    OK(cuDeviceGet(&dev,0)); OK(cuDeviceGetDevResource(dev,&full,CU_DEV_RESOURCE_TYPE_SM));
    int resident=0; OK(cudaOccupancyMaxActiveBlocksPerMultiprocessor(&resident,add,threads,0));
    fprintf(stderr,"device=%s sm=%d l2_bytes=%d grid=%d threads=%d resident=%d\n",
            prop.name,prop.multiProcessorCount,prop.l2CacheSize,grid,threads,resident);
    if(prop.multiProcessorCount!=114)throw std::runtime_error("expected H100 PCIe 114 SM");
    Stream normal{0},control{0};
    normal.init(dev,full); control.init(dev,full);
    std::array<Stream,4> aux={Stream{0},Stream{8},Stream{56},Stream{64}};
    for(auto &s:aux)s.init(dev,full);
    std::mt19937 input(125),order(8641);
    Task a,b; a.init(input); b.init(input);
    cudaEvent_t ready; OK(cudaEventCreate(&ready));
    void *flush; OK(cudaMalloc(&flush,flush_bytes));
    puts("side,reps,b_sm,round,first,a_us,b_us,total_us,overlap_us");
    for(int side:{1024,1536,2048,3072}) for(int reps:{1,32}){
        int n=side*side;
        for(int r=-6;r<(profile?6:52);r++){
            std::array<int,4> indices={0,1,2,3};
            std::shuffle(indices.begin(),indices.end(),order);
            for(int k:indices){
                auto &s=aux[k];
                if(r==-6){
                    OK(cudaMemset(a.z,0xff,n*4)); OK(cudaMemset(b.z,0xff,n*4));
                    OK(cudaDeviceSynchronize());
                }
                OK(cudaMemsetAsync(flush,r&255,flush_bytes,control.stream));
                OK(cudaStreamSynchronize(control.stream));
                if(profile&&r>=0)OK(cudaProfilerStart());
                OK(cudaLaunchHostFunc(control.stream,delay_release,nullptr));
                OK(cudaEventRecord(ready,control.stream));
                if(r&1)b.enqueue(s.stream,n,reps,ready);
                a.enqueue(normal.stream,n,reps,ready);
                if(!(r&1))b.enqueue(s.stream,n,reps,ready);
                OK(cudaEventSynchronize(a.stop)); OK(cudaEventSynchronize(b.stop));
                if(profile&&r>=0)OK(cudaProfilerStop());
                if(r==-6){a.check_result(n); b.check_result(n);}
                if(r<0)continue;
                double l=elapsed(ready,a.start), h=elapsed(ready,a.stop);
                double u=elapsed(ready,b.start), v=elapsed(ready,b.stop);
                printf("%d,%d,%d,%d,%c,%.6f,%.6f,%.6f,%.6f\n",side,reps,s.limit,r,
                       (r&1)?'B':'A',h-l,v-u,std::max(h,v)-std::min(l,u),
                       std::max(0.,std::min(h,v)-std::max(l,u)));
                fflush(stdout);
            }
        }
        fprintf(stderr,"verified both outputs for side=%d passes=%d all four settings\n",side,reps);
    }
    for(auto &s:aux)s.close();
    normal.close();control.close();a.close();b.close();OK(cudaEventDestroy(ready));OK(cudaFree(flush));
}
