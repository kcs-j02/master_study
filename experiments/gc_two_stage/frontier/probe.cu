#include "../../../gc_l2_study/gc_streams.cuh"
int main(){
    OK(cudaSetDevice(0));
    CUdevice dev; CUdevResource full{};
    OK(cuDeviceGet(&dev,0)); OK(cuDeviceGetDevResource(dev,&full,CU_DEV_RESOURCE_TYPE_SM));
    fprintf(stderr,"SMs=%u min=%u alignment=%u\n",full.sm.smCount,full.sm.minSmPartitionSize,full.sm.smCoscheduledAlignment);
    puts("requested,split_status,assigned,remainder,null_status,null_assigned,count_status,count_assigned");
    for (unsigned i=full.sm.minSmPartitionSize;i<=full.sm.smCount;i+=full.sm.smCoscheduledAlignment){
        CUdevResource part{},rest{},other{},alt{},rem{};
        CU_DEV_SM_RESOURCE_GROUP_PARAMS p{}; p.smCount=i;
        auto a=cuDevSmResourceSplit(&part,1,&full,&rest,0,&p);
        auto b=cuDevSmResourceSplit(&other,1,&full,nullptr,0,&p);
        unsigned count=1;
        auto c=cuDevSmResourceSplitByCount(&alt,&count,&full,&rem,0,i);
        printf("%u,%d,%u,%u,%d,%u,%d,%u\n",i,a,part.sm.smCount,rest.sm.smCount,b,other.sm.smCount,c,alt.sm.smCount);
    }
}
