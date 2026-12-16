#include "policy.hpp"
#include <cassert>
#include <iostream>

using dag_share::choose;
using dag_share::Vec;
using Preds=std::vector<Vec>;

Preds chains(Vec lengths){
    Preds deps(lengths.size());
    for(int j=0;j<int(lengths.size());++j){
        int last=j;
        for(int i=1;i<lengths[j];++i){
            deps.push_back({last});
            last=int(deps.size())-1;
        }
    }
    return deps;
}

int main(){
    assert(choose(chains({2,2}),114,8).sm==Vec{56});
    assert(choose(chains({2,2,2}),114,8).sm==Vec({40,40}));
    assert(choose(chains({2,2,2,2}),114,8).sm==Vec({32,32,24}));
    assert(choose(chains({2,2,2,2,2}),114,8).sm==Vec({24,24,24,24}));
    auto d=choose(chains({1,4,3,2}),114,8,true);
    assert(d.shared==0 && d.physical.lane[1]==1 && d.physical.lane[2]==2);
    int count=0;
    for(int n=2;n<=5;++n)for(int seed=0;seed<64;++seed){
        Vec lengths(n);
        for(int j=0;j<n;++j)lengths[j]=1+(seed*17+j*seed*5)%11;
        auto deps=chains(lengths);
        for(int unit:{4,8})for(int total:{40,72,80,108,114,132}){
            auto x=choose(deps,total,unit,true);
            auto selected=choose(deps,total,unit);
            assert(selected.physical.lane==x.logical.lane && selected.shared==0);
            assert(selected.sm==x.sm && selected.physical.order==x.logical.order);
            assert(x.physical.order==x.logical.order && x.sm.size()==size_t(n-1));
            assert(x.sm==choose(deps,total,unit).sm);
            assert(std::accumulate(x.sm.begin(),x.sm.end(),0)<=total-unit);
            assert(x.sm.front()-x.sm.back()<=unit);
            for(int sm:x.sm)assert(sm%unit==0 && sm>=unit);
            for(int i=0;i<int(deps.size());++i){
                for(int p:deps[i])assert(x.physical.lane[p]==x.physical.lane[i]);
                assert(x.physical.order[i]==i);
            }
            assert(x.physical.lane[x.shared]==0);
            assert(lengths[x.shared]==*std::min_element(lengths.begin(),lengths.end()));
            count++;
        }
    }
    for(auto bad:std::vector<Preds>{{},{{}},{{},{},{0,1}},{{1},{}},{{-1},{}}}){
        try{choose(bad,114,8);assert(false);}
        catch(const std::invalid_argument&){}
    }
    std::cout<<count<<" valid DAG/SM combinations and 5 invalid inputs checked\n";
}
