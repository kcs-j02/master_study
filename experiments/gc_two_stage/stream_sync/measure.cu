// Stream placement for the graph A -> C, B independent. Reuse P11's kernels.
#define INPUT_MIB 16
#include "../reuse_order/matrix.cuh"
int main(){
    OK(cudaSetDevice(0));
    cudaDeviceProp prop{}; OK(cudaGetDeviceProperties(&prop,0));
    CUdevice dev; CUdevResource full{};
    OK(cuDeviceGet(&dev,0));OK(cuDeviceGetDevResource(dev,&full,CU_DEV_RESOURCE_TYPE_SM));
    Stream gc{sm_count}; gc.init(dev,full);
    configure<0>();configure<1>();configure<2>();
    fprintf(stderr,"%s GC=%d SM, input=%d MiB, blocks=%d, threads=%d, resident=1\n",prop.name,sm_count,INPUT_MIB,blocks,nt);
    cudaStream_t s[3]={gc.stream},control;
    for(int j:{1,2})OK(cuGreenCtxStreamCreate(&s[j],gc.ctx,CU_STREAM_NON_BLOCKING,0));
    OK(cuGreenCtxStreamCreate(&control,gc.ctx,CU_STREAM_NON_BLOCKING,0));
    cudaEvent_t start,stop,edge,doneB,doneC;
    for(auto p:{&start,&stop})OK(cudaEventCreate(p));
    for(auto p:{&edge,&doneB,&doneC})OK(cudaEventCreateWithFlags(p,cudaEventDisableTiming));
    float *x,*y,*a,*b,*c;
    for(float **p:{&x,&y,&a,&b,&c})OK(cudaMalloc(p,N*4));
    void *scrub;OK(cudaMalloc(&scrub,flush_bytes));
    std::vector<float>X(N),Y(N),out(N);
    std::mt19937 rng(12345);
    for(int i=0;i<N;++i){X[i]=(rng()&65535)/65536.f;Y[i]=(rng()&65535)/65536.f;}
    OK(cudaMemcpy(x,X.data(),4*N,cudaMemcpyHostToDevice));
    OK(cudaMemcpy(y,Y.data(),4*N,cudaMemcpyHostToDevice));
    OK(cudaDeviceSynchronize());
    constexpr int rounds=400;
    std::vector<int> first(rounds);
    for(int i=0;i<rounds;i++)first[i]=i%2;
    std::shuffle(first.begin(),first.end(),rng);
    puts("pair,slot,placement,edge_waits,total_us");
    for(int r=-30;r<rounds;r++)for(int slot=0;slot<2;slot++){
        bool separate=slot^(r<0?0:first[r]);
        auto sc=s[separate?2:0];
        bool verify=(r==-30||r==rounds-1);
        if(verify)for(auto p:{a,b,c})OK(cudaMemsetAsync(p,255,4*N,control));
        OK(cudaMemsetAsync(scrub,(r+31)&255,flush_bytes,control));
        OK(cudaLaunchHostFunc(control,delay_release,nullptr));
        OK(cudaEventRecord(start,control));
        for(auto stream:s)OK(cudaStreamWaitEvent(stream,start,0));
        matrix<0><<<blocks,nt,reserve,s[0]>>>(x,a);
        matrix<1><<<blocks,nt,reserve,s[1]>>>(y,b);
        int waits=0;
        if(separate){
            OK(cudaEventRecord(edge,s[0]));
            OK(cudaStreamWaitEvent(sc,edge,0));++waits;
        }
        matrix<2><<<blocks,nt,reserve,sc>>>(a,c);
        OK(cudaEventRecord(doneB,s[1]));
        OK(cudaEventRecord(doneC,sc));
        OK(cudaStreamWaitEvent(control,doneB,0));
        OK(cudaStreamWaitEvent(control,doneC,0));
        OK(cudaEventRecord(stop,control));OK(cudaGetLastError());
        OK(cudaEventSynchronize(stop));
        if(r>=0)printf("%d,%d,%s,%d,%.6f\n",r,slot,separate?"separate":"same",waits,elapsed(start,stop));
        if(verify)for(auto p:{a,b,c}){
            OK(cudaMemcpy(out.data(),p,N*4,cudaMemcpyDeviceToHost));
            for(int i=0;i<N;i++)if(out[i]!=(p==a?2*X[i]:p==b?3*Y[i]:2*X[i]+1))return 3;
        }
    }
    fprintf(stderr,"verified all outputs for both placements, %d pairs\n",rounds);
    for(auto e:{start,stop,edge,doneB,doneC})OK(cudaEventDestroy(e));
    for(auto stream:{s[1],s[2],control})OK(cudaStreamDestroy(stream));
    gc.close();
    for(auto p:{x,y,a,b,c})OK(cudaFree(p));
    OK(cudaFree(scrub));
    return 0;
}
