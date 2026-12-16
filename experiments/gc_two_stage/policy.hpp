#pragma once
#include "../../gc_l2_study/edge/scheduler.hpp"
#include "../../gc_l2_study/applications/shared_gc/policy.hpp"
#include "../sharing_priority/sharing.hpp"
#include <string>
#include <set>
#include <map>
#include <numeric>
#include <sstream>
namespace stage {
using namespace dag;
using V=std::vector<int>;
struct Structure {
    Graph pred,child;
    V depth,height;
    int width;
    explicit Structure(const Graph& p):pred(p),child(p.size()),depth(p.size()),height(p.size(),1),width(0){
        V count(p.size());
        for(int i=0;i<int(p.size());i++){
            for(int u:p[i]){
                if(u>=i||u<0)throw std::invalid_argument("need topologically numbered DAG");
                child[u].push_back(i);depth[i]=std::max(depth[i],depth[u]+1);
            }
            width=std::max(width,++count[depth[i]]);
        }
        width=std::min(width,5);
        for(int i=int(p.size())-1;i>=0;i--)for(int u:p[i])height[u]=std::max(height[u],height[i]+1);
    }
    // GrCUDA-style rule used in existing_method: roots cycle, inherit lowest-ID parent.
    Schedule inherit()const{
        V lane(pred.size()); Schedule z; int root=0;
        for(int i=0;i<int(pred.size());i++){
            lane[i]=pred[i].empty()?root++%width:lane[*std::min_element(pred[i].begin(),pred[i].end())];
            z.push_back({i,lane[i],depth[i]});
        }
        return z;
    }
    // Each node costs one slot. Use a calendar with insertion and no edge cost.
    Schedule list(const std::string& name)const{
        int n=pred.size();
        V free(n),slot(n),load(width);std::set<int> ready;
        std::vector<std::set<int>> used(width);
        for(int i=0;i<n;i++)if(!(free[i]=pred[i].size()))ready.insert(i);
        Schedule z;
        while(!ready.empty()){
            auto priority=[&](int i){
                if(name=="scf")return std::make_tuple(-depth[i],0,-i);
                if(name=="rank")return std::make_tuple(height[i],int(child[i].size()),-i);
                return std::make_tuple(height[i],0,-i);
            };
            int u=*std::max_element(ready.begin(),ready.end(),[&](int a,int b){return priority(a)<priority(b);});
            ready.erase(u);
            int start=0;
            for(int p:pred[u])start=std::max(start,slot[p]+1);
            int lane=0,best=n+1;
            for(int s=0;s<width;s++){
                int t=start;while(used[s].count(t))t++;
                if(t<best){lane=s;best=t;}
            }
            if(name=="rank")lane=std::min_element(load.begin(),load.end())-load.begin();
            used[lane].insert(best);slot[u]=best;load[lane]++;
            z.push_back({u,lane,best});
            for(int v:child[u])if(!--free[v])ready.insert(v);
        }
        return z;
    }
    // Only interchange the two independent roots of a fork/join motif.
    Schedule roots(Schedule z,bool swap)const{
        if(swap && z.size()>=2 && pred[z[0].task].empty() && pred[z[1].task].empty()
           && height[z[0].task]>height[z[1].task] && z[0].stream!=z[1].stream)
            std::swap(z[0],z[1]);
        return z;
    }
    Schedule make(const std::string& name,sharing::Choice sharing)const{
        if(name=="serial"){auto z=inherit();for(auto &s:z)s.stream=0;return z;}
        if(name=="parent")return inherit();
        if(name=="hlf"||name=="scf"||name=="rank")return list(name);
        if(name=="hlf_shared")return roots(list("hlf"),sharing.b_first());
        if(name=="aux_first")return roots(list("hlf"),true);
        if(name=="edge"||name=="proposed")
            return roots(schedule(pred,width,true),name=="proposed"&&sharing.b_first());
        throw std::invalid_argument("unknown policy");
    }
    std::string key(const Schedule& z)const{
        V seen(pred.size());std::ostringstream o;
        for(auto s:z){
            if(s.task<0||s.task>=int(pred.size())||seen[s.task]||s.stream<0||s.stream>=width)throw std::logic_error("placement");
            for(int p:pred[s.task])if(!seen[p])throw std::logic_error("dependency order");
            seen[s.task]=1;o<<s.task<<'.'<<s.stream<<'/';
        }
        if(z.size()!=pred.size())throw std::logic_error("incomplete schedule");
        return o.str();
    }
};
}
