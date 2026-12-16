#pragma once
#include "streams.cuh"
#include "../paired/bench.cuh"
#include <iomanip>
#include <random>
template <class Reset,class Verify>
void hybrid_bench(std::string job,std::string mode,const Rows &rows,int active,int v,
                  const std::vector<Task>& tasks,Reset reset,Verify verify){
    if(mode!="hybrid-legacy-plan" && mode!="hybrid-time" && mode!="hybrid-profile"){
        persistent::execute(job,mode,rows,active,v,tasks,reset,verify);
        return;
    }
    CUdevice dev;CUdevResource full{};cudaDeviceProp prop;
    OK(cuDeviceGet(&dev,0));OK(cuDeviceGetDevResource(dev,&full,CU_DEV_RESOURCE_TYPE_SM));
    OK(cudaGetDeviceProperties(&prop,0));
    int total=full.sm.smCount,unit=full.sm.smCoscheduledAlignment,n=rows.size();
    // Keep the earlier dependency/stream assignment. Only lane zero is uncapped.
    auto plan=cacheplan::choose(rows,total,unit,active,v*8,prop.l2CacheSize).at("proposed");
    int k=plan.sm.size();
    Rows fixed(plan.sm.begin()+1,plan.sm.end());
    std::vector<Rows> candidates;
    if(k==2){
        // All explicit groups and all driver remainders including the whole device.
        for(int m=unit;m<=104;m+=unit)candidates.push_back({m});
        for(int m=10;m<=total;m+=unit)candidates.push_back({m});
    }else{
        candidates={fixed};
    }
    candidates.push_back({});
    auto label=[&](const Rows& sizes){return sizes.empty()?std::string("off"):format(sizes);};
    if(mode=="hybrid-legacy-plan"){
        std::cout<<job<<','<<format(rows)<<','<<format(plan.lane)<<','<<total<<','<<format(fixed)<<','<<candidates.size()-1<<'\n';
        return;
    }
    AuxiliaryGC group(k);
    Rows order,last(k,-1);
    for(int d=0;d<n;d++)for(int phase=0;phase<2;phase++){
        Rows seen(k);
        for(int i=0;i<n;i++){
            int s=plan.lane[i];
            if(seen[s]++==d){
                int t=phase*n+i;order.push_back(t);last[s]=t;
            }
        }
    }
    auto submit=[&](bool early){
        group.start();
        for(int t:order){
            int s=plan.lane[t%n];
            tasks[t].submit(group.stream(s));
            if(t==last[s])group.seal(s);
        }
        return group.finish(early);
    };
    using Clock=std::chrono::steady_clock;
    auto us=[](auto a,auto b){return std::chrono::duration<double,std::micro>(b-a).count();};
    std::cout<<std::setprecision(10);
    if(mode=="hybrid-time"){
        std::vector<std::pair<Rows,bool>> tests;
        for(auto size:candidates){
            tests.emplace_back(size,true);
            if(size==fixed)tests.emplace_back(size,false);
        }
        for(auto& [size,early]:tests){
            reset();OK(cudaDeviceSynchronize());
            group.create(size);submit(early);verify();
        }
        std::mt19937 gen(45876);
        for(int t=-10;t<101;t++){
            std::shuffle(tests.begin(),tests.end(),gen);
            for(auto& [size,early]:tests){
                auto before=Clock::now();group.create(size);auto start=Clock::now();
                auto result=submit(early);auto stop=Clock::now();
                if(t>=0)std::cout<<job<<','<<label(size)<<','<<early<<','<<t<<','<<result.ms<<','
                     <<result.main_ms<<','<<result.last_worker_ms<<','<<result.released_before_main_end<<','
                     <<format(result.order)<<','<<us(before,start)<<','<<us(start,stop)<<','<<us(before,stop)<<'\n';
            }
        }
    }else if(mode=="hybrid-profile"){
        for(int r=0;r<3;r++){
            if(r==1)std::reverse(candidates.begin(),candidates.end());
            for(auto &size:candidates){
                for(int j=0;j<4;j++){group.create(size);submit(true);}
                group.create(size);
                OK(cudaProfilerStart());submit(true);OK(cudaProfilerStop());
                std::cout<<job<<','<<label(size)<<','<<r<<'\n';
            }
        }
    }else throw std::logic_error("unknown hybrid command");
}
