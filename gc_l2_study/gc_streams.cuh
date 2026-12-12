#pragma once
#include <cuda.h>
#include <cuda_runtime.h>
#include <cuda_profiler_api.h>
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <random>
#include <string>
#include <vector>
void check(cudaError_t e, int line) {
    if (e != cudaSuccess) {
        fprintf(stderr, "%d: %s\n", line, cudaGetErrorString(e));
        exit(1);
    }
}
void check(CUresult e, int line) {
    if (e != CUDA_SUCCESS) {
        const char *msg = nullptr;
        cuGetErrorString(e,&msg);
        fprintf(stderr, "%d: %s\n", line, msg ? msg : "CUDA error");
        exit(1);
    }
}
#define OK(expr) check((expr),__LINE__)
struct Plan {
    const char *name;
    int kind; // 0 serial, 1 shared, 2 equal, 3 depth, 4 reverse
    cudaStream_t a{},b{};
    CUgreenCtx g[2]{};
    unsigned sm[2]{};
    void init(CUdevice device, const CUdevResource &full) {
        if (kind<2) {
            OK(cudaStreamCreateWithFlags(&a,cudaStreamNonBlocking));
            if (!kind) b=a;
            else OK(cudaStreamCreateWithFlags(&b,cudaStreamNonBlocking));
            return;
        }
        // One dot-product stage vs. three normalization stages. Exclude the join.
        const unsigned align=full.sm.smCoscheduledAlignment;
        const unsigned div=kind==2?2:4;
        unsigned first=std::max(full.sm.minSmPartitionSize,
            unsigned(std::round(double(full.sm.smCount)/(align*div)))*align);
        CUdevResource part[2]{};
        unsigned count=1;
        OK(cuDevSmResourceSplitByCount(part,&count,&full,part+1,0,first));
        if (count!=1 || !part[1].sm.smCount) exit(2);
        for (int i=0;i<2;i++) {
            CUdevResourceDesc desc;
            OK(cuDevResourceGenerateDesc(&desc,part+(i^(kind==4)),1));
            OK(cuGreenCtxCreate(g+i,desc,device,CU_GREEN_CTX_DEFAULT_STREAM));
            OK(cuGreenCtxStreamCreate(i?&b:&a,g[i],CU_STREAM_NON_BLOCKING,0));
            CUdevResource actual{};
            OK(cuGreenCtxGetDevResource(g[i],&actual,CU_DEV_RESOURCE_TYPE_SM));
            sm[i]=actual.sm.smCount;
        }
        if (sm[0]+sm[1]!=full.sm.smCount) exit(3);
    }
    void close() {
        OK(cudaStreamDestroy(a));
        if (kind) OK(cudaStreamDestroy(b));
        if (kind>=2) for (auto ctx:g) OK(cuGreenCtxDestroy(ctx));
    }
};
