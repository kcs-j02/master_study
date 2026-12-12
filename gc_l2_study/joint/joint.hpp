#pragma once
#include "../edge/scheduler.hpp"
#include <array>
#include <cmath>
#include <numeric>
#include <set>
#include <string>
#include <limits>
#include <fstream>
#include <functional>

namespace joint {
using namespace dag;
using Split=std::vector<int>;
constexpr int limit=5;
// Symmetric streams: one canonical order for each split. One group may absorb
// the SM remainder. All other groups use multiples of the device alignment.
inline std::set<Split> splits(int total,int quantum,int minimum,int k) {
    if(k<1||k>limit||quantum<1||minimum<1) throw std::invalid_argument("invalid width or alignment");
    std::set<Split> all;
    Split current;
    std::function<void(int,int)> rec=[&](int left,int cap){
        int count=k-int(current.size());
        if(count==1) {
            if(left>cap||left*quantum<minimum)return;
            current.push_back(left*quantum);
            for(int i=0;i<k;i++) {
                auto a=current;
                a[i]+=total%quantum;
                std::sort(a.rbegin(),a.rend());
                all.insert(a);
            }
            current.pop_back();return;
        }
        for(int i=std::min(cap,left);i*count>=left && i*quantum>=minimum;--i) {
            current.push_back(i*quantum);rec(left-i,i);current.pop_back();
        }
    };
    rec(total/quantum,total/quantum);
    return all;
}
inline Split even(const std::set<Split>& a) {
    if(a.empty()) throw std::invalid_argument("unsupported stream count");
    auto norm=[](const Split& v){return std::inner_product(v.begin(),v.end(),v.begin(),0);};
    return *std::min_element(a.begin(),a.end(),[&](auto &x,auto &y){return norm(x)<norm(y);});
}
inline std::string format(const Split &m) {
    std::string s;
    for(auto x:m) s+=(s.empty()?"":"/")+std::to_string(x);
    return s;
}
struct Candidate {
    Split sm;
    Schedule steps;
    std::string rule;
    double end=0,gap=0,score=std::numeric_limits<double>::infinity();
    int adjacent=0,cross=0;
};
struct Model {
    Graph pred,succ;
    std::vector<int> height;
    int edges=0;
    explicit Model(const Graph &g):pred(g),succ(g.size()),height(g.size(),1) {
        if(g.empty())throw std::invalid_argument("empty graph");
        auto topo=schedule(g,1,false); // validates IDs and cycles
        for(int v=0;v<int(g.size());v++)
            for(int u:g[v]) {succ[u].push_back(v);edges++;}
        for(auto it=topo.rbegin();it!=topo.rend();++it)
            for(int u:g[it->task])height[u]=std::max(height[u],height[it->task]+1);
    }
    // All tasks have unit work. A square-root speedup models diminishing returns.
    // Predicted times are dimensionless; no GPU timing or input sizes are read.
    Candidate make(const Split &m,int policy,const Schedule &fixed={}) const {
        int n=pred.size(),k=m.size();
        if(k<1||k>limit||*std::min_element(m.begin(),m.end())<=0)throw std::invalid_argument("bad split");
        const double total=std::accumulate(m.begin(),m.end(),0.);
        std::vector<double> duration(k),free(k),finish(n),release(n);
        std::vector<int> last(k,-1),owner(n,-1),count(n),ready;
        Candidate c;
        c.sm=m;c.steps.reserve(n);
        c.rule=policy==0?"earliest":policy==1?"reuse":policy==2?"chain":"fixed";
        for(int s=0;s<k;s++)duration[s]=std::sqrt(total/m[s]);
        for(int v=0;v<n;v++)if(!(count[v]=pred[v].size()))ready.push_back(v);
        for(int t=0;t<n;t++) {
            int v=-1,s=-1,pos=-1;
            if(!fixed.empty()){
                v=fixed.at(t).task;s=fixed.at(t).stream;
                auto it=std::find(ready.begin(),ready.end(),v);
                if(it==ready.end()||s<0||s>=k)throw std::logic_error("invalid fixed plan");
                pos=it-ready.begin();
            } else {
                using Key=std::tuple<double,int,int,int,int>;
                Key best;
                for(int i=0;i<int(ready.size());i++){
                    int u=ready[i];
                    for(int a=0;a<k;a++) {
                        bool link=last[a]>=0 && std::find(pred[u].begin(),pred[u].end(),last[a])!=pred[u].end();
                        double start=std::max(free[a],release[u]);
                        double benefit=policy==2?duration[a]:0.;
                        Key key{start+duration[a]-(link?benefit:0.),-int(link&&policy>0),-height[u],u,a};
                        if(pos<0||key<best){best=key;v=u;s=a;pos=i;}
                    }
                }
            }
            double start=std::max(free[s],release[v]);
            for(int u:pred[v]){
                if(owner[u]<0)throw std::logic_error("invalid predecessor order");
                c.gap+=start-finish[u];
                c.cross+=owner[u]!=s;
                c.adjacent+=last[s]==u;
            }
            owner[v]=s; last[s]=v; finish[v]=free[s]=start+duration[s];
            c.steps.push_back({v,s,t});
            ready[pos]=ready.back();ready.pop_back();
            for(int w:succ[v]){
                release[w]=std::max(release[w],finish[v]);
                if(--count[w]==0)ready.push_back(w);
            }
        }
        c.end=*std::max_element(free.begin(),free.end());
        c.gap/=std::max(1,edges);
        c.score=c.end+c.gap;
        return c;
    }
};
inline bool better(const Candidate &a,const Candidate &b){
    return std::make_tuple(a.score,-a.adjacent,a.cross,a.sm.size())<
           std::make_tuple(b.score,-b.adjacent,b.cross,b.sm.size());
}
inline std::vector<Candidate> search(const Graph&g,int total,int quantum,int minimum,std::ostream *log=nullptr) {
    Model model(g);
    std::vector<Candidate> result;
    if(log)*log<<"width,sm,rule,end,gap,score,adjacent,cross,loads\n";
    for(int k=1;k<=limit;k++) {
        Candidate best;
        for(auto &m:splits(total,quantum,minimum,k))for(int p=0;p<3;p++) {
            auto c=model.make(m,p);
            Split loads(k);
            for(auto a:c.steps)loads[a.stream]++;
            if(*std::min_element(loads.begin(),loads.end())==0)continue;
            if(log)*log<<k<<','<<format(m)<<','<<c.rule<<','<<c.end<<','<<c.gap<<','<<c.score<<','<<c.adjacent<<','<<c.cross<<','<<format(loads)<<'\n';
            if(better(c,best))best=std::move(c);
        }
        if(!best.sm.empty())result.push_back(std::move(best));
    }
    return result;
}
} // namespace joint
