#include "../public_priority/public_ops.cuh"
#include "../public_priority/numeric_ops.cuh"
#include "bench.cuh"
namespace sh=sharing;
sh::Choice inputs(const Workload& w){
    int n=w.n,m=w.m;
    return sh::select({sh::read(w.r,n+1),sh::read(w.t,m),sh::read(w.x,n)},
                      {sh::read(w.p,n+1),sh::read(w.q,m),sh::read(w.y,n)},
                      {sh::read(w.p,n+1),sh::read(w.q,m),sh::read(w.a,n)});
}
sh::Choice inputs(const Numeric& w){
    int n=w.n,m=w.m;
    return sh::select({sh::read(w.ptr,n+1),sh::read(w.col,m),sh::read(w.weights,m),sh::read(w.x,n)},
                      {sh::read(w.tptr,n+1),sh::read(w.tcol,m),sh::read(w.tweights,m),sh::read(w.y,n)},
                      {sh::read(w.tptr,n+1),sh::read(w.tcol,m),sh::read(w.tweights,m),sh::read(w.a,n)});
}
template<class W>void compare(W& w,std::string job,std::string mode){
    std::vector<Unit> t;
    std::vector<std::vector<int>> p={{},{},{1},{0,2}};
    for(int i=0;i<4;i++)t.push_back({p[i],[&,i](cudaStream_t s){w.launch(i,s);}});
    std::vector<float> ref;
    if(mode=="time"){for(int i:{1,0,2,3})w.launch(i,0);OK(cudaDeviceSynchronize());ref=w.output();}
    auto verify=[&](){
        auto v=w.output();
        if(memcmp(v.data(),ref.data(),v.size()*4)||!std::all_of(v.begin(),v.end(),[](float x){return std::isfinite(x);}))throw std::logic_error("reference");
    };
    evaluate(job,mode,t,verify,[&](){OK(cudaMemset(w.d,0xff,4*w.count));},inputs(w));
}
int main(int argc,char**argv){
    OK(cudaSetDevice(0));
    if(argc<4||argc%2)return 1;
    for(int i=2;i<argc;i+=2){
        std::string j=argv[i];
        if(j=="Google"||j=="BerkStan"){Workload w("graph",argv[i+1]);compare(w,j,argv[1]);}
        else {Numeric w(j,argv[i+1]);compare(w,j,argv[1]);}
    }
}
