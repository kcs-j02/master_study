#pragma once
#include "../../gc_streams.cuh"
#include <stdexcept>
#include <utility>
#include <numeric>

// Lane zero is an ordinary non-blocking stream in the primary context.
// A single explicit width creates a GC shared by all auxiliary streams.
// One width per worker creates disjoint GCs. No future launches are
// allowed on a lane after seal() has recorded its last completion event.
class AuxiliaryGC {
public:
    using Sizes=std::vector<int>;
    explicit AuxiliaryGC(int count){
        if(count<2||count>5)throw std::invalid_argument("expected 2-5 streams");
        OK(cuDeviceGet(&dev,0));OK(cuDeviceGetDevResource(dev,&full,CU_DEV_RESOURCE_TYPE_SM));
        OK(cudaStreamCreateWithFlags(&main,cudaStreamNonBlocking));
        OK(cudaEventCreate(&begin));
        ends.resize(count);
        for(auto& e:ends)OK(cudaEventCreate(&e));
        workers.resize(count-1);
        if(available()!=int(full.sm.smCount))throw std::logic_error("primary SM count");
    }
    AuxiliaryGC(const AuxiliaryGC&)=delete;
    AuxiliaryGC& operator=(const AuxiliaryGC&)=delete;
    ~AuxiliaryGC(){
        for(auto& w:workers)if(w.s){OK(cudaStreamSynchronize(w.s));w.destroy();}
        OK(cudaStreamDestroy(main));OK(cudaEventDestroy(begin));
        for(auto e:ends)OK(cudaEventDestroy(e));
    }
    int available()const{
        CUdevResource r{};OK(cuStreamGetDevResource(main,&r,CU_DEV_RESOURCE_TYPE_SM));
        return r.sm.smCount;
    }
    cudaStream_t stream(int lane)const{
        if(!lane)return main;
        auto s=workers.at(lane-1).s;
        if(!s)throw std::logic_error("use of released stream");
        return s;
    }
    void create(const Sizes& sm){
        for(auto &w:workers)if(w.s)throw std::logic_error("workers still running");
        pooled=false;
        if(sm.empty()){
            for(auto &w:workers)OK(cudaStreamCreateWithFlags(&w.s,cudaStreamNonBlocking));
            return;
        }
        // The last worker owns a common GC so destruction releases all
        // other streams before destroying that context. No early release.
        pooled=sm.size()==1 && workers.size()>1;
        if(!pooled && sm.size()!=workers.size())throw std::invalid_argument("lane count");
        int remainder=-1;
        std::vector<CU_DEV_SM_RESOURCE_GROUP_PARAMS> params;
        for(int i=0;i<int(sm.size());++i){
            if(sm[i]<int(full.sm.smCoscheduledAlignment))throw std::invalid_argument("small group");
            if(sm[i]%full.sm.smCoscheduledAlignment){
                if(remainder>=0)throw std::invalid_argument("multiple remainders");
                remainder=i;
            }else{
                params.push_back({});params.back().smCount=sm[i];
            }
        }
        // When one worker uses the driver remainder, split off the unused
        // aligned part but do not create a GC for it.
        int spare=int(full.sm.smCount)-std::accumulate(sm.begin(),sm.end(),0);
        if(spare<0)throw std::invalid_argument("too many SMs");
        if(remainder>=0 && spare){params.push_back({});params.back().smCount=spare;}
        std::vector<CUdevResource> parts(params.size());
        CUdevResource rest{};
        if(params.empty())rest=full;
        else OK(cuDevSmResourceSplit(parts.data(),params.size(),&full,&rest,0,params.data()));
        int j=0;
        for(int i=0;i<int(sm.size());i++){
            auto &part=i==remainder?rest:parts.at(j++);
            auto &w=pooled?workers.back():workers[i]; CUdevResourceDesc desc{};
            OK(cuDevResourceGenerateDesc(&desc,&part,1));
            OK(cuGreenCtxCreate(&w.gc,desc,dev,CU_GREEN_CTX_DEFAULT_STREAM));
            auto attach=[&](Worker& target){
                OK(cuGreenCtxStreamCreate(&target.s,w.gc,CU_STREAM_NON_BLOCKING,0));
                CUdevResource actual{};
                OK(cuStreamGetDevResource(target.s,&actual,CU_DEV_RESOURCE_TYPE_SM));
                if(int(actual.sm.smCount)!=sm[i])throw std::logic_error("worker SM count");
            };
            if(pooled){for(auto& target:workers)attach(target);}
            else attach(w);
        }
        if(available()!=int(full.sm.smCount))throw std::logic_error("primary reduced");
    }
    void start(){
        OK(cudaEventRecord(begin,main));
        for(auto &w:workers)OK(cudaStreamWaitEvent(w.s,begin,0));
    }
    void seal(int lane){OK(cudaEventRecord(ends.at(lane),stream(lane)));}
    static bool complete(cudaEvent_t event){
        auto rc=cudaEventQuery(event);
        if(rc==cudaErrorNotReady)return false;
        OK(rc);return true;
    }
    struct Completion {
        float ms=0,main_ms=0,last_worker_ms=0;
        int released_before_main_end=0;
        Sizes order;
    };
    // Waiting does not destroy or recreate any stream or GC.
    float wait_reusable()const{
        float max_ms=0;
        for(auto e:ends){
            OK(cudaEventSynchronize(e));
            float ms;OK(cudaEventElapsedTime(&ms,begin,e));
            max_ms=std::max(max_ms,ms);
        }
        return max_ms;
    }
    Completion finish(bool early){
        if(pooled && early)throw std::logic_error("shared GC must outlive every stream");
        Completion result;
        int pending=workers.size();
        if(!early)OK(cudaEventSynchronize(ends[0]));
        // Poll all end events. Waiting in stream index order can strand
        // finished workers behind a slow first worker.
        while(pending){
            for(int j=1;j<int(ends.size());++j){
                auto& w=workers[j-1];
                if(!w.s || !complete(ends[j]))continue;
                w.destroy();
                if(!complete(ends[0]))result.released_before_main_end++;
                result.order.push_back(j);
                --pending;
            }
        }
        OK(cudaEventSynchronize(ends[0]));
        OK(cudaEventElapsedTime(&result.main_ms,begin,ends[0]));
        for(int j=1;j<int(ends.size());++j){
            float t;OK(cudaEventElapsedTime(&t,begin,ends[j]));
            result.last_worker_ms=std::max(t,result.last_worker_ms);
        }
        result.ms=std::max(result.main_ms,result.last_worker_ms);
        if(available()!=int(full.sm.smCount))throw std::logic_error("primary SM count after release");
        return result;
    }
private:
    struct Worker{
        CUgreenCtx gc=nullptr;
        cudaStream_t s=nullptr;
        void destroy(){
            OK(cudaStreamDestroy(s));s=nullptr;
            if(gc){OK(cuGreenCtxDestroy(gc));gc=nullptr;}
        }
    };
    CUdevice dev{};CUdevResource full{};
    cudaStream_t main=nullptr;
    cudaEvent_t begin=nullptr;
    std::vector<cudaEvent_t> ends;
    std::vector<Worker> workers;
    bool pooled=false;
};
