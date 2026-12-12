#include "joint.hpp"
#include <cuda.h>
#include <iostream>
int main(){
    CUdevice d;CUdevResource r{};
    if(cuInit(0)||cuDeviceGet(&d,0)||cuDeviceGetDevResource(d,&r,CU_DEV_RESOURCE_TYPE_SM))return 1;
    int align=r.sm.smCoscheduledAlignment;
    std::cout<<"width,sm,request,remainder,status\n";
    for(int k=2;k<=joint::limit;k++)
      for(auto &sm:joint::splits(r.sm.smCount,align,r.sm.minSmPartitionSize,k)){
        std::vector<CU_DEV_SM_RESOURCE_GROUP_PARAMS> par(k-1);
        std::vector<CUdevResource> parts(k);
        joint::Split asked;int remain=0;
        for(int x:sm)if(x%align)remain=x;else asked.push_back(x);
        if(int(asked.size())!=k-1)return 2;
        for(int j=0;j<k-1;j++)par[j].smCount=asked[j];
        CUresult code=cuDevSmResourceSplit(parts.data(),k-1,&r,&parts.back(),0,par.data());
        const char* name=nullptr;cuGetErrorName(code,&name);
        if(!code){
            for(int j=0;j<k-1;j++)if(int(parts[j].sm.smCount)!=asked[j])return 3;
            if(int(parts.back().sm.smCount)!=remain)return 4;
        }
        std::cout<<k<<','<<joint::format(sm)<<','<<joint::format(asked)<<','<<remain<<','<<name<<"\n";
      }
}
