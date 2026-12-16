#pragma once
#include "bench.cuh"
template<class Verify,class Reset>
void sweep(const std::string& job,const std::string& mode,const std::vector<Unit>& tasks,Verify verify,Reset reset){
    using namespace stage;
    Graph g;for(auto &u:tasks)g.push_back(u.pred);
    Structure d(g);
    auto plan=d.make("proposed",{0,0});
    if (job!="gaussian"||d.width!=5||d.key(plan)!=d.key(d.make("edge",{0,0})))throw std::logic_error("wrong plan");
    std::vector<std::unique_ptr<Exec>> runs;
    for(int sm:{0,32,56,80,114}){
        runs.emplace_back(new Exec("edge"+std::to_string(sm),plan,tasks,5,sm));
        reset(); OK(cudaDeviceSynchronize()); runs.back()->run(); verify();
        std::cerr<<"verified,"<<job<<','<<runs.back()->name<<std::endl;
    }
    std::mt19937 rng(91327);
    std::cout<<std::setprecision(10);
    for(int i=-5;i<101;i++){
        std::shuffle(runs.begin(),runs.end(),rng);
        for(auto &r:runs){
            float t=r->run();
            if(i>=0)std::cout<<job<<','<<r->name<<','<<i<<','<<t<<'\n';
        }
    }
}
