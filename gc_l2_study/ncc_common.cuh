#pragma once
#include "gc_streams.cuh"
#ifndef NCC_IMAGES
#define NCC_IMAGES 2048
#endif
constexpr int tiles=NCC_IMAGES, templates=16, threads=256;
static_assert(tiles>0 && tiles%threads==0);
constexpr int outputs=tiles*templates;
__device__ float block_sum(float v) {
    __shared__ float sums[threads/32];
    int t=threadIdx.x;
    for (int d=16; d; d/=2) v+=__shfl_down_sync(0xffffffffu,v,d);
    if (!(t%32)) sums[t/32]=v;
    __syncthreads();
    v=t<threads/32?sums[t]:0.f;
    if (t<32) for (int d=16; d; d/=2) v+=__shfl_down_sync(0xffffffffu,v,d);
    __syncthreads();
    return v;
}
__global__ void prepare(float *x,int count) {
    unsigned i=blockIdx.x*blockDim.x+threadIdx.x;
    if (i>=count) return;
    unsigned z=i+12345;
    z=(z^(z>>16))*0x7feb352du;
    z=(z^(z>>15))*0x846ca68bu;
    x[i]=float((z^(z>>16))>>8)*0x1p-24f;
}
__global__ void correlations(const float *__restrict__ image,const float *__restrict__ w,
                             float *__restrict__ dots,int n) {
    int b=blockIdx.x;
    const float *x=image+b*n;
    for (int k=0;k<templates;k++) {
        float v=0;
        for (int j=threadIdx.x;j<n;j+=threads)
            v=fmaf(x[j],w[k*n+j],v);
        v=block_sum(v);
        if (!threadIdx.x) dots[b*templates+k]=v;
    }
}
template<bool variance>
__global__ void stats(const float *image, const float *mean, float *out,int n) {
    int b=blockIdx.x;
    float mu=variance?mean[b]:0.f, v=0;
    for (int j=threadIdx.x;j<n;j+=threads) {
        float x=image[b*n+j]-mu;
        v+=variance?x*x:x;
    }
    v=block_sum(v);
    if (!threadIdx.x) out[b]=variance?v:v/n;
}
__global__ void inverse(const float *ss,float *inv) {
    int b=blockIdx.x*blockDim.x+threadIdx.x;
    inv[b]=rsqrtf(fmaxf(ss[b],1e-20f));
}
__global__ void normalize(const float *dots,const float *inv,float *out) {
    int i=blockIdx.x*blockDim.x+threadIdx.x;
    out[i]=dots[i]*inv[i/templates];
}
float *allocate(int n) {
    float *p;
    OK(cudaMalloc(&p,size_t(n)*sizeof(float)));
    return p;
}
