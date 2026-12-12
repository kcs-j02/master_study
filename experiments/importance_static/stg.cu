// General STG adapter, using the existing Taskflow backend and validation.
#include "../../proposed_method/05_green_context_execution.cuh"
#include "../scheduler_comparison/scheduler_algorithms.hpp"
#include <iomanip>
namespace sc=scheduler_comparison;
int main(int argc,char** argv) try {
  if(argc!=3 && argc!=5) throw std::invalid_argument("stg FILE rank|serial [SM REPETITIONS]");
  auto input=analyze_stg(argv[1]);
  const std::string policy=argv[2];
  if(policy!="rank" && policy!="serial") throw std::invalid_argument("unknown policy");
  sc::PlacementTrace placement;
  auto plan=sc::search_dag_structure(input.tasks,policy=="rank"?2:1,
                                     sc::Algorithm::DagStructure,&placement);
  const int streams=plan.schedule.stream_count;
  std::vector<int> candidates{0};
  if(streams==2) for(const auto& counts:sc::feasible_sm_allocations(streams))
    candidates.push_back(counts.at(1));
  if(argc==3){
    std::cout<<"plan_json {\"initial\":"<<(streams==1?0:plan.sm_counts.at(1))<<",\"candidates\":[";
    for(int gc:candidates) std::cout<<(gc?",":"")<<gc;
    std::cout<<"],\"order\":[";
    bool comma=false;
    for(int id:placement.order){
      if(comma)std::cout<<",";
      std::cout<<"{\"id\":"<<id<<",\"rank\":"<<placement.rank.at(id)
               <<",\"stream\":"<<plan.schedule.task_stream.at(id)<<"}";
      comma=true;
    }
    std::cout<<"]}\n";
    return 0;
  }
  int gc=std::stoi(argv[3]),reps=std::stoi(argv[4]);
  if(reps<1||std::find(candidates.begin(),candidates.end(),gc)==candidates.end())
    throw std::invalid_argument("invalid trial parameters");
  if(gc) plan.sm_counts={kSchedulingReferenceSmCount-gc,gc};
  GreenContextExecutionOptions options;
  options.disable_green_context=(gc==0);
  std::vector<double> times;
  for(int i=0;i<reps;i++){
    const auto result=execute_with_green_context(input.tasks,plan.schedule,plan.sm_counts,options);
    times.push_back(result.gpu_kernel_ms);
  }
  std::cout<<"times_ms"<<std::setprecision(12);
  for(double t:times)std::cout<<","<<t;
  std::cout<<"\n";
  return 0;
} catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}
