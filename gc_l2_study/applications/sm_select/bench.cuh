#pragma once
#include "policy.hpp"
#include "selected.hpp"
#include "../paired/bench.cuh"
#include <random>
namespace sm_select {
template<class Reset,class Verify>
void execute(const std::string& job,const std::string& mode,const std::vector<Task>& tasks,
             Reset reset,Verify verify){
    CUdevice dev;CUdevResource resource{};
    OK(cuDeviceGet(&dev,0));
    OK(cuDeviceGetDevResource(dev,&resource,CU_DEV_RESOURCE_TYPE_SM));
    int total=resource.sm.smCount,unit=resource.sm.smCoscheduledAlignment;
    std::vector<Vec> preds;
    for(const auto& t:tasks)preds.push_back(t.pred);
    const auto plan=dag_share::choose(preds,total,unit);
    const auto& p=plan.logical;
    int depth=chain_depth(preds);
    using persistent::Session;
    using persistent::Clock;
    std::cout<<std::setprecision(10);
    if(mode=="hybrid-plan" || mode=="hybrid-run"){
        const auto sm=allocate(selected,plan,total,unit,depth);
        std::cout<<job<<",lanes="<<format(p.lane)<<",main=shared,workers="<<format(sm)<<",rule="<<selected;
        if(mode=="hybrid-run"){
            auto env=std::getenv("GC_REPEAT");
            int repeat=env?std::stoi(env):1;
            if(repeat<1)throw std::invalid_argument("GC_REPEAT must be positive");
            Session session(p,sm);
            double ms=0;
            for(int i=0;i<repeat;i++)ms+=session.run(tasks);
            std::cout<<",repeats="<<repeat<<",mean_gpu_ms="<<ms/repeat;
        }
        std::cout<<'\n';
        return;
    }
    // Compare all candidates on the screen. Only the locked rule and
    // the two reference rules run in the independent confirmation.
    bool test=mode.find("hybrid-confirm-")==0;
    const std::string prefix=test?"hybrid-confirm-":"hybrid-screen-";
    std::vector<persistent::Case> runs;
    for(const auto& name:methods){
        if(test && name!="off" && name!="fair" && name!="half" && name!=selected)continue;
        auto sm=allocate(name,plan,total,unit,depth);
        auto source=name;
        for(const auto& u:runs)if(sm==u.sm)source=u.policy;
        if(mode==prefix+"freeze")
            std::cout<<job<<','<<name<<','<<source<<','<<format(p.lane)<<','<<format(p.order)
                     <<','<<(sm.empty()?"shared":format(sm))<<','<<total<<','<<unit<<','<<depth<<'\n';
        if(source==name)runs.push_back({name,sm,nullptr});
    }
    if(mode==prefix+"freeze")return;
    Vec ids(runs.size());std::iota(ids.begin(),ids.end(),0);
    std::mt19937 gen(21076);
    auto emit=[&](int id,const std::string& phase,int r,double ms,double us){
        std::cout<<job<<','<<runs[id].policy<<','<<phase<<','<<r<<','<<ms<<','<<us<<'\n';
    };
    if(mode==prefix+"life"){
        for(int n:{1,100})for(int r=-1;r<(n==1?21:7);++r){
            std::shuffle(ids.begin(),ids.end(),gen);
            for(int id:ids){
                auto a=Clock::now();
                {
                    Session session(p,runs[id].sm);
                    for(int i=0;i<n;++i)session.run(tasks);
                }
                auto us=persistent::elapsed(a,Clock::now())/n;
                if(r>=0)emit(id,"life"+std::to_string(n),r,0,us);
            }
        }
        return;
    }
    for(auto& u:runs)u.session=std::make_unique<Session>(p,u.sm);
    if(mode==prefix+"counters"){
        for(int r=0;r<3;r++){
            std::shuffle(ids.begin(),ids.end(),gen);
            for(int id:ids){
                auto& s=*runs[id].session;
                for(int z=0;z<10;++z)s.run(tasks);
                OK(cudaProfilerStart());s.run(tasks);OK(cudaProfilerStop());
                std::cout<<job<<','<<runs[id].policy<<','<<r<<'\n';
            }
        }
        return;
    }
    if(mode!=prefix+"time")throw std::invalid_argument("unknown mode");
    for(int id:ids){
        reset();OK(cudaDeviceSynchronize());runs[id].session->run(tasks);verify();
        emit(id,"verified",0,0,0);
    }
    for(int r=-10;r<101;r++){
        std::shuffle(ids.begin(),ids.end(),gen);
        for(int id:ids){
            auto a=Clock::now();
            float ms=runs[id].session->run(tasks);
            auto us=persistent::elapsed(a,Clock::now());
            if(r>=0)emit(id,"warm",r,ms,us);
        }
    }
}
}
