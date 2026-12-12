#pragma once
// Public kernels only. The four-task composition and the scheduler are local.
#include "../../proposed_method/05_green_context_execution.cuh"
#include "../scheduler_comparison/scheduler_algorithms.hpp"
#include <cuda_profiler_api.h>
#include <cub/device/device_segmented_reduce.cuh>
#include <thrust/iterator/permutation_iterator.h>
#include <thrust/functional.h>
#include <thrust/transform.h>
#include <thrust/execution_policy.h>
#include <array>
#include <fstream>
#include <iomanip>
#include <cstring>
namespace sched=scheduler_comparison;
struct Buffers {
  std::vector<void*> allocated;
  template<class T> T* make(size_t n) {
    T* ptr; CUDA_CHECK(cudaMalloc(&ptr,n*sizeof(T))); allocated.push_back(ptr);return ptr;
  }
  template<class T> T* read(std::ifstream& in,size_t n) {
    std::vector<T> host(n);
    in.read(reinterpret_cast<char*>(host.data()),n*sizeof(T));
    T* ptr=make<T>(n);
    CUDA_CHECK(cudaMemcpy(ptr,host.data(),n*sizeof(T),cudaMemcpyHostToDevice));
    return ptr;
  }
  ~Buffers(){for(auto ptr:allocated)cudaFree(ptr);}
};

template<class Workload>
int run_dag(int argc,char** argv) try {
  if(argc<8)throw std::invalid_argument("APP POLICY SM REPS PROFILE OUTPUT_DIR|- INPUT.bin ...");
  const std::string app=argv[1],mode=argv[2],dest=argv[6];
  const int gc=std::stoi(argv[3]),reps=std::stoi(argv[4]);
  const bool profile=std::stoi(argv[5]);
  if((mode!="id"&&mode!="rank"&&mode!="submit"&&mode!="place"&&mode!="serial") ||
      reps<1 || (profile && reps!=1) || gc<0 || gc>104 || gc%8 || (mode=="serial" && gc))
    throw std::invalid_argument("invalid parameters");
  std::vector<TaskSpec> tasks(4);
  for(int i=0;i<4;i++)tasks[i].id=i;
  tasks[2].preds={1};tasks[3].preds={0,2};
  sched::PlacementTrace trace;
  auto plan=sched::search_dag_structure(tasks,mode=="serial"?1:2,
              sched::Algorithm::DagStructure,&trace,mode=="id"||mode=="place");
  if(mode=="submit" || mode=="place") std::swap(trace.order[0],trace.order[1]);
  auto res=gc?create_green_context_resources({114-gc,gc}):create_normal_stream_resources(plan.schedule.stream_count,114);
  auto& streams=res.streams;
  auto stream=[&](int id){return streams.at(plan.schedule.task_stream.at(id));};
  cudaEvent_t start,done[4];
  CUDA_CHECK(cudaEventCreate(&start));
  for(auto& e:done) CUDA_CHECK(cudaEventCreate(&e));
  for(int arg=7;arg<argc;arg++){
    Workload w(app,argv[arg]);
    auto run=[&](){
      CUDA_CHECK(cudaEventRecord(start,streams[0]));
      if(streams.size()==2)CUDA_CHECK(cudaStreamWaitEvent(streams[1],start,0));
      for(int id:trace.order){
        for(int pred:tasks[id].preds)
          if(stream(id)!=stream(pred)) CUDA_CHECK(cudaStreamWaitEvent(stream(id),done[pred],0));
        w.launch(id,stream(id));
        CUDA_CHECK(cudaEventRecord(done[id],stream(id)));
      }
      CUDA_CHECK(cudaDeviceSynchronize());
      float elapsed;
      CUDA_CHECK(cudaEventElapsedTime(&elapsed,start,done[3]));
      return elapsed;
    };
    CUDA_CHECK(cudaDeviceSynchronize());
    for(int i=0;i<3;i++)run();
    std::vector<float> times(reps);
    if(profile)CUDA_CHECK(cudaProfilerStart());
    for(float& v:times)v=run();
    if(profile)CUDA_CHECK(cudaProfilerStop());
    auto output=w.output();
    CUDA_CHECK(cudaMemset(w.d,0xff,w.count*sizeof(float)));
    for(int id:{1,0,2,3})w.launch(id,streams[0]);
    CUDA_CHECK(cudaDeviceSynchronize());
    auto reference=w.output();
    if(std::memcmp(output.data(),reference.data(),w.count*sizeof(float)) ||
       !std::all_of(output.begin(),output.end(),[](float v){return std::isfinite(v);}))
      throw std::runtime_error("serial verification failed");
    if(dest!="-"){
      std::ofstream out(dest+"/"+app+"-"+std::to_string(arg-7)+".out",std::ios::binary);
      out.exceptions(std::ios::badbit|std::ios::failbit);
      out.write(reinterpret_cast<const char*>(output.data()),w.count*sizeof(float));
    }
    std::cout<<"verified_ms,"<<arg-7<<std::setprecision(10);
    for(float v:times)std::cout<<","<<v;
    std::cout<<"\n";
  }
  for(auto e:done)CUDA_CHECK(cudaEventDestroy(e));
  CUDA_CHECK(cudaEventDestroy(start));
  destroy_runtime_resources(res);
  return 0;
} catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}
