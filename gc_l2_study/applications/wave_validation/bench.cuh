#pragma once
#include "../cache_wave/bench.cuh"
#include "../sm_select/policy.hpp"

namespace wave_check {
using namespace persistent;

// Evaluation only. The normal path calls wave_execute directly.
template<class Reset,class Verify>
void execute(const std::string& job,const std::string& mode,const Vec& rows,int active,int vocab,
             const std::vector<Task>& tasks,Reset reset,Verify verify){
    const auto c=capacity(active,vocab);
    const auto p=allocate_streams(rows,c.total);
    const auto d=select_wave(p,c);
    std::vector<Vec> preds;
    for(const auto& t:tasks)preds.push_back(t.pred);
    const auto graph=dag_share::choose(preds,c.total,c.unit);
    auto half=sm_select::allocate("half",graph,c.total,c.unit,sm_select::chain_depth(preds));
    if(graph.logical.lane!=p.lane || graph.logical.order!=p.order)
        throw std::logic_error("inconsistent logical assignments");
    std::vector<Case> runs;
    std::vector<const Placement*> placements;
    auto add=[&](std::string name,const Placement& q,const Vec& sm){
        auto src=name;
        for(size_t i=0;i<runs.size();i++)
            if(runs[i].sm==sm && placements[i]->lane==q.lane && placements[i]->order==q.order)
                src=runs[i].policy;
        if(mode=="hybrid-check-freeze")
            std::cout<<job<<','<<name<<','<<src<<','<<format(rows)<<','<<format(q.lane)<<','<<format(q.order)
                     <<','<<(sm.empty()?"shared":format(sm))<<','<<vocab<<','<<active<<','<<c.l2<<','<<c.total
                     <<','<<c.unit<<','<<c.aligned<<','<<d.shared<<','<<d.waves<<','<<d.rule<<'\n';
        if(src==name){
            placements.push_back(&q);
            runs.push_back({name,sm,nullptr});
        }
    };
    add("off",p,{});
    add("old",p,assign(p,c));
    add("binding",d.physical,assign(d.physical,c));
    add("new",d.physical,d.sm);
    add("half",p,half);
    add("matched",d.physical,{});
    add("half_swap",d.physical,half);
    if(mode=="hybrid-check-freeze")return;
    std::cout<<std::setprecision(10);
    Vec ids(runs.size());std::iota(ids.begin(),ids.end(),0);
    std::mt19937 gen(413172);
    if(mode=="hybrid-check-life"){
        for(int n:{1,100})for(int r=-1;r<(n==1?21:7);++r){
            std::shuffle(ids.begin(),ids.end(),gen);
            for(int id:ids){
                auto a=Clock::now();
                {
                    Session session(*placements[id],runs[id].sm);
                    for(int i=0;i<n;++i)session.run(tasks);
                }
                double us=elapsed(a,Clock::now())/n;
                if(r>=0)std::cout<<job<<','<<runs[id].policy<<','<<n<<','<<r<<','<<us<<'\n';
            }
        }
        return;
    }
    for(size_t i=0;i<runs.size();++i)
        runs[i].session=std::make_unique<Session>(*placements[i],runs[i].sm);
    if(mode=="hybrid-check-counters"){
        for(int r=0;r<3;++r){
            std::shuffle(ids.begin(),ids.end(),gen);
            for(int id:ids){
                auto& u=runs[id];
                for(int z=0;z<10;++z)u.session->run(tasks);
                OK(cudaProfilerStart());u.session->run(tasks);OK(cudaProfilerStop());
                std::cout<<job<<','<<u.policy<<','<<r<<'\n';
            }
        }
        return;
    }
    if(mode!="hybrid-check-time")throw std::invalid_argument("unknown mode");
    for(auto& u:runs){
        reset();OK(cudaDeviceSynchronize());u.session->run(tasks);verify();
        std::cout<<job<<','<<u.policy<<",-1,verified\n";
    }
    for(int r=-10;r<101;++r){
        std::shuffle(ids.begin(),ids.end(),gen);
        for(int id:ids){
            auto& u=runs[id];
            float ms=u.session->run(tasks);
            if(r>=0)std::cout<<job<<','<<u.policy<<','<<r<<','<<ms<<'\n';
        }
    }
}
}
