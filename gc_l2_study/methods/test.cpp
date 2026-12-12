#include "policy.hpp"
#include <cassert>
#include <iostream>
using namespace cacheplan;
int main(){
    V rows{128,64,64};
    auto a=choose(rows,114,8,2,402056,52428800);
    assert(a.size()==10);
    assert(a.at("proposed").sm==V({82,32}));
    assert(a.at("proposed").lane==V({1,0,0}));
    assert(a.at("proposed").waves==2);
    assert(a.at("proposed").peak==51463168);
    assert(a.at("proposed").score==2);
    assert(a.at("equal").sm==V({40,40,34}));
    assert(a.at("cpa").sm==V({56,32,26}));
    assert(a.at("heft").sm==V({58,56}));
    auto b=choose({255,1},114,8,3,402056,52428800);
    assert(b.at("proposed").waves==2&&b.at("bounded").waves==3&&b.at("waves").waves==1);
    for(int k=2;k<=5;k++){
        V r(k,256/k);r.front()+=256%k;
        for(int occ:{1,2,3}){
            auto s=choose(r,114,8,occ,402056,52428800);
            for(auto &[name,p]:s){
                assert(p.sm.size()>=2 && p.sm.size()<=r.size());
                assert(p.peak>=p.wave_peak && p.waves>0);
                assert(p.score+1e-6>=s.at("proposed").score);
                assert(std::accumulate(p.sm.begin(),p.sm.end(),0)<=114);
                assert(std::set<int>(p.lane.begin(),p.lane.end()).size()==p.sm.size());
            }
        }
    }
    std::cout<<"PASS\n";
}
