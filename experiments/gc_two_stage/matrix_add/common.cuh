#pragma once
#include "../../../gc_l2_study/gc_streams.cuh"
#include <stdexcept>
#include <chrono>
#include <thread>

// Delay the common release event so profiler launch overhead cannot stagger A and B.
static void CUDART_CB delay_release(void*){
    std::this_thread::sleep_for(std::chrono::microseconds(800));
}

// Two independent FP32 matrix additions. Every pass reads and writes global
// memory. Bypass L1 on both paths to make the L2 experiment reproducible.
constexpr int grid=512, threads=256, max_side=3072;
constexpr size_t flush_bytes=128ull<<20;
__device__ __forceinline__ void add_elements(const float* x,const float* y,float* z,int n,int passes) {
    for(int r=0;r<passes;++r) {
        for(int i=blockIdx.x*blockDim.x+threadIdx.x;i<n;i+=blockDim.x*gridDim.x){
            float a,b;
            asm volatile("ld.global.cg.f32 %0, [%1];":"=f"(a):"l"(x+i):"memory");
            asm volatile("ld.global.cg.f32 %0, [%1];":"=f"(b):"l"(y+i):"memory");
            asm volatile("st.global.cg.f32 [%0], %1;"::"l"(z+i),"f"(a+b):"memory");
        }
    }
}
__global__ void add(const float* x,const float* y,float* z,int n,int passes) {
    add_elements(x,y,z,n,passes);
}
struct Task {
    float *x{},*y{},*z{};
    std::vector<float> expected;
    cudaEvent_t start{},stop{};
    void init(std::mt19937 &rng){
        int n=max_side*max_side;
        std::vector<float> u(n),v(n);
        expected.resize(n);
        for(int i=0;i<n;i++){
            u[i]=float(rng()&0xffff)/65536.f;
            v[i]=float(rng()&0xffff)/65536.f;
            expected[i]=u[i]+v[i];
        }
        OK(cudaMalloc(&x,n*4)); OK(cudaMalloc(&y,n*4)); OK(cudaMalloc(&z,n*4));
        OK(cudaMemcpy(x,u.data(),n*4,cudaMemcpyHostToDevice));
        OK(cudaMemcpy(y,v.data(),n*4,cudaMemcpyHostToDevice));
        OK(cudaEventCreate(&start)); OK(cudaEventCreate(&stop));
    }
    void enqueue(cudaStream_t stream,int n,int reps,cudaEvent_t ready){
        OK(cudaStreamWaitEvent(stream,ready,0));
        OK(cudaEventRecord(start,stream));
        add<<<grid,threads,0,stream>>>(x,y,z,n,reps);
        OK(cudaGetLastError());
        OK(cudaEventRecord(stop,stream));
    }
    void check_result(int n){
        std::vector<float> result(n);
        OK(cudaMemcpy(result.data(),z,n*4,cudaMemcpyDeviceToHost));
        if(!std::equal(result.begin(),result.end(),expected.begin()))
            throw std::runtime_error("incorrect sum");
    }
    void close(){
        OK(cudaEventDestroy(start)); OK(cudaEventDestroy(stop));
        OK(cudaFree(x)); OK(cudaFree(y)); OK(cudaFree(z));
    }
};
struct Stream {
    int limit;
    CUgreenCtx ctx{};
    cudaStream_t stream{};
    void init(CUdevice dev,CUdevResource full){
        if(limit==0){
            OK(cudaStreamCreateWithFlags(&stream,cudaStreamNonBlocking));
            return;
        }
        CUdevResource part{},rest{},actual{};
        unsigned count=1;
        OK(cuDevSmResourceSplitByCount(&part,&count,&full,&rest,0,limit));
        if(count!=1)throw std::runtime_error("invalid partition");
        CUdevResourceDesc desc;
        OK(cuDevResourceGenerateDesc(&desc,&part,1));
        OK(cuGreenCtxCreate(&ctx,desc,dev,CU_GREEN_CTX_DEFAULT_STREAM));
        OK(cuGreenCtxStreamCreate(&stream,ctx,CU_STREAM_NON_BLOCKING,0));
        OK(cuGreenCtxGetDevResource(ctx,&actual,CU_DEV_RESOURCE_TYPE_SM));
        if(actual.sm.smCount!=unsigned(limit))throw std::runtime_error("SM count mismatch");
    }
    void close(){ OK(cudaStreamDestroy(stream)); if(ctx)OK(cuGreenCtxDestroy(ctx)); }
};
double elapsed(cudaEvent_t a,cudaEvent_t b) {
    float ms; OK(cudaEventElapsedTime(&ms,a,b)); return ms*1000.;
}
