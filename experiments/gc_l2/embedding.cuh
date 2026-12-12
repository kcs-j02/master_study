#pragma once
// Two independent feature tables. One warp computes one 128-float bag sum.
#include "../../proposed_method/05_green_context_execution.cuh"
#include <cuda_profiler_api.h>
#include <cstdio>
#include <cstdint>

__host__ __device__ unsigned mix(unsigned x) {
  x ^= x >> 16; x *= 0x7feb352du; x ^= x >> 15; x *= 0x846ca68bu;
  return x ^ (x >> 16);
}
__global__ void fill_table(float* data,int n,unsigned seed) {
  for(int i=blockIdx.x*blockDim.x+threadIdx.x;i<n;i+=gridDim.x*blockDim.x)
    data[i]=(int(mix(seed+i)>>24)-128)*(1.f/128);
}
__global__ void fill_indices(int* ptr,int n,int rows,unsigned seed) {
  for(int i=blockIdx.x*blockDim.x+threadIdx.x;i<n;i+=gridDim.x*blockDim.x)
    ptr[i]=__umulhi(mix(i+seed),unsigned(rows));
}
__global__ void bag_sum(const float4* __restrict__ table,const int* __restrict__ ids,
                        float4* __restrict__ output,int n,int length) {
  for(int bag=(blockIdx.x*blockDim.x+threadIdx.x)/32;bag<n;bag+=gridDim.x*(blockDim.x/32)){
    int lane=threadIdx.x%32;
    float4 s={};
    for(int j=0;j<length;j+=8){
      float4 x[8];
      #pragma unroll
      for(int k=0;k<8;k++) x[k]=table[ids[bag*length+j+k]*32+lane];
      #pragma unroll
      for(int k=0;k<8;k++){
        s.x+=x[k].x; s.y+=x[k].y; s.z+=x[k].z; s.w+=x[k].w;
      }
    }
    output[bag*32+lane]=s;
  }
}
#ifdef LONG_HISTORY
constexpr int bags=4096, max_length=1024;
#else
constexpr int bags=65536, max_length=64;
#endif
struct Table {
  float4 *table,*out;
  int *ids;
  int rows,length;
  unsigned seed;
  cudaStream_t stream;
  Table(cudaStream_t s,int mb,unsigned seed):seed(seed),stream(s){
    CUDA_CHECK(cudaMalloc(&table,mb<<20));
    CUDA_CHECK(cudaMalloc(&ids,bags*max_length*sizeof(int)));
    CUDA_CHECK(cudaMalloc(&out,bags*512));
    fill_table<<<1024,256>>>((float*)table,mb<<18,seed);
  }
  void prepare(int mb,int count) {
    rows=mb*2048; length=count;
    fill_indices<<<1024,256>>>(ids,bags*length,rows,seed+123456789);
  }
  void launch(int blocks){
    bag_sum<<<blocks,256,0,stream>>>(table,ids,out,bags,length);
  }
  void verify() {
    std::vector<float> values(bags*128);
    CUDA_CHECK(cudaMemcpy(values.data(),out,bags*512,cudaMemcpyDeviceToHost));
    for(int i=0;i<bags;i++){
      int lane=mix(i)%128;
      float ref=0;
      for(int k=0;k<length;k++){
        unsigned row=(uint64_t(mix(seed+123456789+i*length+k))*rows)>>32;
        ref+=(int(mix(seed+128*row+lane)>>24)-128)*(1.f/128);
      }
      if(values[i*128+lane]!=ref) throw std::runtime_error("incorrect bag sum");
    }
  }
  ~Table(){ cudaFree(table);cudaFree(ids);cudaFree(out); }
};
