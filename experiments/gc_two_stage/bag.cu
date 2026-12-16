#include "../gc_l2/embedding.cuh"
#include "bench.cuh"
int main(int argc,char**argv){
    if(argc!=2)return 1;
    std::string mode=argv[1];
    OK(cudaSetDevice(0));
    Table a(0,256,47),b(0,256,72927344);
    a.prepare(24,64);b.prepare(40,64);
    OK(cudaDeviceSynchronize());
    for(int n:{512,8192}){
        std::vector<Unit> tasks;
        for(Table* t:{&a,&b})tasks.push_back({{},[=](cudaStream_t s){t->stream=s;t->launch(n);}});
        std::vector<float> ref;
        auto copy=[&](){
            std::vector<float> v(bags*256);
            OK(cudaMemcpy(v.data(),a.out,bags*512,cudaMemcpyDeviceToHost));
            OK(cudaMemcpy(v.data()+bags*128,b.out,bags*512,cudaMemcpyDeviceToHost));
            return v;
        };
        if(mode=="time"){
            for(auto& t:tasks)t.submit(0);
            OK(cudaDeviceSynchronize());a.verify();b.verify();ref=copy();
        }
        evaluate("bag"+std::to_string(n),mode,tasks,[&](){if(copy()!=ref)throw std::logic_error("bag");},
            [&](){OK(cudaMemset(a.out,0xff,bags*512));OK(cudaMemset(b.out,0xff,bags*512));});
    }
}
