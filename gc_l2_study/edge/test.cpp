#include "scheduler.hpp"
#include <cassert>
#include <iostream>
using namespace dag;
int main() {
    for (int mask=0;mask<1024;mask++) {
        Graph g(5);
        int i=0;
        for (int v=0;v<5;v++) for (int u=0;u<v;u++)
            if (mask&(1<<i++)) g[v].push_back(u);
        for (int width:{1,2,3}) for (bool edge:{false,true}) {
            auto plan=schedule(g,width,edge);
            std::vector<int> slots(5,-1), last(width,-1);
            assert(plan.size()==5);
            for (auto [v,s,t]:plan) {
                assert(s>=0 && s<width && slots.at(v)==-1 && last[s]<t);
                for (int u:g[v]) assert(slots[u]>=0 && slots[u]<t);
                slots[v]=last[s]=t;
            }
        }
    }
    Graph g={{},{},{},{},{0},{1},{2},{3}};
    auto a=schedule(g,2,false), b=schedule(g,2,true);
    assert(a[2].task==2 && b[2].task==4 && b[2].stream==b[0].stream);
    assert(schedule({{1},{}},2,true)[0].task==1);
    for (auto bad:{Graph{{1},{0}},Graph{{2}}}) {
        try { schedule(bad,2,true); assert(false); } catch(const std::invalid_argument&) {}
    }
    std::cout<<"1024 DAGs x 3 widths x 2 policies and targeted checks passed\n";
}
