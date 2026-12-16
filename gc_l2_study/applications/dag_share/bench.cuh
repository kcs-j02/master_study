#pragma once
#include "policy.hpp"
#include "../shared_gc/policy.hpp"
#include "../paired/bench.cuh"
#include <random>
namespace dag_share {
template<class Reset,class Verify>
void execute(const std::string& job,const std::string& mode,const std::vector<Task>& tasks,
             Reset reset,Verify verify){
    CUdevice dev;
    CUdevResource resource{};
    OK(cuDeviceGet(&dev,0));
    OK(cuDeviceGetDevResource(dev,&resource,CU_DEV_RESOURCE_TYPE_SM));
    const int total=resource.sm.smCount,unit=resource.sm.smCoscheduledAlignment;
    std::vector<Vec> preds;
    for(const auto& task:tasks)preds.push_back(task.pred);
    const bool pool=mode=="hybrid-plan" || mode=="hybrid-run" || mode.find("hybrid-pool-")==0;
    const bool production=mode=="hybrid-plan" || mode=="hybrid-run" ||
                          mode=="hybrid-dag-plan" || mode=="hybrid-dag-run";
    const auto plan=choose(preds,total,unit,!production && !pool);
    const Vec shared_width{shared_gc::width(total,unit)};
    using persistent::Session;
    std::cout<<std::setprecision(10);
    if(production){
        const auto& sm=pool?shared_width:plan.sm;
        std::cout<<job<<",lanes="<<format(plan.physical.lane)<<",main=shared,workers="
                 <<format(sm)<<",rule="<<(pool?"shared-gc":"dag-share")<<",shared_chain="<<plan.shared;
        if(mode=="hybrid-run" || mode=="hybrid-dag-run"){
            auto env=std::getenv("GC_REPEAT");
            int repeat=env?std::stoi(env):1;
            if(repeat<1)throw std::invalid_argument("GC_REPEAT must be positive");
            Session session(plan.physical,sm);
            double ms=0;
            for(int i=0;i<repeat;++i)ms+=session.run(tasks);
            std::cout<<",repeats="<<repeat<<",mean_gpu_ms="<<ms/repeat;
        }
        std::cout<<'\n';
        return;
    }
    const char* label[]={"off","first",pool?"pool":"dag"};
    const std::string prefix=pool?"hybrid-pool-":"hybrid-dag-";
    const Placement* placement[]={&plan.logical,&plan.logical,&plan.physical};
    const Vec sizes[]={{},plan.sm,pool?shared_width:plan.sm};
    // With only one auxiliary stream the two GC variants coincide.
    const bool identical=pool && sizes[1]==sizes[2];
    if(mode==prefix+"freeze"){
        for(int i=0;i<3;++i)
            std::cout<<job<<','<<label[i]<<','<<format(placement[i]->lane)<<','
                     <<format(placement[i]->order)<<','<<(i?format(sizes[i]):"shared")<<','
                     <<total<<','<<unit<<','<<(i==2?plan.shared:0)
                     <<(pool?std::string(",")+label[identical && i==2?1:i]:"")<<'\n';
        return;
    }
    Vec ids={0,1};
    if(!identical)ids.push_back(2);
    std::mt19937 gen(51011);
    auto emit=[&](int id,const std::string &phase,int r,double ms,double us){
        std::cout<<job<<','<<label[id]<<','<<phase<<','<<r<<','<<ms<<','<<us<<'\n';
    };
    using persistent::Clock;
    if(mode==prefix+"life"){
        for(int n:{1,100})for(int r=-1;r<(n==1?21:7);r++){
            std::shuffle(ids.begin(),ids.end(),gen);
            for(int id:ids){
                auto a=Clock::now();
                {
                    Session session(*placement[id],sizes[id]);
                    for(int i=0;i<n;++i)session.run(tasks);
                }
                auto us=persistent::elapsed(a,Clock::now())/n;
                if(r>=0)emit(id,"life"+std::to_string(n),r,0,us);
            }
        }
        return;
    }
    std::vector<std::unique_ptr<Session>> runs;
    for(int id:ids)runs.emplace_back(std::make_unique<Session>(*placement[id],sizes[id]));
    if(mode==prefix+"counters"){
        for(int r=0;r<3;++r){
            std::shuffle(ids.begin(),ids.end(),gen);
            for(int id:ids){
                for(int z=0;z<10;z++)runs[id]->run(tasks);
                OK(cudaProfilerStart());runs[id]->run(tasks);OK(cudaProfilerStop());
                std::cout<<job<<','<<label[id]<<','<<r<<'\n';
            }
        }
        return;
    }
    if(mode!=prefix+"time")throw std::invalid_argument("unknown mode");
    for(int id:ids){
        reset();OK(cudaDeviceSynchronize());runs[id]->run(tasks);verify();
        emit(id,"verified",0,0,0);
    }
    for(int r=-10;r<101;++r){
        std::shuffle(ids.begin(),ids.end(),gen);
        for(int id:ids){
            auto a=Clock::now();
            float ms=runs[id]->run(tasks);
            auto us=persistent::elapsed(a,Clock::now());
            if(r>=0)emit(id,"warm",r,ms,us);
        }
    }
}
}
