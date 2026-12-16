#include "policy.hpp"
#include <cassert>
#include <iostream>
int main(){
    using namespace static_pair;
    int count=0;
    for(int n=2;n<=5;n++)for(int d=1;d<=7;d++)for(int h=0;h<n;h++){
        std::vector<V> parents(n*d);
        for(int i=n;i<n*d;i++)parents[i]={i-n};
        auto t=choose(parents,114,8);
        assert(t.base==t.priority && t.main==0 && t.width==56 && t.rank==V(n,d));
        parents.push_back({(d-1)*n+h});
        auto p=choose(parents,114,8);
        assert(p.main==h && p.rank[h]==d+1 && p.priority[h]==0 && p.width==56);
        for(int i=0;i<(int)parents.size();i++){
            for(int a:parents[i])assert(p.depth[a]>p.depth[i]);
            for(int j=0;j<i;j++)assert((p.base[i]==p.base[j])==(p.priority[i]==p.priority[j]));
        }
        ++count;
    }
    auto image=choose({{},{},{},{0},{1},{4},{4},{5,6},{2},{7,8},{3,9}},114,8);
    assert(image.rank==V({3,6,4}) && image.main==1 && image.priority[1]==0);
    auto ml=choose({{},{},{0},{1},{3},{2},{4},{6},{5},{7,8}},114,8);
    assert(ml.rank==V({5,6}) && ml.main==1 && ml.width==56);
    auto narrow=choose({{},{0}},114,8);assert(narrow.width==0);
    bool failed=false;
    try{choose({{1},{0}},114,8);}catch(const std::invalid_argument&){failed=true;}
    assert(failed);
    std::cout<<count<<" depth/tie tests, image, ML, serial, invalid DAG passed\n";
}
