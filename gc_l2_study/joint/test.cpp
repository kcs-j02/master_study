#include "joint.hpp"
#include <cassert>
#include <iostream>
using namespace joint;
int main(){
    int count=0;
    for(int k=1;k<=5;k++) {
        for(auto &sm:splits(114,8,8,k)) {
            assert(int(sm.size())==k && std::accumulate(sm.begin(),sm.end(),0)==114);
            assert(std::count_if(sm.begin(),sm.end(),[](int v){return v%8!=0;})==1);
            count++;
        }
    }
    assert(count==194);
    for(int mask=0;mask<1024;mask++) {
        Graph g(5);
        int bit=0;
        for(int v=0;v<5;v++)for(int u=0;u<v;u++)if(mask & (1<<bit++))g[v].push_back(u);
        auto plans=search(g,114,8,8);
        assert(!plans.empty() && plans[0].sm.size()==1);
        for(const auto &c:plans) {
            assert(c.steps.size()==5 && c.sm.size()<=5 && c.gap>=0);
            std::set<int> seen,lanes;
            for(auto step:c.steps) {
                assert(!seen.count(step.task));
                for(int u:g[step.task])assert(seen.count(u));
                assert(step.stream>=0 && step.stream<int(c.sm.size()));
                seen.insert(step.task);
                lanes.insert(step.stream);
            }
            assert(lanes.size()==c.sm.size());
        }
    }
    Graph g(48);
    for(int i=24;i<48;i++)g[i]={i-24};
    Model m(g);
    auto aa=m.make({58,56},1),bb=m.make({90,24},1);
    std::vector<int> a(48),b(48);
    for(auto step:aa.steps)a[step.task]=step.stream;
    for(auto step:bb.steps)b[step.task]=step.stream;
    assert(a!=b);
    assert(search({{},{0},{1}},114,8,8).size()==1);
    std::cout<<"1024 DAGs; 194 configurations; topology, maximum width and split-sensitive allocation passed\n";
}
