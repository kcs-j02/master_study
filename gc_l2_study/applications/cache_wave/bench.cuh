#pragma once
#include "policy.hpp"
#include "../paired/bench.cuh"
#include <random>

namespace persistent {
template<class Reset,class Verify>
void wave_execute(std::string job,std::string mode,const Vec& rows,int active,int vocab,
                  const std::vector<Task>& tasks,Reset reset,Verify verify){
    const auto c=capacity(active,vocab);
    const int n=rows.size();
    if(int(tasks.size())!=2*n)throw std::logic_error("invalid graph");
    for(int i=0;i<n;i++)if(!tasks[i].pred.empty()||tasks[i+n].pred!=Vec{i})
        throw std::logic_error("invalid dependency");
    const auto p=allocate_streams(rows,c.total);
    const auto d=select_wave(p,c);
    std::cout<<std::setprecision(10);
    if(mode=="hybrid-run" || mode=="hybrid-plan"){
        std::cout<<job<<",lanes="<<format(d.physical.lane)<<",main=shared,workers="<<format(d.sm)
                 <<",rule="<<d.rule<<",waves="<<d.waves<<",shared_chain="<<d.shared;
        if(mode=="hybrid-run"){
            int repeat=1;
            if(auto env=std::getenv("GC_REPEAT"))repeat=std::stoi(env);
            if(repeat<1)throw std::invalid_argument("GC_REPEAT must be positive");
            Session instance(d.physical,d.sm);
            double ms=0;
            for(int i=0;i<repeat;i++)ms+=instance.run(tasks);
            std::cout<<",repeats="<<repeat<<",mean_gpu_ms="<<ms/repeat;
        }
        std::cout<<'\n';
        return;
    }
    // Evaluation only. Identical plans reuse a single observation.
    std::vector<Case> runs;
    std::vector<const Placement*> placements;
    auto add=[&](std::string name,const Placement& q,Vec sm,int shared,std::string rule){
        auto label=name;
        for(size_t i=0;i<runs.size();++i)
            if(runs[i].sm==sm && placements[i]->lane==q.lane)label=runs[i].policy;
        if(mode=="hybrid-wave-freeze")
            std::cout<<job<<','<<name<<','<<label<<','<<format(rows)<<','<<format(q.lane)
                     <<','<<format(q.order)<<','<<(sm.empty()?"shared":format(sm))<<','<<vocab
                     <<','<<active<<','<<c.l2<<','<<c.total<<','<<c.unit<<','<<c.aligned
                     <<','<<shared<<','<<d.waves<<','<<rule<<'\n';
        if(label==name){
            runs.push_back({name,sm,nullptr});
            placements.push_back(&q);
        }
    };
    add("off",p,{},0,"shared");
    add("old",p,assign(p,c),0,"v1");
    add("binding",d.physical,assign(d.physical,c),d.shared,"v1");
    add("new",d.physical,d.sm,d.shared,d.rule);
    if(mode=="hybrid-wave-freeze")return;
    for(size_t i=0;i<runs.size();++i)
        runs[i].session=std::make_unique<Session>(*placements[i],runs[i].sm);
    Vec ids(runs.size());std::iota(ids.begin(),ids.end(),0);
    std::mt19937 gen(51011);
    if(mode=="hybrid-wave-counters"){
        for(int r=0;r<3;++r){
            std::shuffle(ids.begin(),ids.end(),gen);
            for(int id:ids){
                auto& u=runs[id];
                for(int z=0;z<10;z++)u.session->run(tasks);
                OK(cudaProfilerStart());u.session->run(tasks);OK(cudaProfilerStop());
                std::cout<<job<<','<<u.policy<<','<<r<<'\n';
            }
        }
        return;
    }
    if(mode!="hybrid-wave-time")throw std::invalid_argument("unknown mode");
    for(auto &u:runs){
        reset();OK(cudaDeviceSynchronize());u.session->run(tasks);verify();
        std::cout<<job<<','<<u.policy<<",verified,0,0,0\n";
    }
    for(int r=-10;r<101;r++){
        std::shuffle(ids.begin(),ids.end(),gen);
        for(int id:ids){
            auto &u=runs[id];auto a=Clock::now();
            float ms=u.session->run(tasks);auto b=Clock::now();
            if(r>=0)std::cout<<job<<','<<u.policy<<",warm,"<<r<<','<<ms<<','<<elapsed(a,b)<<'\n';
        }
    }
}
}
