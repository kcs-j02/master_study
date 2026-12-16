#include "schedule.hpp"
#include <cassert>
#include <iostream>
using namespace persistent;
int main(){
    Capacity wh{114,8,104,2,51864,52428800};
    auto b=allocate_streams({192,64},114);
    assert(b.lane==Vec({0,1,0,1}) && assign(b,wh)==Vec{32});
    auto d=allocate_streams({112,64,48,32},114);
    assert(assign(d,wh)==Vec({24,16,16}));
    assert(assign(d,wh,false)==Vec({32,24,16}));
    auto two=allocate_streams({112,64,48,32},114,true);
    assert(two.lane==Vec({0,1,0,1,0,1,0,1}));
    assert(assign(two,wh)==Vec{32});
    auto q=allocate_streams({96,64,48,32,16},114);
    assert(assign(q,{114,8,104,2,151936,52428800})==Vec({8,8,8,8}));
    int checked=0;
    for(int n=2;n<=5;++n)for(int scale=1;scale<=64;++scale){
        Vec rows(n);
        for(int i=0;i<n;i++)rows[i]=1+(i*17+scale*31)%256;
        auto p=allocate_streams(rows,114);
        for(int b:{1,2,4})for(int v:{49152,51864,58101,151936}){
            Capacity c{114,8,104,b,v,52428800};
            auto y=assign(p,c);
            assert(assign(p,c)==y && int(y.size())==n-1);
            assert(std::accumulate(y.begin(),y.end(),0)<=budget(c,n-1)*8);
            for(int i=1;i<n;i++){
                assert(y[i-1]>=8 && y[i-1]%8==0);
                assert((y[i-1]-8)*b<p.peak[i]);
                assert(p.lane[i]==p.lane[i+n]);
            }
            ++checked;
        }
    }
    std::cout<<checked<<" allocations verified\n";
}
