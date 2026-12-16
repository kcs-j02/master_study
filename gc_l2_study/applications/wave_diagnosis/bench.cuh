#pragma once
#include "paired.cuh"
#include "../cache_wave/policy.hpp"
#include "../shared_gc/policy.hpp"
template<class Reset,class Verify>
void diagnose(const std::string& job,const std::string& mode,const Rows& rows,int active,int vocab,
              const std::vector<Task>& tasks,Reset reset,Verify verify){
    using namespace persistent;
    const auto c=capacity(active,vocab);
    const auto p=allocate_streams(rows,c.total);
    const auto d=select_wave(p,c);
    const auto &q=d.physical;
    const Vec half{shared_gc::width(c.total,c.unit)};
    int width=std::accumulate(d.sm.begin(),d.sm.end(),0);
    std::vector<Case> runs;
    std::vector<const Placement*> place;
    auto add=[&](std::string name,const Placement& l,Vec sm){
        auto src=name;
        for(size_t i=0;i<runs.size();++i)
            if(runs[i].sm==sm && place[i]->lane==l.lane && place[i]->order==l.order)src=runs[i].policy;
        if(mode=="plans")std::cout<<job<<','<<name<<','<<src<<','<<format(rows)<<','<<format(l.lane)<<','
            <<(sm.empty()?"shared":format(sm))<<','<<active<<','<<vocab<<','<<d.rule<<'\n';
        if(src==name){runs.push_back({name,sm,nullptr});place.push_back(&l);}
    };
    add("new",q,d.sm);
    add("half",p,half);
    add("off",p,{});
    add("matched",q,{});
    add("swap",q,half);
    add("pool",q,{width});
    add("old",p,assign(p,c));
    const int core=runs.size();
    // Single factor probes. Change only one worker's allocation by one group.
    for(int i=0;i<int(d.sm.size());++i){
        Vec sm=d.sm;
        if(width+c.unit<=c.aligned){
            sm[i]+=c.unit;add("plus"+std::to_string(i+1),q,sm);
        }
        sm=d.sm;
        if(sm[i]>c.unit){
            sm[i]-=c.unit;add("minus"+std::to_string(i+1),q,sm);
        }
    }
    if(mode=="plans")return;
    int count=(mode=="counters"||mode=="trace")?core:runs.size();
    for(int i=0;i<count;++i)
        runs[i].session=std::make_unique<Session>(*place[i],runs[i].sm);
    Vec ids(count);std::iota(ids.begin(),ids.end(),0);
    std::mt19937 gen(65172);
    std::cout<<std::setprecision(10);
    if(mode=="timing"){
        for(auto& u:runs){
            reset();OK(cudaDeviceSynchronize());u.session->run(tasks);verify();
            std::cerr<<job<<','<<u.policy<<",verified\n";
        }
        for(int i=-10;i<101;++i){
            std::shuffle(ids.begin(),ids.end(),gen);
            for(int id:ids){
                auto& u=runs[id];float ms=u.session->run(tasks);
                if(i<0)continue;
                std::cout<<job<<','<<u.policy<<','<<i<<','<<ms*1000.0;
                for(size_t k=0;k<rows.size();++k)std::cout<<','<<lane_us[k];
                std::cout<<'\n';
            }
        }
    }else if(mode=="counters" || mode=="trace"){
        for(int i=0;i<(mode=="trace"?1:3);++i){
            std::shuffle(ids.begin(),ids.end(),gen);
            for(int id:ids){
                auto &u=runs[id];
                for(int k=0;k<10;++k)u.session->run(tasks);
                OK(cudaProfilerStart());
                for(int k=0;k<(mode=="trace"?21:1);++k)u.session->run(tasks);
                OK(cudaProfilerStop());
                std::cout<<job<<','<<u.policy<<','<<i<<'\n';
            }
        }
    }else throw std::invalid_argument("unknown diagnostic mode");
}
