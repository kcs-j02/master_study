#include "bench.cuh"
#include <cstring>
int main(int argc,char **argv){
    if(argc!=4)return 1;
    const std::string job=argv[1],mode=argv[2];
    bool img=job=="image";
    if(!img && job!="ml")return 2;
    OK(cudaSetDevice(0));
    auto graph=stg::load_stg_without_comm(argv[3]);
    auto kind=img?stg::BenchmarkKind::IMAGE_PROCESSING:stg::BenchmarkKind::MACHINE_LEARNING;
    if(graph.benchmark_kind!=kind)return 3;
    auto w=stg::kesco::create_workspace(kind);
    std::vector<static_pair::Task> tasks;
    for(const auto &t:graph.tasks){
        if(t.id!=int(tasks.size()))throw std::invalid_argument("non topological STG");
        TaskSpec spec;spec.id=t.id;spec.benchmark_kind=kind;
        tasks.push_back({t.preds,[spec,&w](cudaStream_t stream){stg::kesco::launch(spec,w,stream);}});
    }
    auto reset=[&](){
        if(img){
            float hi=-1000,lo=1000;
            OK(cudaMemcpy(w.f[13],&hi,4,cudaMemcpyHostToDevice));
            OK(cudaMemcpy(w.f[14],&lo,4,cudaMemcpyHostToDevice));
        }else for(int i:{6,7})OK(cudaMemset(w.f[i],0,size_t(w.n)*10*sizeof(float)));
    };
    void* out=img?static_cast<void*>(w.f[2]):static_cast<void*>(w.i[1]);
    size_t bytes=size_t(w.n)*(img?w.n:1)*4;
    std::vector<char> gold;
    if(mode=="time"){
        reset();
        for(auto& t:tasks)t.submit(0);
        gold.resize(bytes);
        OK(cudaMemcpy(gold.data(),out,bytes,cudaMemcpyDeviceToHost));
    }
    auto verify=[&](){
        std::vector<char> value(bytes);
        OK(cudaMemcpy(value.data(),out,bytes,cudaMemcpyDeviceToHost));
        if(value!=gold)throw std::logic_error("serial output mismatch");
        auto result=stg::kesco::validate_workspace(w);
        if(!result.applicable||!result.passed)throw std::logic_error("KESCO check");
    };
    static_pair::evaluate(job,mode,tasks,verify,reset,21,true);
    stg::kesco::destroy_workspace(w);
}
