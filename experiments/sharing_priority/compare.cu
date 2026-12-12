#include "../public_priority/public_ops.cuh"
#include "../public_priority/numeric_ops.cuh"
#include "sharing.hpp"
#include <random>
#include <numeric>

namespace sh=sharing;
// Bind semantic kernel inputs at the host call site. No L2 counter or timing is used.
sh::Choice inputs(const Workload& w){
  if(w.name!="graph") throw std::invalid_argument("expected graph");
  const auto n=w.n,m=w.m;
  return sh::select({sh::read(w.r,n+1),sh::read(w.t,m),sh::read(w.x,n)},
                    {sh::read(w.p,n+1),sh::read(w.q,m),sh::read(w.y,n)},
                    {sh::read(w.p,n+1),sh::read(w.q,m),sh::read(w.a,n)});
}
sh::Choice inputs(const Numeric& w){
  const auto n=w.n,m=w.m;
  if(w.image) return sh::select({sh::read(w.x,n*m*3)},{sh::read(w.x,n*m*3)},
                                 {sh::read(w.a,n*m*3)});
  return sh::select({sh::read(w.ptr,n+1),sh::read(w.col,m),sh::read(w.weights,m),sh::read(w.x,n)},
                    {sh::read(w.tptr,n+1),sh::read(w.tcol,m),sh::read(w.tweights,m),sh::read(w.y,n)},
                    {sh::read(w.tptr,n+1),sh::read(w.tcol,m),sh::read(w.tweights,m),sh::read(w.a,n)});
}

struct Plan {
  std::string key;
  std::vector<int> order;
  std::array<int,4> stream;
};
Plan make_plan(const std::vector<TaskSpec>& dag,std::string key){
  auto alg=sched::Algorithm::DagStructure;
  if(key=="hlf")alg=sched::Algorithm::Hlfnet;
  if(key=="scf")alg=sched::Algorithm::Scfnet;
  sched::PlacementTrace trace;
  auto sched_result=sched::search_dag_structure(dag,2,alg,&trace,key=="id");
  if(key=="bfirst")std::swap(trace.order.at(0),trace.order.at(1));
  Plan p{key,trace.order,{}};
  std::array<bool,4> seen{};
  for(int t:p.order){
    for(int pred:dag[t].preds) if(!seen[pred])throw std::logic_error("dependency violated");
    seen[t]=true;
    p.stream[t]=sched_result.schedule.task_stream.at(t);
  }
  return p;
}

template<class W>
void compare(W& w,const std::string& name,RuntimeResources& res,int gc,int trial,std::mt19937& rng){
  std::vector<TaskSpec> tasks(4);
  for(int i=0;i<4;++i)tasks[i].id=i;
  tasks[2].preds={1};tasks[3].preds={0,2};
  std::vector<Plan> plans;
  for(auto key:{"rank","bfirst","hlf","scf","id"})plans.push_back(make_plan(tasks,key));
  auto pick=inputs(w);
  std::cout<<"select,"<<name<<","<<gc<<","<<trial<<","<<pick.ab<<","<<pick.bc<<","
           <<(pick.b_first()?"bfirst":"rank")<<"\n";
  auto& s=res.streams;
  cudaEvent_t start,done[4];
  CUDA_CHECK(cudaEventCreate(&start));
  for(auto& e:done)CUDA_CHECK(cudaEventCreate(&e));
  auto run=[&](const Plan& p){
    CUDA_CHECK(cudaEventRecord(start,s[0]));
    CUDA_CHECK(cudaStreamWaitEvent(s[1],start,0));
    for(int id:p.order){
      auto stream=s[p.stream[id]];
      for(int pred:tasks[id].preds)
        if(p.stream[pred]!=p.stream[id])CUDA_CHECK(cudaStreamWaitEvent(stream,done[pred],0));
      w.launch(id,stream);
      CUDA_CHECK(cudaEventRecord(done[id],stream));
    }
    CUDA_CHECK(cudaDeviceSynchronize());
    float ms;
    CUDA_CHECK(cudaEventElapsedTime(&ms,start,done[3]));
    return ms;
  };
  auto measure=[&](const Plan& p,int reps){
    for(int i=0;i<3;i++)run(p);
    std::vector<float> samples(reps);
    for(auto& v:samples)v=run(p);
    return samples;
  };
  for(int t:{1,0,2,3})w.launch(t,s[0]);
  CUDA_CHECK(cudaDeviceSynchronize());
  auto ref=w.output();
  if(!std::all_of(ref.begin(),ref.end(),[](float v){return std::isfinite(v);}))
    throw std::logic_error("invalid reference");
  // Calibrate once on separate calls. Freeze the decision before validation.
  if(trial==0){
    float med[2]; int flip=rng()&1;
    for(int j=0;j<2;j++){
      int i=j^flip;
      auto samples=measure(plans[i],5);
      std::sort(samples.begin(),samples.end());
      med[i]=samples[2];
    }
    std::cout<<"probe,"<<name<<","<<gc<<","<<trial<<","<<med[0]<<","<<med[1]<<","
             <<(med[1]<med[0]?"bfirst":"rank")<<"\n";
  }
  std::shuffle(plans.begin(),plans.end(),rng);
  for(auto& p:plans){
    CUDA_CHECK(cudaMemset(w.d,0xff,w.count*sizeof(float)));
    auto samples=measure(p,30);
    auto actual=w.output();
    if(std::memcmp(actual.data(),ref.data(),ref.size()*sizeof(float)))
      throw std::logic_error("serial mismatch");
    std::cout<<"time,"<<name<<","<<gc<<","<<trial<<","<<p.key<<",";
    for(int i:p.order)std::cout<<"BACD"[i];
    std::cout<<",";
    for(int i:{1,0,2,3})std::cout<<p.stream[i];
    for(float ms:samples)std::cout<<","<<ms;
    std::cout<<"\n";
  }
  CUDA_CHECK(cudaEventDestroy(start));
  for(auto e:done)CUDA_CHECK(cudaEventDestroy(e));
  std::cout.flush();
}

int main(int argc,char** argv)try{
  if(argc<6 || (argc-3)%3) throw std::invalid_argument("GC TRIAL [LABEL APP PATH]...");
  int gc=std::stoi(argv[1]),trial=std::stoi(argv[2]);
  if(gc!=0 && gc!=48)throw std::invalid_argument("invalid GC");
  auto res=gc?create_green_context_resources({114-gc,gc}):create_normal_stream_resources(2,114);
  std::mt19937 rng(991+trial);
  std::cout<<std::setprecision(10);
  for(int i=3;i<argc;i+=3){
    std::string app=argv[i+1];
    if(app=="graph"){Workload w(app,argv[i+2]);compare(w,argv[i],res,gc,trial,rng);}
    else {Numeric w(app,argv[i+2]);compare(w,argv[i],res,gc,trial,rng);}
  }
  destroy_runtime_resources(res);
  return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}
