#pragma once
#include "policy.hpp"
namespace stage {
// Nimble Algorithm 1. Find a maximum matching with shortest augmenting paths.
// Bidirectional edges below are matching links in the bipartite graph.
inline Schedule nimble(const Structure& d){
    int n=d.pred.size();
    Graph succ(n);
    std::vector<V> reach(n,V(n));
    for(int i=n-1;i>=0;i--){
        for(int v:d.child[i]){
            if(reach[i][v])continue;
            succ[i].push_back(v);
            reach[i][v]=1;
            for(int j=v+1;j<n;j++)reach[i][j]|=reach[v][j];
        }
    }
    V left(n,-1),right(n,-1);
    for(;;){
        V queue,via(n,-1);int end=-1;
        for(int u=0;u<n;u++)if(left[u]<0)queue.push_back(u);
        for(size_t i=0;i<queue.size()&&end<0;i++){
            int u=queue[i];
            for(int v:succ[u])if(left[u]!=v&&via[v]<0){
                via[v]=u;
                if(right[v]<0){end=v;break;}
                queue.push_back(right[v]);
            }
        }
        if(end<0)break;
        while(end>=0){
            int u=via[end],old=left[u];
            right[end]=u;left[u]=end;end=old;
        }
    }
    // Minimum path cover may use more than 5 paths. Fold whole paths
    // onto the same number of physical lanes available to other methods.
    V lane(n);Schedule z;int next=0;
    for(int v=0;v<n;v++){
        lane[v]=right[v]<0?next++%d.width:lane[right[v]];
        z.push_back({v,lane[v],d.depth[v]});
    }
    return z;
}
}
