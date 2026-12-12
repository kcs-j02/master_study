#include <cuda.h>
#include <iostream>
#include <vector>
void check(CUresult r){
    if(r!=CUDA_SUCCESS){ const char *msg=nullptr; cuGetErrorName(r,&msg); std::cerr<<msg<<"\n"; exit(1); }
}
int main(){
    check(cuInit(0));CUdevice dev;check(cuDeviceGet(&dev,0));
    CUdevResource full{};check(cuDeviceGetDevResource(dev,&full,CU_DEV_RESOURCE_TYPE_SM));
    std::cout<<"total="<<full.sm.smCount<<" min="<<full.sm.minSmPartitionSize
             <<" alignment="<<full.sm.smCoscheduledAlignment<<"\n";
    for (std::vector<unsigned> sizes:std::vector<std::vector<unsigned>>{{56},{58},{24,24,24,24},{24,24,24,24,18},{24,24,24,24,16}}) {
        std::vector<CU_DEV_SM_RESOURCE_GROUP_PARAMS> params(sizes.size());
        std::vector<CUdevResource> parts(sizes.size());
        CUdevResource rem{};
        std::cout<<"request";
        for(unsigned i=0;i<sizes.size();++i){params[i].smCount=sizes[i];std::cout<<" "<<sizes[i];}
        CUresult r=cuDevSmResourceSplit(parts.data(),parts.size(),&full,&rem,0,params.data());
        const char *msg=nullptr;check(cuGetErrorName(r,&msg));std::cout<<" -> "<<msg;
        if(r==CUDA_SUCCESS){
            std::cout<<" groups";
            for(auto &g:parts)std::cout<<" "<<g.sm.smCount;
            std::cout<<" remainder="<<rem.sm.smCount;
        }
        std::cout<<"\n";
    }
}
