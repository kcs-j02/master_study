#include "matrix.cuh"

int main(int argc,char**argv) {
    if(argc!=2)return 2;
    std::string mode(argv[1]);
    bool profile=mode=="profile";
    if(!profile && mode!="time")return 2;
    OK(cudaSetDevice(0));
    cudaDeviceProp prop{}; OK(cudaGetDeviceProperties(&prop,0));
    CUdevice dev; CUdevResource full{};
    OK(cuDeviceGet(&dev,0)); OK(cuDeviceGetDevResource(dev,&full,CU_DEV_RESOURCE_TYPE_SM));
    Stream gc{sm_count}; gc.init(dev,full);
    configure<0>(); configure<1>(); configure<2>();
    auto s=gc.stream;
    fprintf(stderr,"%s physical_sm=%d gc_sm=%d L2=%d blocks=%d threads=%d smem=%d resident=1 mode=%s input_MiB=%d\n",
            prop.name,prop.multiProcessorCount,sm_count,prop.l2CacheSize,blocks,nt,reserve,argv[1],INPUT_MIB);
    float *x,*y,*a,*b,*c;
    for(float** ptr:{&x,&y,&a,&b,&c}) OK(cudaMalloc(ptr,N*sizeof(float)));
    void *scrub; OK(cudaMalloc(&scrub,flush_bytes));
    std::vector<float> X(N),Y(N),got(N);
    std::mt19937 rng(12345);
    for(int i=0;i<N;++i){X[i]=float(rng()&0xffff)/65536.f; Y[i]=float(rng()&0xffff)/65536.f;}
    OK(cudaMemcpy(x,X.data(),N*4,cudaMemcpyHostToDevice)); OK(cudaMemcpy(y,Y.data(),N*4,cudaMemcpyHostToDevice));
    OK(cudaDeviceSynchronize());
    cudaEvent_t first,last; OK(cudaEventCreate(&first)); OK(cudaEventCreate(&last));
    auto check_all=[&](){
        for(auto p:{a,b,c}){
            OK(cudaMemcpy(got.data(),p,N*4,cudaMemcpyDeviceToHost));
            for(int i=0;i<N;++i)
                if(got[i]!=(p==a?2*X[i]:p==b?3*Y[i]:2*X[i]+1))throw std::runtime_error("wrong output");
        }
    };
    int rounds=profile?6:200;
    std::vector<int> first_acb(rounds,0);
    for(int i=1;i<rounds;i+=2)first_acb[i]=1;
    std::mt19937 perm(944);
    if(!profile)std::shuffle(first_acb.begin(),first_acb.end(),perm);
    if(!profile)puts("pair,slot,order,total_us");
    for(int r=profile?-2:-30;r<rounds;++r){
        for(int slot=0;slot<2;++slot){
            bool acb=slot^(r>=0?first_acb[r]:0);
            if(r==-2){
                for(auto p:{a,b,c})OK(cudaMemsetAsync(p,0xff,N*4,s));
            }
            // Identical out-of-range cache conditioning before each launch sequence.
            OK(cudaMemsetAsync(scrub,(r+50)&255,flush_bytes,s));
            OK(cudaStreamSynchronize(s));
            if(profile && r>=0)OK(cudaProfilerStart());
            if(!profile) OK(cudaEventRecord(first,s));
            matrix<0><<<blocks,nt,reserve,s>>>(x,a);
            if(!acb) matrix<1><<<blocks,nt,reserve,s>>>(y,b);
            matrix<2><<<blocks,nt,reserve,s>>>(a,c);
            if(acb) matrix<1><<<blocks,nt,reserve,s>>>(y,b);
            if(!profile) OK(cudaEventRecord(last,s));
            OK(cudaGetLastError()); OK(cudaStreamSynchronize(s));
            if(profile && r>=0){
                OK(cudaProfilerStop());
                fprintf(stderr,"pair=%d slot=%d order=%s\n",r,slot,acb?"ACB":"ABC");
            }
            if(!profile && r>=0)printf("%d,%d,%s,%.6f\n",r,slot,acb?"ACB":"ABC",elapsed(first,last));
            if(r==-2||r==rounds-1)check_all();
        }
    }
    fprintf(stderr,"All outputs verified for both orders, %d pairs.\n",rounds);
    OK(cudaEventDestroy(first));OK(cudaEventDestroy(last));gc.close();
    for(auto p:{x,y,a,b,c}) OK(cudaFree(p));
    OK(cudaFree(scrub));
}
