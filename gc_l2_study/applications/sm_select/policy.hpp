#pragma once
#include "../dag_share/policy.hpp"
#include "../shared_gc/policy.hpp"
#include <cmath>

namespace sm_select {
using dag_share::Vec;
using dag_share::Plan;
inline const std::vector<std::string> methods={"off","fair","half","merge","split","depth","reserve"};

// Inputs are structural. There is no performance table, shape, occupancy
// estimate or kernel identity in this interface. One width means one GC.
inline Vec allocate(const std::string& method,const Plan& p,int total,int unit,int depth){
    int k=p.sm.size();
    if(k<1||k>4||unit<1||total/unit<k+1||depth<1)
        throw std::invalid_argument("insufficient resources or invalid graph");
    if(method=="off")return {};
    if(method=="fair")return p.sm;
    const int groups=total/unit,half=groups/2;
    if(method=="half")return {shared_gc::width(total,unit)};
    if(method=="merge")return {std::accumulate(p.sm.begin(),p.sm.end(),0)};
    if(method=="split"){
        // Retain a half-device aggregate limit, with separate GCs.
        const int budget=std::max(k,half);
        Vec v(k);
        for(int i=0;i<k;i++)v[i]=(budget/k+int(i<budget%k))*unit;
        return v;
    }
    if(method=="depth"){
        // More independent branches increase the shared budget with
        // diminishing returns. Longer dependency paths reduce it.
        const double width=std::sqrt(double(k));
        return {unit*std::max(1,int(groups*width/(width+depth)))};
    }
    if(method=="reserve"){
        // Reduce the working set by one SM group per pair of workers.
        return {unit*std::max(1,half-k/2)};
    }
    throw std::invalid_argument("unknown allocation rule");
}

inline int chain_depth(const std::vector<Vec>& preds){
    Vec depth(preds.size(),1);
    for(int i=0;i<int(preds.size());++i)
        for(int j:preds[i]){
            if(j<0||j>=i)throw std::invalid_argument("expected topological order");
            depth[i]=std::max(depth[i],depth[j]+1);
        }
    if(depth.empty())throw std::invalid_argument("empty graph");
    return *std::max_element(depth.begin(),depth.end());
}
}
