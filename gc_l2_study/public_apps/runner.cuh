#pragma once
#include "../gc_streams.cuh"
#include "../edge/scheduler.hpp"
#include <fstream>
#include <functional>
#include <numeric>
using namespace dag;
struct Task {
    std::vector<int> pred;
    std::function<void(cudaStream_t)> submit;
};
struct Trial {
    std::string name;
    Plan *pool;
    Schedule steps;
    std::vector<std::vector<int>> waits;
    std::vector<bool> record;
    int adjacent=0, sync=0;
    Trial(std::string label,Plan &p,const Graph &g,bool edge)
        :name(label),pool(&p),steps(schedule(g,p.kind?2:1,edge)),waits(g.size()),record(g.size()) {
        std::vector<int> stream(g.size(),-1),slot(g.size(),-1);
        for (auto [v,s,t]:steps) {
            for (int u:g[v]) {
                if (stream[u]<0 || slot[u]>=t) throw std::logic_error("invalid schedule");
                if (s!=stream[u]) { waits[v].push_back(u); record[u]=true; sync++; }
                else if (slot[u]+1==t) adjacent++;
            }
            stream[v]=s;
            slot[v]=t;
        }
    }
};
inline void evaluate(std::string job,std::string mode,const std::vector<Task>& tasks,
                     std::function<void()> verify,std::function<void()> reset) {
    CUdevice dev;
    OK(cuDeviceGet(&dev,0));
    CUdevResource full{};
    OK(cuDeviceGetDevResource(dev,&full,CU_DEV_RESOURCE_TYPE_SM));
    Plan serial{"serial",0},shared{"shared",1},equal{"equal",2};
    for (auto p:{&serial,&shared,&equal}) p->init(dev,full);
    Graph g;
    int nedge=0;
    for (const auto &task:tasks) {g.push_back(task.pred); nedge+=task.pred.size();}
    std::vector<Trial> runs;
    runs.emplace_back("serial",serial,g,false);
    runs.emplace_back("height_shared",shared,g,false);
    runs.emplace_back("edge_shared",shared,g,true);
    runs.emplace_back("height_gc",equal,g,false);
    runs.emplace_back("edge_gc",equal,g,true);
    std::vector<cudaEvent_t> events(tasks.size());
    for (auto &e:events) OK(cudaEventCreateWithFlags(&e,cudaEventDisableTiming));
    cudaEvent_t start,end,other;
    OK(cudaEventCreate(&start)); OK(cudaEventCreate(&end));
    OK(cudaEventCreateWithFlags(&other,cudaEventDisableTiming));
    auto run=[&](const Trial &r) {
        cudaStream_t streams[]={r.pool->b,r.pool->a};
        OK(cudaEventRecord(start,streams[0]));
        if (r.pool->kind) OK(cudaStreamWaitEvent(streams[1],start));
        for (const auto &step:r.steps) {
            int id=step.task;
            auto s=streams[step.stream];
            for (int u:r.waits[id]) OK(cudaStreamWaitEvent(s,events[u]));
            tasks[id].submit(s);
            if (r.record[id]) OK(cudaEventRecord(events[id],s));
        }
        if (r.pool->kind) {
            OK(cudaEventRecord(other,streams[1]));
            OK(cudaStreamWaitEvent(streams[0],other));
        }
        OK(cudaEventRecord(end,streams[0])); OK(cudaEventSynchronize(end));
        OK(cudaGetLastError());
        float ms;
        OK(cudaEventElapsedTime(&ms,start,end));
        return ms;
    };
    if (mode=="time") {
        std::ofstream plan("plan_"+job+".csv"),out("time_"+job+".csv");
        plan<<"policy,slot,stream,task,parents,wait_for\n";
        for (auto &r:runs) {
            for (auto [v,s,t]:r.steps) {
                plan<<r.name<<','<<t<<','<<s<<','<<v<<',';
                for (int u:g[v]) plan<<u<<' ';
                plan<<',';
                for (int u:r.waits[v]) plan<<u<<' ';
                plan<<'\n';
            }
            reset(); OK(cudaDeviceSynchronize()); run(r); verify();
            fprintf(stderr,"%s,%s,all pixels match upstream\n", job.c_str(),r.name.c_str());
        }
        std::mt19937 rng(314159);
        std::vector<int> ids={0,1,2,3,4};
        out<<"job,policy,trial,ms,adjacent,edges,sync,sm0,sm1\n";
        out.precision(9);
        for (int t=-10;t<101;t++) {
            std::shuffle(ids.begin(),ids.end(),rng);
            for (int id:ids) {
                const auto &r=runs[id];
                float ms=run(r);
                if(t>=0) out<<job<<','<<r.name<<','<<t<<','<<ms<<','<<r.adjacent<<','<<nedge<<','<<r.sync<<','<<r.pool->sm[1]<<','<<r.pool->sm[0]<<'\n';
            }
        }
    } else {
        auto r=std::find_if(runs.begin(),runs.end(),[&](auto &x){return x.name==mode;});
        if(r==runs.end()) throw std::invalid_argument("unknown mode");
        for (int i=0;i<10;i++) run(*r);
        OK(cudaProfilerStart()); run(*r); OK(cudaProfilerStop());
    }
    for(auto e:events) OK(cudaEventDestroy(e));
    for(auto e:{start,end,other}) OK(cudaEventDestroy(e));
    for(auto p:{&serial,&shared,&equal}) p->close();
}
