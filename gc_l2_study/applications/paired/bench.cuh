#pragma once
#include "schedule.hpp"
#include "../hybrid/streams.cuh"
#include <iomanip>
#include <memory>

namespace persistent {
using Clock=std::chrono::steady_clock;
inline double elapsed(Clock::time_point a,Clock::time_point b){
    return std::chrono::duration<double,std::micro>(b-a).count();
}
inline Capacity capacity(int active,int vocab){
    CUdevice dev;CUdevResource full{},aligned{},rem{};cudaDeviceProp prop;
    OK(cuDeviceGet(&dev,0));OK(cuDeviceGetDevResource(dev,&full,CU_DEV_RESOURCE_TYPE_SM));
    OK(cudaGetDeviceProperties(&prop,0));
    CU_DEV_SM_RESOURCE_GROUP_PARAMS params{};
    OK(cuDevSmResourceSplit(&aligned,1,&full,&rem,0,&params));
    return {int(full.sm.smCount),int(full.sm.smCoscheduledAlignment),int(aligned.sm.smCount),active,vocab,prop.l2CacheSize};
}

// A single setup is used for the entire sequence of DAG submissions.
class Session {
    AuxiliaryGC pool;
    const Placement &p;
    Vec last;
public:
    Session(const Placement &placement,const Vec &workers)
        :pool(placement.peak.size()),p(placement),last(placement.peak.size(),-1){
        for(int t:p.order)last.at(p.lane.at(t))=t;
        pool.create(workers);
    }
    float run(const std::vector<Task>& tasks){
        pool.start();
        for(int t:p.order){
            const int lane=p.lane[t];
            tasks[t].submit(pool.stream(lane));
            if(t==last[lane])pool.seal(lane);
        }
        return pool.wait_reusable();
    }
};
struct Case{
    std::string policy;
    Vec sm;
    std::unique_ptr<Session> session;
};

template<class Reset,class Verify>
void execute(std::string job,std::string mode,const Vec& rows,int active,int vocab,
             const std::vector<Task>& tasks,Reset reset,Verify verify){
    auto c=capacity(active,vocab);
    int n=rows.size();
    if(int(tasks.size())!=2*n)throw std::logic_error("invalid graph");
    for(int i=0;i<n;i++)if(!tasks[i].pred.empty()||tasks[i+n].pred!=Vec{i})
        throw std::logic_error("invalid dependency");
    std::cout<<std::setprecision(10);
    if(mode=="hybrid-run" || mode=="hybrid-plan"){
        auto p=allocate_streams(rows,c.total);
        auto sm=assign(p,c);
        std::cout<<job<<",lanes="<<format(p.lane)<<",main=shared,workers="<<format(sm);
        if(mode=="hybrid-run"){
            int repeat=1;
            if(auto env=std::getenv("GC_REPEAT"))repeat=std::stoi(env);
            if(repeat<1)throw std::invalid_argument("GC_REPEAT must be positive");
            Session instance(p,sm);
            double ms=0;
            for(int i=0;i<repeat;i++)ms+=instance.run(tasks);
            std::cout<<",repeats="<<repeat<<",mean_gpu_ms="<<ms/repeat;
        }
        std::cout<<'\n';
        return;
    }
    for(bool two:{false,true}){
        if(two && n==2)continue;
        auto p=allocate_streams(rows,c.total,two);
        const int k=p.peak.size()-1;
        std::string prefix=job+","+(two?"cap2":"existing")+",";
        auto chosen=assign(p,c);
        // Equal shares over the available aligned auxiliary SMs.
        Vec even(k,c.aligned/c.unit/k*c.unit);
        for(int i=0;i<(c.aligned/c.unit)%k;i++)even[i]+=c.unit;
        std::vector<Case> runs;
        auto add=[&](std::string policy,Vec sm){
            std::string label=policy;
            for(auto &u:runs)if(u.sm==sm)label=u.policy;
            if(mode=="hybrid-freeze"){
                std::cout<<prefix<<policy<<','<<label<<','<<format(rows)<<','<<format(p.lane)<<','
                    <<format(p.order)<<','<<format(p.peak)<<','<<(sm.empty()?"shared":format(sm))
                    <<','<<vocab<<','<<active<<','<<c.l2<<','<<c.unit<<','<<c.aligned<<','<<budget(c,k)<<'\n';
            }
            if(label==policy)runs.push_back({policy,sm,nullptr});
        };
        add("off",{});add("selected",chosen);add("equal",even);add("no_l2",assign(p,c,false));
        if(mode=="hybrid-freeze")continue;
        for(auto &u:runs)u.session=std::make_unique<Session>(p,u.sm);
        Vec ids(runs.size());std::iota(ids.begin(),ids.end(),0);
        std::mt19937 gen(51011);
        if(mode=="hybrid-counters"){
            for(int r=0;r<3;++r){
                std::shuffle(ids.begin(),ids.end(),gen);
                for(int id:ids){
                    auto& u=runs[id];
                    for(int z=0;z<10;z++)u.session->run(tasks);
                    OK(cudaProfilerStart());u.session->run(tasks);OK(cudaProfilerStop());
                    std::cout<<prefix<<u.policy<<','<<r<<'\n';
                }
            }
            continue;
        }
        if(mode!="hybrid-pair")throw std::invalid_argument("unknown mode");
        for(auto &u:runs){
            reset();OK(cudaDeviceSynchronize());u.session->run(tasks);verify();
            std::cout<<prefix<<u.policy<<",verified,0,0,0\n";
        }
        for(int r=-10;r<101;r++){
            std::shuffle(ids.begin(),ids.end(),gen);
            for(int id:ids){
                auto &u=runs[id];auto a=Clock::now();
                float ms=u.session->run(tasks);auto b=Clock::now();
                if(r>=0)std::cout<<prefix<<u.policy<<",warm,"<<r<<','<<ms<<','<<elapsed(a,b)<<'\n';
            }
        }
        for(auto& u:runs)u.session.reset();
        // Repeat entire lifetimes including setup, all submissions and cleanup.
        // Planning and model inference are excluded in both paths.
        for(int repeat:{1,100}){
            int trials=repeat==1?21:7;
            for(int r=-1;r<trials;r++){
                std::shuffle(ids.begin(),ids.end(),gen);
                for(int id:ids){
                    auto& u=runs[id];double ms=0;
                    auto a=Clock::now();
                    {
                        Session instance(p,u.sm);
                        for(int j=0;j<repeat;j++)ms+=instance.run(tasks);
                    }
                    auto b=Clock::now();
                    if(r>=0)std::cout<<prefix<<u.policy<<",life"<<repeat<<','<<r<<','<<ms/repeat<<','<<elapsed(a,b)/repeat<<'\n';
                }
            }
        }
    }
}
}
