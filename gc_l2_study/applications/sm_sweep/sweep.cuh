#pragma once
#include <cupti_range_profiler_util.h>
#include <iomanip>
#include <random>

namespace sweep_detail {
using namespace cupti::utils;
void require(bool condition,const char* msg){
    if(!condition)throw std::runtime_error(msg);
}
__global__ void compare_values(const float* a,const float* b,int n,int *bad){
    for(int i=blockIdx.x*blockDim.x+threadIdx.x;i<n;i+=blockDim.x*gridDim.x)
        if(a[i]!=b[i])atomicExch(bad,1);
}
int sum(const Rows& x){return std::accumulate(x.begin(),x.end(),0);}
std::vector<Rows> candidates(int total,int step,int k,int maxExplicit){
    // Each explicit group is aligned. One driver remainder may be used or left idle.
    std::set<Rows> options;
    Rows p(k);
    std::function<void(int,int)> visit=[&](int i,int left){
        if(i==k){
            if(total-left<=maxExplicit)options.insert(p);
            if(left==total%step)for(int j=0;j<k;j++)if(total-left-p[j]<=maxExplicit){
                p[j]+=left;options.insert(p);p[j]-=left;
            }
            return;
        }
        for(int m=step;m<=left;m+=step){p[i]=m;visit(i+1,left-m);}
    };
    visit(0,total);
    std::vector<Rows> result(options.begin(),options.end());
    result.push_back({}); // GC off, identical streams and task order
    return result;
}
struct Events{
    cudaEvent_t start,end,done[5];
    Events(){
        OK(cudaEventCreate(&start));OK(cudaEventCreate(&end));
        for(auto &e:done)OK(cudaEventCreateWithFlags(&e,cudaEventDisableTiming));
    }
    ~Events(){
        for(auto e:done)OK(cudaEventDestroy(e));
        OK(cudaEventDestroy(start));OK(cudaEventDestroy(end));
    }
};
}
template<class First,class Second>
void sweep(std::string job,std::string mode,const Rows& rows,int active,int vocab,
           const std::vector<Task>& tasks,float*,float* out,float* loss,First first,Second second){
    using namespace sweep_detail;
    CUdevice dev;CUdevResource full{};cudaDeviceProp prop;
    OK(cuDeviceGet(&dev,0));OK(cuDeviceGetDevResource(dev,&full,CU_DEV_RESOURCE_TYPE_SM));
    OK(cudaGetDeviceProperties(&prop,0));
    int total=full.sm.smCount,step=full.sm.smCoscheduledAlignment,n=rows.size();
    require(total==114 && step==8 && prop.l2CacheSize==52428800,"different device");
    // Planning has no input from the timing/profiling runs.
    const auto plan=cacheplan::choose(rows,total,step,active,8*vocab,prop.l2CacheSize).at("proposed");
    int k=plan.sm.size();
    CU_DEV_SM_RESOURCE_GROUP_PARAMS params{};
    CUdevResource group{},remainder{};
    OK(cuDevSmResourceSplit(&group,1,&full,&remainder,0,&params));
    require(group.sm.smCount==104 && remainder.sm.smCount==10,"device grouping changed");
    auto choices=candidates(total,step,k,group.sm.smCount);
    std::cout<<std::setprecision(10);
    if(mode=="sweep-plan"){
        std::cout<<job<<','<<format(rows)<<','<<vocab<<','<<active<<','<<format(plan.lane)<<','<<format(plan.sm)<<','
                 <<total-sum(plan.sm)<<','<<plan.waves<<','<<plan.wave_peak<<','<<plan.score<<','<<choices.size()-1<<'\n';
        return;
    }
    bool timing=mode=="sweep-time", profiling=mode=="sweep-profile", test=mode=="sweep-test",ncu=mode=="sweep-ncu";
    require(timing || profiling || test || ncu,"unknown sweep mode");
    std::mt19937 gen(73487);
    std::shuffle(choices.begin(),choices.end(),gen);
    std::vector<int> order;
    for(int d=0;d<n;d++)for(int phase=0;phase<2;phase++){
        Rows waiting(k,0);
        for(int i=0;i<n;i++)if(waiting[plan.lane[i]]++==d)order.push_back(phase*n+i);
    }
    Events ev;
    auto run=[&](Streams& pool){
        auto& s=pool.stream;
        OK(cudaEventRecord(ev.start,s[0]));
        for(int j=1;j<k;j++)OK(cudaStreamWaitEvent(s[j],ev.start));
        for(int t:order)tasks[t].submit(s[plan.lane[t%n]]);
        for(int j=1;j<k;j++){
            OK(cudaEventRecord(ev.done[j],s[j]));OK(cudaStreamWaitEvent(s[0],ev.done[j]));
        }
        OK(cudaEventRecord(ev.end,s[0]));OK(cudaEventSynchronize(ev.end));OK(cudaGetLastError());
        float ms;OK(cudaEventElapsedTime(&ms,ev.start,ev.end));return ms;
    };
    float *gold=nullptr,*ref=nullptr; int *bad=nullptr;
    if(timing){
        OK(cudaMalloc(&gold,256*vocab*4));OK(cudaMalloc(&ref,256*4));OK(cudaMalloc(&bad,4));
        first(0,256,0);second(0,256,0);
        OK(cudaMemcpy(gold,out,256*vocab*4,cudaMemcpyDeviceToDevice));
        OK(cudaMemcpy(ref,loss,256*4,cudaMemcpyDeviceToDevice));
        OK(cudaMemset(bad,0,4));
    }
    CUcontext context;OK(cuCtxGetCurrent(&context));
    using namespace cupti::utils;
    std::unique_ptr<RangeProfiler> prof;
    std::unique_ptr<MetricEvaluator> eval;
    std::vector<std::string> metrics={"lts__t_sectors_lookup_hit.sum","lts__t_sectors_lookup_miss.sum","dram__bytes_read.sum"};
    const int reps=3, chunk=20;
    // CUPTI disallows creating new green contexts after the range profiler starts.
    std::vector<std::unique_ptr<Streams>> prepared;
    auto make=[&](Rows key){
        bool gc=!key.empty();
        if(!gc)key.assign(k,0);
        else if(sum(key)<total)key.push_back(total-sum(key));
        return std::make_unique<Streams>(dev,full,key,gc);
    };
    if(profiling || test){
        for(auto &key:choices)prepared.push_back(make(key));
        prof=std::make_unique<RangeProfiler>(context);
        eval=std::make_unique<MetricEvaluator>(context);
    }
    for(int base=0;base<int(choices.size());base+=chunk){
        int count=std::min(chunk,int(choices.size())-base);
        std::vector<std::unique_ptr<Streams>> pools;
        std::vector<std::string> labels;
        for(int i=0;i<count;i++){
            Rows key=choices[base+i];bool gc=!key.empty();
            labels.push_back(gc?format(key):"off");
            pools.emplace_back(prepared.empty()?make(key):std::move(prepared[base+i]));
            if(timing){
                OK(cudaMemset(out,0xff,256*vocab*4));OK(cudaMemset(loss,0xff,256*4));
                OK(cudaDeviceSynchronize());run(*pools.back());
                compare_values<<<1024,256>>>(gold,out,256*vocab,bad);
                compare_values<<<1,256>>>(ref,loss,256,bad);
                int error=0;OK(cudaMemcpy(&error,bad,4,cudaMemcpyDeviceToHost));
                require(!error,"split output mismatch");
            }
        }
        Rows ids(count);std::iota(ids.begin(),ids.end(),0);
        if(timing){
            int samples=job.back()=='b'?101:21;
            for(int t=-10;t<samples;t++){
                std::shuffle(ids.begin(),ids.end(),gen);
                for(int i:ids){
                    float ms=run(*pools[i]);
                    if(t>=0)std::cout<<job<<','<<labels[i]<<','<<t<<','<<ms<<'\n';
                }
            }
        }else if(ncu){
            for(int r=0;r<reps;r++)for(int w=0;w<count;w++){
                int i=(w+7*r)%count;
                for(int j=0;j<4;j++)run(*pools[i]);
                OK(cudaProfilerStart());run(*pools[i]);OK(cudaProfilerStop());
                std::cout<<job<<','<<labels[i]<<','<<r<<'\n';
            }
        }else{
            std::vector<uint8_t> data;
            CUPTI_API_CALL(prof->EnableRangeProfiler());
            CUPTI_API_CALL(prof->SetConfig(CUPTI_UserRange,CUPTI_UserReplay,metrics,data,count*reps));
            int passes=0;
            do{
                CUPTI_API_CALL(prof->StartRangeProfiler());
                for(int r=0;r<reps;r++)for(int w=0;w<count;w++){
                    int i=(w+7*r)%count;
                    for(int j=0;j<4;j++)run(*pools[i]);
                    std::string name="id"+std::to_string(i)+"r"+std::to_string(r);
                    CUPTI_API_CALL(prof->PushRange(name.c_str()));
                    run(*pools[i]);
                    CUPTI_API_CALL(prof->PopRange());
                }
                CUPTI_API_CALL(prof->StopRangeProfiler());
                require(++passes<=8,"too many passes");
            }while(!prof->GetPassState().isAllPassSubmitted);
            CUPTI_API_CALL(prof->DecodeCounterData());
            CUPTI_API_CALL(prof->DisableRangeProfiler());
            std::vector<MetricEvaluator::RangeInfo> ranges;
            eval->evaluateAllRanges(data,metrics,ranges);
            require(int(ranges.size())==count*reps,"missing range");
            for(int i=0;i<count;i++)prepared[base+i]=std::move(pools[i]);
            for(const auto& r:ranges){
                int i,rep;
                require(sscanf(r.rangeName.c_str(),"id%dr%d",&i,&rep)==2,"range name");
                std::cout<<job<<','<<labels.at(i)<<','<<rep<<','<<passes;
                for(auto& m:r.metricAndValues){
                    require(m.value>0 && std::isfinite(m.value),"invalid metric");
                    std::cout<<','<<std::llround(m.value);
                }
                std::cout<<'\n';
            }
        }
        std::cout.flush();
        if(test)break;
    }
    eval.reset();prof.reset();
    if(timing){OK(cudaFree(gold));OK(cudaFree(ref));OK(cudaFree(bad));}
}
