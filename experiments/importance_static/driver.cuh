#pragma once
// Calibration and evaluation share the same compiled kernels and launch path.
#include "../gc_l2/embedding.cuh"
#include "../scheduler_comparison/scheduler_algorithms.hpp"
#include <array>
#include <cstring>
#include <iomanip>
namespace sc = scheduler_comparison;

__global__ void rectify(float* x, int n) {
  int i=blockIdx.x*blockDim.x+threadIdx.x;
  if(i<n) x[i]=fmaxf(x[i],0.0f);
}
__global__ void dot_product(const float* a, const float* b, float* out) {
  int i=blockIdx.x*blockDim.x+threadIdx.x;
  float value=0;
  #pragma unroll
  for(int k=0;k<4;k++) value+=a[4*i+k]*b[4*i+k];
  for(int d=16;d;d>>=1) value+=__shfl_down_sync(0xffffffff,value,d);
  if(i%32==0) out[i/32]=value;
}

// A and B are tied in the original pair. In the extended DAG, B has
// the lower numeric ID so that ID order differs from critical-path order.
struct Plan {
  bool extended;
  int a,b;
  std::vector<TaskSpec> tasks;
  sc::PlacementTrace trace;
  sc::Decision decision;
  Plan(std::string graph,std::string policy):extended(graph=="dag"),
      a(extended?1:0),b(1-a),tasks(extended?4:2) {
    if(graph!="pair" && !extended) throw std::invalid_argument("unknown graph");
    if(policy!="rank" && policy!="id" && policy!="serial") throw std::invalid_argument("unknown policy");
    for(int i=0;i<int(tasks.size());i++) tasks[i].id=i;
    if(extended){tasks[2].preds={a}; tasks[3].preds={b,2};}
    decision=sc::search_dag_structure(tasks,policy=="serial"?1:2,
                                     sc::Algorithm::DagStructure,&trace,policy=="id");
  }
  int stream(int id) const {return decision.schedule.task_stream.at(id);}
  void print() const {
    std::cout<<"{\"order\":[";
    bool comma=false;
    for(int id:trace.order){
      if(comma) std::cout<<",";
      std::cout<<"{\"task\":\""<<(id==a?"A":id==b?"B":id==2?"C":"D")
               <<"\",\"id\":"<<id<<",\"rank\":"<<trace.rank.at(id)<<",\"stream\":"<<stream(id)<<"}";
      comma=true;
    }
    std::cout<<"],\"initial\":"<<(decision.sm_counts.size()==1?0:decision.sm_counts.at(1))
             <<",\"candidates\":[0";
    if(decision.sm_counts.size()>1)
      for(const auto& c:sc::feasible_sm_allocations(2)) std::cout<<","<<c.at(1);
    std::cout<<"]}\n";
  }
};

