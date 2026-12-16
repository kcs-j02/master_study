#pragma once
#include <set>
namespace pdfbench {
using V=std::vector<int>;
struct Run {
    std::string name;
    V order,lane;
    std::vector<cudaStream_t> streams;
};
template<class First,class Second,class Reset,class Verify>
void execute(const std::string& job,const std::string& mode,const V& rows,int active,int vocab,
             const std::vector<Task>& tasks,First first,Second second,Reset reset,Verify verify){
    CUdevice dev;CUdevResource full{};cudaDeviceProp prop;
    OK(cuDeviceGet(&dev,0));OK(cuDeviceGetDevResource(dev,&full,CU_DEV_RESOURCE_TYPE_SM));
    OK(cudaGetDeviceProperties(&prop,0));
    const int total=full.sm.smCount,unit=full.sm.smCoscheduledAlignment,n=rows.size();
    std::vector<V> preds;
    for(const auto& t:tasks)preds.push_back(t.pred);
    // Same decision path as hybrid-run. No occupancy or row count input.
    auto dag=dag_share::choose(preds,total,unit);
    V half=sm_select::allocate(sm_select::selected,dag,total,unit,sm_select::chain_depth(preds));
    if(std::string(sm_select::selected)!="half" || half!=V{56})throw std::logic_error("expected shared half");
    // The original PDF's methods receive their original inputs separately.
    auto plans=cacheplan::choose(rows,total,unit,active,vocab*8,prop.l2CacheSize);
    if(plans.size()!=10)throw std::logic_error("missing original method");
    plans["off"]=plans.at("proposed");plans["grcuda"]=plans.at("equal");
    V rr(n);for(int i=0;i<n;++i)rr[i]=i%2;
    plans["rr2"]={{total,total},rr};plans["serial"]={{total},V(n,0)};
    V lane(dag.logical.lane.begin(),dag.logical.lane.begin()+n);
    if(plans.at("grcuda").lane!=lane)throw std::logic_error("unmatched no-GC layout");
    plans["half"]={V(n,total),lane};
    plans["batch"]={{total},V{0}};
    std::map<V,std::unique_ptr<Streams>> pools;
    std::unique_ptr<AuxiliaryGC> shared;
    std::map<std::string,std::string> sources;
    std::vector<Run> runs;
    std::vector<std::string> labels={"grcuda","proposed","half","batch"};
    for(auto& [name,p]:plans)if(std::find(labels.begin(),labels.end(),name)==labels.end())labels.push_back(name);
    for(auto& name:labels){
        auto& p=plans.at(name);int k=p.sm.size();
        bool split=name!="off" && name!="grcuda" && name!="rr2" && name!="serial" && name!="half" && name!="batch";
        V order;
        if(name=="batch")order={0,1};
        else for(int depth=0;depth<n;depth++)for(int phase=0;phase<2;phase++){
            V waiting(k);
            for(int i=0;i<n;i++)if(waiting[p.lane[i]]++==depth)order.push_back(phase*n+i);
        }
        if((name=="half" || name=="grcuda") && order!=dag.logical.order)
            throw std::logic_error("unmatched submission order");
        const std::string sm=split?format(p.sm):(name=="half"?"pool56":"shared");
        std::string signature=sm+"|"+format(p.lane)+"|"+format(order);
        const auto& source=sources.emplace(signature,name).first->second;
        if(mode=="pdf-freeze"){
            std::cout<<job<<','<<name<<','<<source<<','<<format(rows)<<','<<format(p.lane)<<','<<format(order)
                     <<','<<sm<<','<<active<<','<<vocab<<','<<total<<','<<unit<<'\n';
            continue;
        }
        if(source!=name)continue;
        Run r{name,order,p.lane,{}};
        if(name=="half"){
            shared=std::make_unique<AuxiliaryGC>(k);shared->create(half);
            for(int i=0;i<k;i++)r.streams.push_back(shared->stream(i));
        }else{
            V key=split?p.sm:V(k,0);
            int idle=total-std::accumulate(p.sm.begin(),p.sm.end(),0);
            if(split && idle)key.push_back(idle);
            if(!pools[key])pools[key]=std::make_unique<Streams>(dev,full,key,split);
            auto& streams=pools.at(key)->stream;
            r.streams.assign(streams.begin(),streams.begin()+k);
        }
        runs.push_back(std::move(r));
    }
    if(mode=="pdf-freeze")return;
    cudaEvent_t begin,end,done[5];
    OK(cudaEventCreate(&begin));OK(cudaEventCreate(&end));
    for(auto& e:done)OK(cudaEventCreateWithFlags(&e,cudaEventDisableTiming));
    auto run=[&](const Run& r){
        const auto& s=r.streams;
        OK(cudaEventRecord(begin,s[0]));
        for(size_t j=1;j<s.size();j++)OK(cudaStreamWaitEvent(s[j],begin));
        if(r.name=="batch"){
            first(0,256,s[0]);second(0,256,s[0]);
        }else for(int id:r.order)tasks[id].submit(s[r.lane[id%n]]);
        for(size_t j=1;j<s.size();j++){
            OK(cudaEventRecord(done[j],s[j]));OK(cudaStreamWaitEvent(s[0],done[j]));
        }
        OK(cudaEventRecord(end,s[0]));OK(cudaEventSynchronize(end));OK(cudaGetLastError());
        float ms;OK(cudaEventElapsedTime(&ms,begin,end));return ms;
    };
    V ids(runs.size());std::iota(ids.begin(),ids.end(),0);
    std::mt19937 gen(32871);
    std::cout<<std::setprecision(10);
    if(mode=="pdf-time"){
        for(auto& r:runs){
            reset();OK(cudaDeviceSynchronize());run(r);verify();
            std::cout<<job<<','<<r.name<<",-1,verified\n";
        }
        for(int t=-10;t<101;++t){
            std::shuffle(ids.begin(),ids.end(),gen);
            for(int i:ids){
                auto& r=runs[i];float ms=run(r);
                if(t>=0)std::cout<<job<<','<<r.name<<','<<t<<','<<ms<<'\n';
            }
        }
    }else if(mode=="pdf-counters"){
        for(int t=0;t<3;++t){
            std::shuffle(ids.begin(),ids.end(),gen);
            for(int i:ids){
                auto& r=runs[i];
                for(int z=0;z<10;z++)run(r);
                OK(cudaProfilerStart());run(r);OK(cudaProfilerStop());
                std::cout<<job<<','<<r.name<<','<<t<<'\n';
            }
        }
    }else throw std::logic_error("unknown comparison mode");
    for(auto e:done)OK(cudaEventDestroy(e));
    OK(cudaEventDestroy(begin));OK(cudaEventDestroy(end));
}
}
