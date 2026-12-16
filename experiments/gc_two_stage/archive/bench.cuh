#pragma once
#include "policy.hpp"
#include "../../gc_l2_study/applications/hybrid/streams.cuh"
#include <iostream>
#include <fstream>
#include <functional>
#include <iomanip>
#include <memory>
#include <cstring>
struct Unit {std::vector<int> pred;std::function<void(cudaStream_t)> submit;};
namespace stage {
struct Exec {
    std::string name;
    Schedule z;
    const std::vector<Unit>& tasks;
    AuxiliaryGC pool;
    V lanes,last;
    std::vector<cudaEvent_t> done;
    Exec(std::string id,Schedule plan,const std::vector<Unit>& t,int k,int sm):
        name(id),z(plan),tasks(t),pool(k),lanes(t.size()),last(k,-1),done(t.size()){
        pool.create(sm?V{sm}:V{});
        for(auto step:z){
            int v=step.task,s=step.stream;
            lanes[v]=s;last[s]=v;
            for(int p:t[v].pred)if(lanes[p]!=s&&!done[p])
                OK(cudaEventCreateWithFlags(&done[p],cudaEventDisableTiming));
        }
    }
    ~Exec(){for(auto e:done)if(e)OK(cudaEventDestroy(e));}
    float run(){
        pool.start();
        for(auto step:z){
            int v=step.task,s=step.stream;
            auto st=pool.stream(s);
            for(int p:tasks[v].pred)if(lanes[p]!=s)OK(cudaStreamWaitEvent(st,done[p],0));
            tasks[v].submit(st);
            if(done[v])OK(cudaEventRecord(done[v],st));
            if(last[s]==v)pool.seal(s);
        }
        for(int i=0;i<int(last.size());i++)if(last[i]<0)pool.seal(i);
        return pool.wait_reusable();
    }
};
}
template<class Verify,class Reset>
void evaluate(const std::string& job,const std::string& mode,const std::vector<Unit>& tasks,Verify verify,Reset reset,sharing::Choice share={0,0}){
    using namespace stage;
    Graph g;for(auto &u:tasks)g.push_back(u.pred);
    Structure daginfo(g);
    CUdevice dev;CUdevResource info{};
    OK(cuDeviceGet(&dev,0));OK(cuDeviceGetDevResource(dev,&info,CU_DEV_RESOURCE_TYPE_SM));
    const int half=shared_gc::width(info.sm.smCount,info.sm.smCoscheduledAlignment);
    if(half!=56||info.sm.smCount!=114)throw std::logic_error("expected H100 PCIe");
    std::map<std::string,std::string> source;
    std::vector<std::unique_ptr<Exec>> runs;
    bool normal=mode!="time"&&mode!="plan"&&mode!="profile";
    for(std::string policy:{"serial","parent","hlf","scf","rank","aux_first","edge","hlf_shared","proposed"}){
        if(normal && policy!=mode)continue;
        auto z=daginfo.make(policy,share);
        auto plan=daginfo.key(z);
        for(int sm:{0,half,48}){
            if((sm&&policy=="serial")||(sm==48&&(!share.bc||policy=="parent"||policy=="scf"||policy=="rank")))continue;
            if(normal && sm!=(policy=="serial"?0:half))continue;
            auto key=std::to_string(sm)+"_"+plan;
            auto name=policy+std::to_string(sm);
            auto inserted=source.emplace(key,name);
            if(mode=="plan"){
                std::cout<<job<<','<<policy<<','<<sm<<','<<inserted.first->second<<','<<daginfo.width<<','<<share.ab<<','<<share.bc<<','<<plan<<'\n';
            }else if(inserted.second){
                runs.emplace_back(new Exec(name,z,tasks,daginfo.width,sm));
            }
        }
    }
    if(mode=="plan")return;
    if(runs.empty())throw std::invalid_argument("mode");
    OK(cudaDeviceSynchronize());
    if(normal){std::cout<<job<<','<<mode<<','<<runs.front()->run()<<'\n';return;}
    std::mt19937 rng(80719);std::cout<<std::setprecision(10);
    if(mode=="time"){
        for(auto &r:runs){
            reset();OK(cudaDeviceSynchronize());r->run();verify();
            std::cerr<<"verified,"<<job<<','<<r->name<<'\n';
        }
        for(int k=-5;k<51;k++){
            std::shuffle(runs.begin(),runs.end(),rng);
            for(auto &r:runs){
                float t=r->run();
                if(k>=0)std::cout<<job<<','<<r->name<<','<<k<<','<<t<<'\n';
            }
        }
    }else{
        // Do not profile duplicate placements. Only controls needed for the two claims.
        for(int i=0;i<3;i++){
            std::shuffle(runs.begin(),runs.end(),rng);
            for(auto &r:runs){
                bool wanted=false;
                for(std::string p:{"hlf","proposed","edge","hlf_shared"}){
                    auto key=daginfo.key(daginfo.make(p,share));
                    for(int sm:{0,half,48}){
                        auto it=source.find(std::to_string(sm)+"_"+key);
                        if(it!=source.end() && it->second==r->name)wanted=true;
                    }
                }
                if(!wanted)continue;
                for(int a=0;a<3;a++)r->run();
                OK(cudaProfilerStart());r->run();OK(cudaProfilerStop());
                std::cout<<job<<','<<r->name<<','<<i<<std::endl;
            }
        }
    }
}
