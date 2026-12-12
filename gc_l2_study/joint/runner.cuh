#pragma once
#include "../gc_streams.cuh"
#include "joint.hpp"
#include <map>
#include <memory>
#include <chrono>
#include <iostream>

using namespace joint;
struct Task {
    std::vector<int> pred;
    std::function<void(cudaStream_t)> submit;
};
struct Streams {
    std::vector<cudaStream_t> stream;
    std::vector<CUgreenCtx> ctx;
    Streams(CUdevice dev,const CUdevResource &full,const Split &m,bool gc):stream(m.size()){
        if(!gc){
            for(auto &s:stream)OK(cudaStreamCreateWithFlags(&s,cudaStreamNonBlocking));
            return;
        }
        // Explicit sizes; use the unstructured remainder only for the group
        // containing the SMs not divisible by the co-scheduling alignment.
        int rem=int(m.size())-1;
        const int a=full.sm.smCoscheduledAlignment;
        for(int i=0;i<int(m.size());i++)if(m[i]%a)rem=i;
        std::vector<CU_DEV_SM_RESOURCE_GROUP_PARAMS> par(m.size()-1);
        std::vector<CUdevResource> parts(m.size());
        int p=0;
        for(int i=0;i<int(m.size());i++)if(i!=rem)par[p++].smCount=m[i];
        OK(cuDevSmResourceSplit(parts.data(),par.size(),&full,&parts.back(),0,par.data()));
        ctx.resize(m.size()); p=0;
        for(int i=0;i<int(m.size());i++){
            auto &part=i==rem?parts.back():parts[p++];
            CUdevResourceDesc desc;
            OK(cuDevResourceGenerateDesc(&desc,&part,1));
            OK(cuGreenCtxCreate(&ctx[i],desc,dev,CU_GREEN_CTX_DEFAULT_STREAM));
            OK(cuGreenCtxStreamCreate(&stream[i],ctx[i],CU_STREAM_NON_BLOCKING,0));
            CUdevResource actual{};
            OK(cuGreenCtxGetDevResource(ctx[i],&actual,CU_DEV_RESOURCE_TYPE_SM));
            if(int(actual.sm.smCount)!=m[i])throw std::runtime_error("SM partition mismatch");
        }
    }
    ~Streams(){
        for(auto s:stream)OK(cudaStreamDestroy(s));
        for(auto c:ctx)OK(cuGreenCtxDestroy(c));
    }
};
struct Execution {
    std::string name;
    Streams *lanes;
    Candidate plan;
    std::vector<std::vector<int>> waits;
    std::vector<bool> record;
    Execution(std::string label,Streams *pool,const Graph &g,const Candidate &c)
        :name(label),lanes(pool),plan(c),waits(g.size()),record(g.size()){
        std::vector<int> owner(g.size(),-1);
        for(auto a:c.steps){
            for(int u:g[a.task]){
                if(owner[u]<0)throw std::logic_error("not topological");
                if(owner[u]!=a.stream){waits[a.task].push_back(u);record[u]=true;}
            }
            owner[a.task]=a.stream;
        }
    }
};
inline void evaluate(std::string job,std::string mode,const std::vector<Task>& tasks,
                     std::function<void()> verify,std::function<void()> reset) {
    CUdevice dev;
    OK(cuDeviceGet(&dev,0));
    CUdevResource full{};
    OK(cuDeviceGetDevResource(dev,&full,CU_DEV_RESOURCE_TYPE_SM));
    const int total=full.sm.smCount,a=full.sm.smCoscheduledAlignment,minimum=full.sm.minSmPartitionSize;
    Graph g;
    for(auto &t:tasks)g.push_back(t.pred);
    std::ofstream log;
    if(mode=="time")log.open("search_"+job+".csv");
    auto before=std::chrono::steady_clock::now();
    auto plans=search(g,total,a,minimum,mode=="time"?&log:nullptr);
    if(plans.size()<2)throw std::invalid_argument("benchmark needs at least two independent tasks");
    const auto &win=*std::min_element(plans.begin(),plans.end(),better);
    const auto &multi=*std::min_element(plans.begin()+1,plans.end(),better);
    const double search_ms=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-before).count();
    int k=multi.sm.size();
    if(mode=="time")fprintf(stderr,"%s selected=%s best_multi=%s cpu_search_and_log_ms=%.3f\n",
        job.c_str(),format(win.sm).c_str(),format(multi.sm).c_str(),search_ms);
    std::map<Split,std::unique_ptr<Streams>> pools;
    std::vector<Execution> runs;
    auto add=[&](std::string name,const Candidate &c,bool gc){
        if(mode!="time"&&name!=mode)return;
        Split key=gc?c.sm:Split(c.sm.size(),0);
        auto &pool=pools[key];
        if(!pool)pool=std::make_unique<Streams>(dev,full,c.sm,gc);
        runs.emplace_back(name,pool.get(),g,c);
    };
    for(const auto &c:plans) {
        int w=c.sm.size();
        if(w==1) {add("one",c,false);continue;}
        add("shared"+std::to_string(w),c,false);
        add("joint"+std::to_string(w),c,true);
    }
    Model model(g);
    auto eq=even(splits(total,a,minimum,k));
    if(eq!=multi.sm)add("same_equal",model.make(eq,3,multi.steps),true);
    add("height_equal",model.make(eq,3,schedule(g,k,false)),true);
    add("edge_equal",model.make(eq,3,schedule(g,k,true)),true);
    add("edge_two",model.make(even(splits(total,a,minimum,2)),3,schedule(g,2,true)),true);
    if(runs.empty())throw std::invalid_argument("unknown configuration");
    std::vector<cudaEvent_t> ev(g.size()),done(limit);
    for(auto &e:ev)OK(cudaEventCreateWithFlags(&e,cudaEventDisableTiming));
    for(auto &e:done)OK(cudaEventCreateWithFlags(&e,cudaEventDisableTiming));
    cudaEvent_t begin,end;
    OK(cudaEventCreate(&begin));OK(cudaEventCreate(&end));
    auto run=[&](const Execution &r){
        const auto &s=r.lanes->stream;
        OK(cudaEventRecord(begin,s[0]));
        for(size_t i=1;i<s.size();i++)OK(cudaStreamWaitEvent(s[i],begin));
        for(auto step:r.plan.steps) {
            int id=step.task;
            auto lane=s[step.stream];
            for(int pred:r.waits[id])OK(cudaStreamWaitEvent(lane,ev[pred]));
            tasks[id].submit(lane);
            if(r.record[id])OK(cudaEventRecord(ev[id],lane));
        }
        for(size_t i=1;i<s.size();i++) {
            OK(cudaEventRecord(done[i],s[i]));
            OK(cudaStreamWaitEvent(s[0],done[i]));
        }
        OK(cudaEventRecord(end,s[0]));OK(cudaEventSynchronize(end));OK(cudaGetLastError());
        float ms; OK(cudaEventElapsedTime(&ms,begin,end));return ms;
    };
    if(mode=="time"){
        std::ofstream sc("plan_"+job+".csv"),tm("time_"+job+".csv"),info("config_"+job+".csv");
        info<<"policy,width,sm,rule,model_score,adjacent,cross,selected,best_multi,loads\n";
        sc<<"policy,step,stream,task,parents,wait_for\n";
        for(auto &r:runs) {
            auto &c=r.plan;
            Split loads(c.sm.size());
            for(auto [v,s,t]:c.steps){
                sc<<r.name<<','<<t<<','<<s<<','<<v<<',';
                for(int u:g[v])sc<<u<<' ';
                sc<<',';
                for(int u:r.waits[v])sc<<u<<' ';
                sc<<'\n';
                loads[s]++;
            }
            bool selected=r.name==(win.sm.size()==1?"one":"joint"+std::to_string(win.sm.size()));
            info<<r.name<<','<<c.sm.size()<<','<<(r.lanes->ctx.empty()?"shared":format(c.sm))<<','<<c.rule<<','
                <<c.score<<','<<c.adjacent<<','<<c.cross<<','<<selected<<','<<(r.name=="joint"+std::to_string(k))<<','<<format(loads)<<'\n';
            reset(); OK(cudaDeviceSynchronize());run(r);verify();
            fprintf(stderr,"%s %s verified\n",job.c_str(),r.name.c_str());
        }
        sc.close();info.close();
        tm<<"job,policy,trial,ms\n";tm.precision(9);
        std::vector<int> ids(runs.size());
        std::iota(ids.begin(),ids.end(),0);
        std::mt19937 rng(314159);
        for(int t=-10;t<101;t++) {
            std::shuffle(ids.begin(),ids.end(),rng);
            for(int id:ids) {
                auto &r=runs[id];
                float ms=run(r);
                if(t>=0)tm<<job<<','<<r.name<<','<<t<<','<<ms<<'\n';
            }
        }
    }else{
        for(int i=0;i<10;i++)run(runs[0]);
        OK(cudaProfilerStart());run(runs[0]);OK(cudaProfilerStop());
    }
    for(auto e:ev)OK(cudaEventDestroy(e));
    for(auto e:done)OK(cudaEventDestroy(e));
    OK(cudaEventDestroy(begin));OK(cudaEventDestroy(end));
}
