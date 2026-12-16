#pragma once
#include "../matrix_add/common.cuh"

// Each CTA owns one contiguous quarter of its input matrix.
#ifndef INPUT_MIB
#define INPUT_MIB 32
#endif
static_assert(INPUT_MIB==16 || INPUT_MIB==32);
constexpr int N=INPUT_MIB*1024*1024/sizeof(float), blocks=4, nt=1024, portion=N/blocks;
constexpr int reserve=128*1024; // Only for the one-resident-CTA-per-SM model.
constexpr int sm_count=8;
template<int op> __global__ void matrix(const float* input,float* output) {
    // The two scale tasks reread their original input, never their own output.
    for (int pass=0;pass<(op==2 ? 1:2);++pass) {
        #pragma unroll 8
        for (int offset=threadIdx.x;offset<portion;offset+=nt) {
            int i=blockIdx.x*portion+offset;
            float v;
            asm volatile("ld.global.cg.f32 %0, [%1];":"=f"(v):"l"(input+i):"memory");
            float z=op==0?2.f*v:op==1?3.f*v:v+1.f;
            asm volatile("st.global.cg.f32 [%0], %1;"::"l"(output+i),"f"(z):"memory");
        }
    }
}
template<int op> void configure() {
    OK(cudaFuncSetAttribute(matrix<op>,cudaFuncAttributeMaxDynamicSharedMemorySize,reserve));
    int active=0;
    OK(cudaOccupancyMaxActiveBlocksPerMultiprocessor(&active,matrix<op>,nt,reserve));
    if(active!=1) throw std::runtime_error("expected one resident block per SM");
}
