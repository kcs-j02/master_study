#include "../../gc_streams.cuh"
#include <iostream>
int main(){
    OK(cudaSetDevice(0));
    CUdevice d;CUdevResource full{},groups[4]{},rem{};
    OK(cuDeviceGet(&d,0));OK(cuDeviceGetDevResource(d,&full,CU_DEV_RESOURCE_TYPE_SM));
    for(int n=0;n<=112;n+=8){
        CU_DEV_SM_RESOURCE_GROUP_PARAMS p{};p.smCount=n;
        auto rc=cuDevSmResourceSplit(groups,1,&full,&rem,0,&p);
        std::cout<<n<<' '<<rc<<' '<<p.smCount<<' '<<groups[0].sm.smCount<<' '<<rem.sm.smCount<<'\n';
    }
}
