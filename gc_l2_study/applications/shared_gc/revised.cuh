#pragma once
#include "policy.hpp"
#include <algorithm>
#include <cstdint>
#include <map>
#include <stdexcept>
#include <vector>

// Static policy validated in experiments/gc_two_stage/block_validation.
// The ordinary stream may run on the same SMs as the shared auxiliary GC.
namespace shared_gc {
struct Blocks {
    std::int64_t total=0, auxiliary=0;
};
using Layers=std::map<std::pair<int,int>,Blocks>; // (DAG depth, blocks per SM)

inline std::int64_t rounds(const Layers& layers,int device,int sm){
    auto ceildiv=[](std::int64_t n,std::int64_t d){return n/d+(n%d!=0);};
    std::int64_t sum=0;
    for(const auto& [key,load]:layers){
        const std::int64_t r=key.second;
        sum+=std::max(ceildiv(load.total,r*device),ceildiv(load.auxiliary,r*sm));
    }
    return sum;
}

inline int revised(const Layers& layers,int device,int unit){
    const int half=width(device,unit);
    // Fewer SMs cannot reduce either bound. On a tie, keep the half budget.
    const int larger=half+unit;
    return larger<=device && rounds(layers,device,larger)<rounds(layers,device,half)
        ? larger : half;
}

// Capture launch descriptors only. The graph is never instantiated or launched.
// Task submission must enqueue one kernel and have no other side effects on data.
template<class Tasks>
Layers describe(const Tasks& tasks,const std::vector<int>& lanes){
    if(lanes.size()!=tasks.size())throw std::invalid_argument("missing task lane");
    struct Stream {
        cudaStream_t s{};
        ~Stream(){if(s)cudaStreamDestroy(s);}
    } stream;
    OK(cudaStreamCreateWithFlags(&stream.s,cudaStreamNonBlocking));
    Layers layers;
    std::vector<int> depth(tasks.size());
    for(size_t t=0;t<tasks.size();++t){
        for(int parent:tasks[t].pred){
            if(parent<0||size_t(parent)>=t)throw std::invalid_argument("expected topological task IDs");
            depth[t]=std::max(depth[t],depth[parent]+1);
        }
        struct Graph {
            cudaGraph_t g{};
            ~Graph(){if(g)cudaGraphDestroy(g);}
        } graph;
        OK(cudaStreamBeginCapture(stream.s,cudaStreamCaptureModeThreadLocal));
        try {
            tasks[t].submit(stream.s);
        } catch(...) {
            cudaStreamEndCapture(stream.s,&graph.g);
            throw;
        }
        OK(cudaStreamEndCapture(stream.s,&graph.g));
        size_t n=0;
        OK(cudaGraphGetNodes(graph.g,nullptr,&n));
        std::vector<cudaGraphNode_t> nodes(n);
        OK(cudaGraphGetNodes(graph.g,nodes.data(),&n));
        int kernels=0;
        for(auto node:nodes){
            cudaGraphNodeType type;
            OK(cudaGraphNodeGetType(node,&type));
            if(type!=cudaGraphNodeTypeKernel)continue;
            cudaKernelNodeParams p{};
            OK(cudaGraphKernelNodeGetParams(node,&p));
            const int threads=p.blockDim.x*p.blockDim.y*p.blockDim.z;
            const auto count=std::int64_t(p.gridDim.x)*p.gridDim.y*p.gridDim.z;
            int resident=0;
            OK(cudaOccupancyMaxActiveBlocksPerMultiprocessor(&resident,p.func,threads,p.sharedMemBytes));
            if(resident<=0||count<=0)throw std::logic_error("invalid launch geometry");
            auto& load=layers[{depth[t],resident}];
            load.total+=count;
            if(lanes[t]!=0)load.auxiliary+=count;
            ++kernels;
        }
        if(kernels!=1)throw std::logic_error("expected one kernel per task");
    }
    return layers;
}
}
