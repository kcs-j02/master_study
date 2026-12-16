#pragma once
#include "../../../existing_method/task_graph_construction.hpp"
#include "../../../existing_method/task_assignment.hpp"
#include "../shared_gc/policy.hpp"
#include <algorithm>
#include <numeric>
namespace static_pair {
using V=std::vector<int>;
struct Decision {
    V base,priority,depth,rank;
    int main,width;
};
// Only precedence edges and device attributes enter the planner.
inline Decision choose(const std::vector<V>& pred,int total,int unit){
    int n=pred.size();
    if(!n)throw std::invalid_argument("empty DAG");
    std::vector<TaskSpec> tasks(n);
    for(int i=0;i<n;++i){
        for(int a:pred[i])if(a<0||a>=i)throw std::invalid_argument("need topological IDs");
        tasks[i].id=i;
        tasks[i].preds=pred[i];
    }
    auto g=task_DFG_construction(tasks);
    int k=decide_stream_count(task_levelization(g),5);
    auto schedule=simulate_stream_assignment(tasks,V(k,total),total);
    V lane(n),depth(n,1),rank(k);
    for(int t=n-1;t>=0;--t){
        lane[t]=schedule.task_stream.at(t);
        for(int a:pred[t])depth[a]=std::max(depth[a],depth[t]+1);
        rank[lane[t]]=std::max(rank[lane[t]],depth[t]);
    }
    int main=std::max_element(rank.begin(),rank.end())-rank.begin();
    V priority=lane;
    for(int &l:priority)if(l==0)l=main;else if(l==main)l=0;
    return {lane,priority,depth,rank,main,k>1?shared_gc::width(total,unit):0};
}
}
