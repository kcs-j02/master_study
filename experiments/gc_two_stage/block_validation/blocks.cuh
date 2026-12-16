#pragma once
#include <map>
#include <tuple>
#include <cstdint>
#include <vector>
#include <algorithm>
#include <iostream>

// Record the submitted launch descriptors without executing the captured graph.
// A row is a topological depth and a common per-SM residency limit.
namespace block_width {
using Count = int64_t;
struct Load { Count total=0, aux=0; };
using Layers = std::map<std::pair<int,int>,Load>;

inline Layers capture(const std::vector<Unit>& tasks, const stage::Structure& dag,
                      const dag::Schedule& z) {
    Layers result;
    cudaStream_t stream;
    OK(cudaStreamCreateWithFlags(&stream,cudaStreamNonBlocking));
    for(auto item:z) {
        cudaGraph_t graph;
        OK(cudaStreamBeginCapture(stream,cudaStreamCaptureModeThreadLocal));
        tasks[item.task].submit(stream);
        OK(cudaStreamEndCapture(stream,&graph));
        size_t n=0;
        OK(cudaGraphGetNodes(graph,nullptr,&n));
        std::vector<cudaGraphNode_t> nodes(n);
        OK(cudaGraphGetNodes(graph,nodes.data(),&n));
        int kernels=0;
        for(auto node:nodes) {
            cudaGraphNodeType type;
            OK(cudaGraphNodeGetType(node,&type));
            if(type!=cudaGraphNodeTypeKernel)continue;
            cudaKernelNodeParams p{};
            OK(cudaGraphKernelNodeGetParams(node,&p));
            const int threads=p.blockDim.x*p.blockDim.y*p.blockDim.z;
            const Count blocks=Count(p.gridDim.x)*p.gridDim.y*p.gridDim.z;
            int r=0;
            OK(cudaOccupancyMaxActiveBlocksPerMultiprocessor(&r,p.func,threads,p.sharedMemBytes));
            if(!r||!blocks)throw std::logic_error("invalid kernel descriptor");
            auto &v=result[{dag.depth[item.task],r}];
            v.total+=blocks;
            if(item.stream!=0)v.aux+=blocks;
            ++kernels;
        }
        OK(cudaGraphDestroy(graph));
        if(kernels!=1)throw std::logic_error("expected a single kernel per task");
    }
    OK(cudaStreamDestroy(stream));
    return result;
}

struct Cost { Count local=0, combined=0, waste=0; };
inline Cost estimate(const Layers& layers,int width,int device) {
    auto ceildiv=[](Count a,Count b){return (a+b-1)/b;};
    Cost c;
    for(const auto& kv: layers) {
        const Count r=kv.first.second;
        const Load& v=kv.second;
        const Count waves=ceildiv(v.aux,r*width);
        c.local+=waves;
        c.combined+=std::max(waves,ceildiv(v.total,r*device));
        c.waste+=waves*r*width-v.aux;
    }
    return c;
}
struct Choice { int tail,guard; };
inline Choice choose(const Layers& layers,int half,int unit,int device) {
    Cost base=estimate(layers,half,device);
    Choice result{half,half};
    for(int w:{half-unit,half+unit}) {
        if(w<unit||w>device)continue;
        Cost c=estimate(layers,w,device);
        Cost t=estimate(layers,result.tail,device);
        if(std::tie(c.local,c.waste)<std::tie(t.local,t.waste))result.tail=w;
        // No increase in auxiliary waves. Only expand above half if the
        // lower bound including stream zero also drops.
        if(c.local>base.local || (w>half && c.combined>=base.combined))continue;
        Cost g=estimate(layers,result.guard,device);
        if(std::tie(c.combined,c.waste)<std::tie(g.combined,g.waste))result.guard=w;
    }
    return result;
}
}
