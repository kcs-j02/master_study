#include "policy.hpp"
void compare_gc(std::string job,std::string mode,const std::vector<Task>& tasks,std::vector<int> rows,
                int active,int rowbytes,std::function<void()> verify,std::function<void()> reset){
    using namespace cacheplan;
    CUdevice dev;CUdevResource full{};cudaDeviceProp prop;
    OK(cuDeviceGet(&dev,0));OK(cuDeviceGetDevResource(dev,&full,CU_DEV_RESOURCE_TYPE_SM));
    OK(cudaGetDeviceProperties(&prop,0));
    int total=full.sm.smCount,unit=full.sm.smCoscheduledAlignment,n=rows.size();
    for(int i=0;i<n;i++)if(!tasks[i].pred.empty()||tasks[i+n].pred!=V{i})throw std::logic_error("expected pairs");
    auto start=std::chrono::steady_clock::now();
    auto plans=choose(rows,total,unit,active,rowbytes,prop.l2CacheSize);
    double us=std::chrono::duration<double,std::micro>(std::chrono::steady_clock::now()-start).count();
    if(plans.size()!=10)throw std::logic_error("missing plan");
    plans["off"]=plans.at("proposed");plans["grcuda"]=plans.at("equal");
    V rr(n);for(int i=0;i<n;i++)rr[i]=i%2;
    plans["rr2"]={{total,total},rr};
    plans["serial"]={{total},V(n,0)};
    std::map<V,std::unique_ptr<Streams>> pools;
    struct Run{std::string label;cacheplan::Plan plan;Streams* pool;};
    std::vector<Run> runs;
    std::ofstream log;
    if(mode=="time"){
        log.open(job+"_plans.csv");
        log<<"method,rows,active,sm,idle,lanes,peak_bytes,rounds,wave_peak,score,all_search_us\n";
    }
    for(auto &[label,p]:plans){
        if(mode!="time"&&mode!=label)continue;
        bool gc=label!="off"&&label!="grcuda"&&label!="serial"&&label!="rr2";
        if(!gc){p.peak=p.waves=p.wave_peak=0;p.score=0;}
        V key=gc?p.sm:V(p.sm.size(),0);
        int idle=total-std::accumulate(p.sm.begin(),p.sm.end(),0);
        if(gc&&idle)key.push_back(idle);
        if(!pools[key])pools[key]=std::make_unique<Streams>(dev,full,key,gc);
        runs.push_back({label,p,pools[key].get()});
        if(mode=="time")log<<label<<','<<format(rows)<<','<<active<<','<<(gc?format(p.sm):"shared")<<','<<(gc?idle:0)<<','<<format(p.lane)<<','<<p.peak<<','<<p.waves<<','<<p.wave_peak<<','<<p.score<<','<<us<<'\n';
    }
    cudaEvent_t begin,end,done[5];OK(cudaEventCreate(&begin));OK(cudaEventCreate(&end));
    for(auto &e:done)OK(cudaEventCreateWithFlags(&e,cudaEventDisableTiming));
    auto run=[&](const Run&r){
        const auto &s=r.pool->stream;int k=r.plan.sm.size();
        OK(cudaEventRecord(begin,s[0]));
        for(int j=1;j<k;j++)OK(cudaStreamWaitEvent(s[j],begin));
        // Round robin by chain depth within each lane, producer then consumer.
        V waiting(k);
        for(int depth=0;depth<n;depth++)for(int phase=0;phase<2;phase++){
            std::fill(waiting.begin(),waiting.end(),0);
            for(int i=0;i<n;i++){
                int j=r.plan.lane[i];
                if(waiting[j]++==depth)tasks[phase*n+i].submit(s[j]);
            }
        }
        for(int j=1;j<k;j++){OK(cudaEventRecord(done[j],s[j]));OK(cudaStreamWaitEvent(s[0],done[j]));}
        OK(cudaEventRecord(end,s[0]));OK(cudaEventSynchronize(end));OK(cudaGetLastError());
        float ms;OK(cudaEventElapsedTime(&ms,begin,end));return ms;
    };
    if(mode=="time"){
        V ids;
        for(auto &r:runs){reset();OK(cudaDeviceSynchronize());run(r);verify();ids.push_back(ids.size());std::cerr<<r.label<<" verified\n";}
        std::mt19937 gen(32871);
        std::ofstream out(job+"_times.csv");out<<"trial,method,ms\n";out.precision(9);
        for(int i=-10;i<101;i++){
            std::shuffle(ids.begin(),ids.end(),gen);
            for(int j:ids){auto ms=run(runs[j]);if(i>=0)out<<i<<','<<runs[j].label<<','<<ms<<'\n';}
        }
    }else{
        if(runs.size()!=1)throw std::logic_error("bad label");
        for(int i=0;i<10;i++)run(runs[0]);
        OK(cudaProfilerStart());run(runs[0]);OK(cudaProfilerStop());
    }
    for(auto e:done)OK(cudaEventDestroy(e));
    OK(cudaEventDestroy(begin));OK(cudaEventDestroy(end));
}
