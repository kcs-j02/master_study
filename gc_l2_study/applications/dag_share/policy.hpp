#pragma once
#include "../paired/schedule.hpp"

namespace dag_share {
using persistent::Vec;
using persistent::Placement;
struct Plan {
    Placement logical,physical;
    Vec sm;
    int shared;
};

// Only dependency edges (in submission order), SM count and group size enter.
// Session has no inter-stream waits, so reject graphs requiring them.
inline Plan choose(const std::vector<Vec>& preds,int total,int unit,bool compare=false){
    std::vector<TaskSpec> tasks(preds.size());
    for(int t=0;t<int(preds.size());++t){
        tasks[t].id=t;
        tasks[t].preds=preds[t];
        for(int i:preds[t])if(i<0||i>=t)
            throw std::invalid_argument("expected topological submission order");
    }
    if(tasks.empty())throw std::invalid_argument("empty task list");
    auto graph=task_DFG_construction(tasks);
    auto levels=task_levelization(graph);
    int n=decide_stream_count(levels,5);
    if(n<2 || unit<=0 || total/unit<n)
        throw std::invalid_argument("need parallel tasks and one SM group per stream");
    auto scheduled=simulate_stream_assignment(tasks,Vec(n,total),total);
    Placement p;
    // Session only uses peak.size() for the number of streams.
    p.peak.assign(n,0);
    Vec depth(tasks.size(),1);
    if(compare)for(int t=int(tasks.size())-1;t>=0;--t){
        for(int child:graph.nodes.at(t).succs)depth[t]=std::max(depth[t],1+depth[child]);
    }
    for(int t=0;t<int(tasks.size());++t){
        int lane=scheduled.task_stream.at(t);
        for(int i:preds[t])if(p.lane[i]!=lane)
            throw std::invalid_argument("cross-stream dependency needs an event");
        p.lane.push_back(lane);
        p.order.push_back(t);
        p.peak[lane]=std::max(p.peak[lane],depth[t]);
    }
    if(*std::min_element(p.peak.begin(),p.peak.end())==0)
        throw std::invalid_argument("unused stream");
    // The ordinary stream participates in the arithmetic only. It can
    // still use all SMs. Give extra whole groups to the lowest GC indices.
    int groups=total/unit;
    Vec sm;
    for(int j=0;j<n-1;++j)sm.push_back(unit*(groups/n+int(j<groups%n)));
    if(!compare)return {p,p,sm,0};

    // Additional placement for the experiment only.
    // Prefer protecting longer chains with GC. On ties use submission order.
    Vec rank(n),physical(n);
    std::iota(rank.begin(),rank.end(),0);
    std::stable_sort(rank.begin(),rank.end(),[&](int a,int b){return p.peak[a]>p.peak[b];});
    Placement q=p;
    for(int i=0;i<n;++i){
        int slot=(i+1)%n;
        physical[rank[i]]=slot;
        q.peak[slot]=p.peak[rank[i]];
    }
    for(int &lane:q.lane)lane=physical[lane];
    return {p,q,sm,rank.back()};
}
}
