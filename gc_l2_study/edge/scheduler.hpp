#pragma once
#include <algorithm>
#include <stdexcept>
#include <tuple>
#include <vector>

namespace dag {
using Graph = std::vector<std::vector<int>>;  // incoming task IDs per vertex
struct Step { int task, stream, slot; };
using Schedule = std::vector<Step>;

// Each vertex costs one logical slot. Slots set the enqueue order only.
// No kernel features, timing, buffer metadata, or hardware counters are inputs.
inline Schedule schedule(const Graph &parents, int width, bool prefer_edge) {
    const int n=parents.size();
    if (width<1) throw std::invalid_argument("invalid stream count");
    Graph children(n);
    std::vector<int> remaining(n), height(n,1), ready;
    for (int v=0; v<n; ++v) {
        remaining[v]=parents[v].size();
        if (!remaining[v]) ready.push_back(v);
        for (int u:parents[v]) {
            if (u<0 || u>=n) throw std::invalid_argument("unknown predecessor");
            children[u].push_back(v);
        }
    }
    // Reverse Kahn traversal for remaining path length, independent of task IDs.
    std::vector<int> degree(n), leaves;
    for (int u=0; u<n; ++u) {
        degree[u]=children[u].size();
        if (!degree[u]) leaves.push_back(u);
    }
    for (size_t i=0; i<leaves.size(); ++i) {
        int v=leaves[i];
        for (int u:parents[v]) {
            height[u]=std::max(height[u],1+height[v]);
            if (--degree[u]==0) leaves.push_back(u);
        }
    }
    if (int(leaves.size())!=n) throw std::invalid_argument("cycle");
    Schedule order;
    std::vector<int> last(width,-1);
    for (int slot=0; !ready.empty(); ++slot) {
        const size_t first=order.size();
        std::vector<int> next(width,-1);
        for (int k=0; k<width && !ready.empty(); ++k) {
            // Prefer an edge from the same stream's immediately preceding slot.
            // Remaining path length, task ID and stream ID resolve ties.
            std::tuple<int,int,int,int> best{-1,0,0,0};
            int stream=-1;
            size_t index=0;
            for (size_t i=0; i<ready.size(); ++i) {
                int v=ready[i];
                for (int s=0; s<width; ++s) if (next[s]<0) {
                    const auto &p=parents[v];
                    bool adjacent=prefer_edge && last[s]>=0 &&
                        std::find(p.begin(),p.end(),last[s])!=p.end();
                    auto key=std::make_tuple(int(adjacent),height[v],-v,-s);
                    if (key>best) { best=key; stream=s; index=i; }
                }
            }
            next[stream]=ready[index];
            order.push_back({ready[index],stream,slot});
            ready[index]=ready.back();
            ready.pop_back();
        }
        for (size_t i=first; i<order.size(); ++i)
            for (int v:children[order[i].task])
                if (--remaining[v]==0) ready.push_back(v);
        last.swap(next);
    }
    return order;
}
} // namespace dag
