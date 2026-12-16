#include "../joint/runner.cuh"
#include "../methods/bench.cuh"
#include <cuda_fp16.h>
#include <cassert>
#include <cstdint>
#include <cstring>
namespace functional {
struct Shape {
    int n,v;
    __device__ int elements() const {return n*v;}
    __device__ int back() const {return v;}
};
template<class T> struct Ops {
    __device__ static float exp(float x){return expf(x);}
    __device__ static float log(float x){return logf(x);}
};
}
constexpr unsigned WARP_SIZE=32,GGML_CUDA_FULL_THREAD_MASK=0xffffffff;
using ggml_cuda_thread_mask_t=unsigned;
__device__ constexpr int ggml_cuda_get_physical_warp_size(){return 32;}
#include "kernels.cuh"
// Same reference-token scoring for all three engines.
__global__ void score(const float* probs,const int* y,float* loss,int n,int v,bool logs){
    int i=threadIdx.x;
    if(i<n){float a=probs[i*v+y[i]];loss[i]=logs?-a:-logf(a);}
}
using Rows=std::vector<int>;
#include "cache_wave/splits.hpp"
#include "shared_gc/splits.hpp"
#include "sm_select/splits.hpp"
#include "control.cuh"
#ifdef HYBRID_GC
#include "hybrid/bench.cuh"
#include "dag_share/bench.cuh"
#include "sm_select/bench.cuh"
#include "cache_wave/bench.cuh"
#include "wave_validation/bench.cuh"
#include "shared_gc/revised.cuh"
#endif
#ifdef SM_SWEEP
#include "sm_sweep/sweep.cuh"
#endif
int evaluate_app(int argc,char**argv){
    if(argc!=4)return 1;
    std::string job=argv[1],mode=argv[2],tag=job.substr(0,2);
    // Engine comparison on the exact same reference logits.
    std::string input=tag=="tm"||tag=="mx"?"mt":tag=="tl"?"lm":tag;
    std::map<std::string,Rows> splits={
        {"a",{128,128}},{"b",{192,64}},{"c",{128,64,64}},{"d",{112,64,48,32}},
        {"e",{96,64,48,32,16}},{"f",{64,64,64,64}},{"g",{224,32}},{"h",{160,96}}};
    splits.insert(validation_splits().begin(),validation_splits().end());
    add_pool_inputs(splits);
    add_selection_holdout(splits);
    bool reverse=job.size()==5 && job.back()=='r';
    Rows rows=splits.at(job.substr(3,reverse?1:std::string::npos));
    if(reverse)std::reverse(rows.begin(),rows.end());
    bool wave=mode=="hybrid-plan"||mode=="hybrid-run"||mode.find("hybrid-wave-")==0;
    const bool revised=mode=="hybrid-plan"||mode=="hybrid-run";
    bool validation=mode.find("hybrid-check-")==0;
    bool half=mode=="hybrid-half-plan"||mode=="hybrid-half-run";
    bool selection=half||mode.find("hybrid-screen-")==0||mode.find("hybrid-confirm-")==0;
    bool dag=selection||mode.find("hybrid-dag-")==0||mode.find("hybrid-pool-")==0;
#ifndef HYBRID_GC
    if(dag||wave||validation)throw std::invalid_argument("build with HYBRID_GC");
#endif
    int n,v;double expected;
    std::ifstream f(std::string(argv[3])+"/"+input+".bin",std::ios::binary);
    f.read((char*)&n,4);f.read((char*)&v,4);f.read((char*)&expected,8);
    if(!f||n!=256||v<32000||v>200000||std::accumulate(rows.begin(),rows.end(),0)!=n)return 2;
    std::vector<int> ids(n);std::vector<float> x(n*v);
    f.read((char*)ids.data(),4*n);f.read((char*)x.data(),4*n*v);
    if(!f||*std::min_element(ids.begin(),ids.end())<0||*std::max_element(ids.begin(),ids.end())>=v)return 3;
    OK(cudaSetDevice(0));
    float *in,*out,*loss;int *y;
    OK(cudaMalloc(&in,4*n*v));OK(cudaMalloc(&out,4*n*v));
    OK(cudaMalloc(&loss,4*n));OK(cudaMalloc(&y,4*n));
    OK(cudaMemcpy(in,x.data(),4*n*v,cudaMemcpyHostToDevice));
    OK(cudaMemcpy(y,ids.data(),4*n,cudaMemcpyHostToDevice));
    bool marian=tag=="mt"||tag=="mx";
    bool logs=marian||tag=="wh"||tag=="tm"||tag=="tl";
    int block=tag=="mt"?512:1024;
    int maxsmem;OK(cudaDeviceGetAttribute(&maxsmem,cudaDevAttrMaxSharedMemoryPerBlockOptin,0));
    int shared=((v+31)/32*32+32)*4;
    bool local=shared<=maxsmem;
    int bytes=logs?block*4:(local?shared:128);
    using namespace at::native;
    auto ct=cunn_SoftMaxForward<float,float,float,unsigned,int32_t,LogSoftMaxForwardEpilogue>;
    auto gg=local?soft_max_f32<true,0,0,float>:soft_max_f32<false,0,0,float>;
    const void* fn=marian?(const void*)gLogSoftmax<float,float>:logs?(const void*)ct:(const void*)gg;
    if(!logs && local)OK(cudaFuncSetAttribute(gg,cudaFuncAttributeMaxDynamicSharedMemorySize,bytes));
    int resident=0;
    if(!dag && !revised)OK(cudaOccupancyMaxActiveBlocksPerMultiprocessor(&resident,fn,block,bytes));
    auto first=[=](int off,int len,cudaStream_t s){
        float *a=in+off*v,*b=out+off*v;
        if(marian)gLogSoftmax<float,float><<<len,block,bytes,s>>>(b,{len,v},a);
        else if(logs)ct<<<len,block,bytes,s>>>(b,a,v,nullptr);
        else{
            soft_max_params p{};p.scale=1;p.ne00=p.ncols=v;p.ne01=p.nrows_x=len;
            p.ne02=p.ne03=p.ne12=p.ne13=p.nheads=1;
            gg<<<len,block,bytes,s>>>(a,nullptr,nullptr,b,p);
        }
    };
    auto second=[=](int off,int len,cudaStream_t s){
        score<<<1,256,0,s>>>(out+off*v,y+off,loss+off,len,v,logs);
    };
    std::vector<Task> tasks;
    for(int k=0;k<2;k++){
        int off=0,i=0;
        for(int len:rows){
            tasks.push_back({k?Rows{i}:Rows{},[=](cudaStream_t s){if(!k) first(off,len,s);else second(off,len,s);}});
            off+=len;i++;
        }
    }
#ifdef SM_SWEEP
    if(mode.find("sweep")==0){
        sweep(job,mode,rows,resident,v,tasks,in,out,loss,first,second);
        OK(cudaFree(in));OK(cudaFree(out));OK(cudaFree(loss));OK(cudaFree(y));
        return 0;
    }
#endif
    std::vector<float> gold(n*v),ref(n);
    if(mode=="hybrid-wave-time"||mode=="hybrid-check-time"||mode=="time"||mode=="control"||mode=="hybrid-time"||mode=="hybrid-pair"||mode=="hybrid-dag-time"||mode=="hybrid-pool-time"||mode=="hybrid-screen-time"||mode=="hybrid-confirm-time"){
        first(0,n,0);second(0,n,0);
        OK(cudaMemcpy(gold.data(),out,n*v*4,cudaMemcpyDeviceToHost));
        OK(cudaMemcpy(ref.data(),loss,n*4,cudaMemcpyDeviceToHost));
        double total=0,err=0;
        for(int i=0;i<n;i++){
            const float *p=x.data()+i*v;
            double mx=*std::max_element(p,p+v),sum=0;
            for(int j=0;j<v;j++)sum+=std::exp(p[j]-mx);
            double exact=std::log(sum)+mx-p[ids[i]];
            if(!std::isfinite(ref[i]))return 6;
            total+=ref[i];err=std::max(err,std::abs(ref[i]-exact));
        }
        std::cerr<<"v="<<v<<" block="<<block<<" smem="<<bytes<<" active="<<resident<<" mean="<<total/n<<" file="<<expected<<" max_error="<<err<<"\n";
        if(!std::isfinite(expected)||err>1e-4||std::abs(total/n-expected)>1e-4)return 7;
    }
    auto verify=[&](){
        std::vector<float> p(n*v),l(n);
        OK(cudaMemcpy(p.data(),out,n*v*4,cudaMemcpyDeviceToHost));
        OK(cudaMemcpy(l.data(),loss,n*4,cudaMemcpyDeviceToHost));
        if(p!=gold||l!=ref)throw std::runtime_error("output mismatch");
    };
    auto reset=[&](){OK(cudaMemset(out,0xff,4*n*v));OK(cudaMemset(loss,0xff,4*n));};
#ifdef HYBRID_GC
    if(revised){
        CUdevice dev;CUdevResource res{};
        OK(cuDeviceGet(&dev,0));
        OK(cuDeviceGetDevResource(dev,&res,CU_DEV_RESOURCE_TYPE_SM));
        const auto plan=persistent::allocate_streams(rows,res.sm.smCount);
        const auto layers=shared_gc::describe(tasks,plan.lane);
        const int sm=shared_gc::revised(layers,res.sm.smCount,res.sm.smCoscheduledAlignment);
        std::cout<<std::setprecision(10)<<job<<",lanes="<<format(plan.lane)
                 <<",main=shared,workers="<<sm<<",rule=revised";
        if(mode=="hybrid-run"){
            const auto env=std::getenv("GC_REPEAT");
            const int repeat=env?std::stoi(env):1;
            if(repeat<1)throw std::invalid_argument("GC_REPEAT must be positive");
            persistent::Session session(plan,{sm});
            double ms=0;
            for(int i=0;i<repeat;++i)ms+=session.run(tasks);
            std::cout<<",repeats="<<repeat<<",mean_gpu_ms="<<ms/repeat;
        }
        std::cout<<'\n';
    }
    else if(wave)persistent::wave_execute(job,mode=="hybrid-wave-run"?"hybrid-run":
        mode=="hybrid-wave-plan"?"hybrid-plan":mode,rows,resident,v,tasks,reset,verify);
    else if(validation)wave_check::execute(job,mode,rows,resident,v,tasks,reset,verify);
    else if(selection)sm_select::execute(job,half?(mode=="hybrid-half-plan"?"hybrid-plan":"hybrid-run"):mode,tasks,reset,verify);
    else if(dag)dag_share::execute(job,mode=="hybrid-pool-plan"?"hybrid-plan":mode=="hybrid-pool-run"?"hybrid-run":mode,tasks,reset,verify);
    else if(mode.find("hybrid-")==0)hybrid_bench(job,mode,rows,resident,v,tasks,reset,verify);
    else
#endif
    if(mode=="control")compare_batch(job,rows,resident,v*8,first,second,reset,verify);
    else compare_gc(job,mode,tasks,rows,resident,v*8,verify,reset);
    OK(cudaFree(in));OK(cudaFree(out));OK(cudaFree(loss));OK(cudaFree(y));
    return 0;
}
int main(int argc,char**argv){
    if(argc==4)return evaluate_app(argc,argv);
    if(argc<5||argc%2!=0)return 1;
    for(int i=2;i<argc;i+=2){
        char *args[]={argv[0],argv[i],argv[i+1],argv[1]};
        int rc=evaluate_app(4,args);
        if(rc)return rc;
    }
    return 0;
}
