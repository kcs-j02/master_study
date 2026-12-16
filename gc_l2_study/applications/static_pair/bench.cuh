#pragma once
#include <map>
#include <iostream>
#include "../hybrid/streams.cuh"
#include "policy.hpp"
#include <memory>
#include <iomanip>
#include <functional>
#include <chrono>
namespace static_pair {
struct Task{V pred;std::function<void(cudaStream_t)> submit;};
inline std::string join(const V& v){
    std::string s;
    for(int a:v){if(!s.empty())s+='/';s+=std::to_string(a);}
    return s;
}
class Session {
    AuxiliaryGC pool;
    const std::vector<Task>& tasks;
    V lane,last;
    std::vector<cudaEvent_t> done;
public:
    Session(const std::vector<Task>& ts,const V& l,int k,int sm):pool(k),tasks(ts),lane(l),last(k,-1),done(ts.size()){
        pool.create(sm?V{sm}:V{});
        for(int i=0;i<int(ts.size());++i){
            last[l[i]]=i;
            for(int p:ts[i].pred)if(l[p]!=l[i]&&!done[p])
                OK(cudaEventCreateWithFlags(&done[p],cudaEventDisableTiming));
        }
    }
    ~Session(){for(auto e:done)if(e)OK(cudaEventDestroy(e));}
    float run(){
        pool.start();
        for(int i=0;i<int(tasks.size());++i){
            auto s=pool.stream(lane[i]);
            for(int p:tasks[i].pred)if(lane[p]!=lane[i])OK(cudaStreamWaitEvent(s,done[p],0));
            tasks[i].submit(s);
            if(done[i])OK(cudaEventRecord(done[i],s));
            if(last[lane[i]]==i)pool.seal(lane[i]);
        }
        // An idle stream is possible with a fork/join graph.
        for(int i=0;i<int(last.size());++i)if(last[i]<0)pool.seal(i);
        return pool.wait_reusable();
    }
};
template<class Verify,class Reset>
void evaluate(std::string job,std::string mode,const std::vector<Task>& tasks,Verify verify,Reset reset,
              int rounds=101,bool stateful=false){
    CUdevice dev;CUdevResource info{};
    OK(cuDeviceGet(&dev,0));OK(cuDeviceGetDevResource(dev,&info,CU_DEV_RESOURCE_TYPE_SM));
    std::vector<V> pred;
    for(const auto& t:tasks)pred.push_back(t.pred);
    auto p=choose(pred,info.sm.smCount,info.sm.smCoscheduledAlignment);
    int k=p.rank.size();
    std::cout<<std::setprecision(10);
    const char* names[]={"base","gc","priority","both"};
    if(k<2)throw std::logic_error("no parallelism");
    int count=p.main==0?2:4;
    if(mode=="plan"){
        for(int i=0;i<4;++i){
            const auto& lane=i<2?p.base:p.priority;
            int waits=0;
            for(int t=0;t<int(pred.size());++t)for(int a:pred[t])waits+=lane[a]!=lane[t];
            std::cout<<job<<','<<names[i]<<','<<names[i%count]<<','<<k<<','<<join(p.rank)<<','
                <<(i<2?0:p.main)<<','<<(i%2?p.width:0)<<','<<tasks.size()<<','<<waits<<','<<join(lane)<<'\n';
        }
        return;
    }
    // Normal use instantiates just the requested policy and never profiles.
    for(int i=0;i<4;++i)if(mode==names[i]){
        Session one(tasks,i<2?p.base:p.priority,k,i%2?p.width:0);
        std::cout<<job<<','<<mode<<','<<one.run()<<'\n';return;
    }
    std::vector<std::unique_ptr<Session>> s;
    V ids;
    for(int i=0;i<count;++i){
        s.emplace_back(new Session(tasks,i<2?p.base:p.priority,k,i%2?p.width:0));ids.push_back(i);
    }
    auto clear=[&](){reset();OK(cudaDeviceSynchronize());};
    std::mt19937 rng(921231);
    if(mode=="time"){
        for(int id:ids){
            clear();s[id]->run();verify();
            std::cerr<<job<<','<<names[id]<<",verified\n";
        }
        for(int r=-(rounds==101?10:3);r<rounds;++r){
            std::shuffle(ids.begin(),ids.end(),rng);
            for(int id:ids){
                if(stateful)clear();
                float ms=s[id]->run();
                if(r>=0)std::cout<<job<<','<<names[id]<<','<<r<<','<<ms<<'\n';
            }
        }
    }else if(mode=="counters"){
        for(int r=0;r<3;++r){
            std::shuffle(ids.begin(),ids.end(),rng);
            for(int id:ids){
                for(int a=0;a<(rounds==101?10:2);a++){if(stateful)clear();s[id]->run();}
                if(stateful)clear();
                OK(cudaProfilerStart());s[id]->run();OK(cudaProfilerStop());
                std::cout<<job<<','<<names[id]<<','<<r<<'\n';
            }
        }
    }else throw std::invalid_argument("mode");
}
}
