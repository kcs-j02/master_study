#pragma once
#include "../../../existing_method/task_graph_construction.hpp"
#include "../../../existing_method/task_assignment.hpp"
#include <numeric>
#include <cstdint>
namespace persistent {
using Vec=std::vector<int>;
struct Placement {Vec lane,order,peak;};
struct Capacity {int total,unit,aligned,active,vocab,l2;};

// For this workload a chain is one row-wise operation followed by scoring.
// Use the project's ready-list scheduler without changing its assignments.
inline Placement allocate_streams(const Vec &rows,int total,bool two=false){
    const int n=rows.size();
    if(n<2 || n>5 || *std::min_element(rows.begin(),rows.end())<=0)
        throw std::invalid_argument("expected 2-5 independent nonempty chains");
    std::vector<TaskSpec> tasks(2*n);
    for(int i=0;i<2*n;++i){
        tasks[i].id=i;
        if(i>=n)tasks[i].preds={i-n};
    }
    auto graph=task_DFG_construction(tasks);
    auto levels=task_levelization(graph);
    int k=decide_stream_count(levels,two?2:5);
    auto schedule=simulate_stream_assignment(tasks,Vec(k,total),total);
    Placement p;
    p.peak.assign(k,0);
    for(int i=0;i<2*n;++i){
        // The IDs of the roots precede those of all their children.
        int j=schedule.task_stream.at(i);
        p.lane.push_back(j);p.order.push_back(i);
        if(i<n)p.peak[j]=std::max(p.peak[j],rows[i]);
        else if(j!=p.lane[i-n])throw std::logic_error("chain was split");
    }
    return p;
}

inline int budget(const Capacity &c,int workers,bool limit_l2=true){
    if(c.unit<=0 || c.active<=0 || c.vocab<=0 || c.l2<=0 ||
       workers<1 || c.aligned>c.total || c.aligned/c.unit<workers)
        throw std::invalid_argument("invalid device or insufficient SM groups");
    const int physical=c.aligned/c.unit;
    if(!limit_l2)return physical;
    const int64_t bytes=8LL*c.vocab*c.active*c.unit;
    return std::min(physical,std::max(workers,int(c.l2/bytes)));
}

// One deterministic allocation. No enumeration of plans or benchmark input.
// A worker never receives more groups than are needed for its largest launch.
inline Vec assign(const Placement &p,const Capacity &c,bool limit_l2=true){
    int count=int(p.peak.size())-1;
    int left=budget(c,count,limit_l2)-count;
    Vec sm(count,c.unit);
    while(left>0){
        int best=-1;
        for(int j=0;j<count;++j){
            int rows=p.peak[j+1];
            if(rows<=sm[j]*c.active)continue;
            // Greatest rows per assigned SM first. Ties go to the smaller ID.
            if(best<0 || int64_t(rows)*sm[best]>int64_t(p.peak[best+1])*sm[j])
                best=j;
        }
        if(best<0)break;
        sm[best]+=c.unit;--left;
    }
    return sm;
}
}
