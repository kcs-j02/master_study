#include "policy.hpp"
#include <cassert>
#include <iostream>
using namespace persistent;
int main(){
    Capacity wh{114,8,104,2,51864,52428800};
    auto b=allocate_streams({192,64},114);
    auto d=select_wave(b,wh);
    assert(d.physical.lane==Vec({1,0,1,0}) && d.sm==Vec{48} && d.waves==2);
    assert(select_wave(allocate_streams({128,128},114),wh).rule=="retain");
    assert(select_wave(b,{114,8,104,2,151936,52428800}).rule=="capacity");
    auto middle=select_wave(allocate_streams({160,24,72},114),wh);
    assert(middle.physical.lane==Vec({1,0,2,1,0,2}) && middle.sm==Vec({40,24}));
    auto limited=select_wave(allocate_streams({160,80,16},114),{114,8,16,2,51864,52428800});
    assert(limited.waves==10 && limited.sm==Vec({8,8}));
    int count=0;
    for(int n=2;n<=5;n++)for(int t=1;t<=64;t++){
        Vec rows(n);
        for(int i=0;i<n;i++)rows[i]=1+(i*17+t*31)%256;
        auto p=allocate_streams(rows,114);
        for(int a:{1,2,4})for(int v:{49152,51864,58101,151936}){
            Capacity c{114,8,104,a,v,52428800};
            auto x=select_wave(p,c);
            assert(select_wave(p,c).sm==x.sm && x.physical.order==p.order);
            assert(int(x.sm.size())==n-1 && std::accumulate(x.sm.begin(),x.sm.end(),0)<=c.aligned);
            assert(x.physical.lane[x.shared]==0);
            for(int i=0;i<n;i++){
                int j=x.physical.lane[i];
                assert(x.physical.lane[i+n]==j && x.physical.peak[j]==rows[i]);
                if(j==0)continue;
                int m=x.sm[j-1];
                assert(m>=8 && m%8==0);
                if(x.rule=="wave")assert(m*a*x.waves>=rows[i] && (m-8)*a*x.waves<rows[i]);
            }
            count++;
        }
    }
    std::cout<<count<<" allocations verified\n";
}
