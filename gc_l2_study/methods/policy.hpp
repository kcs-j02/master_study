#pragma once
#include <climits>
#include <map>
#include "../joint/joint.hpp"
namespace cacheplan {
using V=std::vector<int>;
struct Plan {
    V sm,lane;
    int peak=0,waves=0,wave_peak=0;
    double score=0;
};
// Chains are indexed in nonincreasing order of work. Every stream runs
// entire chains in that order. One Softmax block processes one token.
inline std::map<std::string,Plan> choose(V rows,int total,int unit,int active,int rowbytes,int capacity){
    const int n=rows.size(), maxk=std::min(n,5);
    if(n<2||!std::is_sorted(rows.rbegin(),rows.rend())||rows.back()<1||active<=0||capacity<=0)
        throw std::invalid_argument("invalid chains");
    using Key=std::tuple<double,double,double,V,V>;
    std::map<std::string,Plan> best;
    std::map<std::string,Key> keys;
    auto offer=[&](std::string label,const Plan& p,double x,double y,double z){
        Key k{x,y,z,p.sm,p.lane};
        if(!keys.count(label)||k<keys[label]){keys[label]=k;best[label]=p;}
    };
    auto evaluate=[&](V sm,V lane,bool exhaustive,std::string label=""){
        int k=sm.size(), used=std::accumulate(sm.begin(),sm.end(),0);
        V load(k),peak(k),rounds(k),bins;
        double finish=0;
        for(int i=0;i<n;i++){
            int s=lane[i], slots=sm[s]*active;
            load[s]+=rows[i];
            peak[s]=std::max(peak[s],std::min(rows[i],slots));
            for(int left=rows[i];left>0;left-=slots){
                int t=rounds[s]++;
                if(t==int(bins.size()))bins.push_back(0);
                bins[t]+=std::min(left,slots)*rowbytes;
            }
        }
        if(*std::min_element(load.begin(),load.end())==0)return;
        for(int s=0;s<k;s++)finish=std::max(finish,double(load[s])/sm[s]);
        int bytes=rowbytes*std::accumulate(peak.begin(),peak.end(),0);
        int r=bins.size(), mx=*std::max_element(bins.begin(),bins.end());
        // Normalized time per wave + a worst-wave overflow penalty.
        double score=std::max(0,mx-capacity)/double(capacity);
        for(int b:bins)score+=std::max(1.,double(b)/capacity);
        Plan p{sm,lane,bytes,r,mx,score};
        if(!label.empty())offer(label,p,r,finish,-used);
        if(!exhaustive)return;
        offer("waves",p,r,finish,-used);
        offer("peak",p,r*std::max(1.,double(bytes)/capacity),-used,finish);
        if(bytes<=capacity)offer("bounded",p,r,finish,-used);
        offer("proposed",p,score,-used,finish);
        if(used==total)offer("full",p,score,-used,finish);
        if(k==maxk&&std::is_sorted(lane.begin(),lane.end())&&used==total){
            double d=0, sum=std::accumulate(rows.begin(),rows.end(),0);
            for(int j=0;j<k;j++)d+=std::pow(sm[j]-total*load[j]/sum,2);
            offer("prop",p,d,0,0);
        }
    };
    for(int k=2;k<=maxk;k++){
        auto choices=joint::splits(total,unit,unit,k);
        V eq=joint::even(choices);
        // Enumerate canonical partitions including a non-running remainder.
        for(int t=k*unit;t<=total-unit;t+=unit)
            for(auto m:joint::splits(t,unit,unit,k))choices.insert(m);
        for(auto sm:choices){
            // Contracted HEFT: independent nodes, no insertion gaps. The mean
            // duration rank is monotone in rows. Larger rows break rank ties.
            V lane(n),free(k),load(k);
            for(int i=0;i<n;i++){
                int s=0,end=INT_MAX;
                for(int j=0;j<k;j++){
                    int d=active*sm[j],f=free[j]+(rows[i]+d-1)/d;
                    if(f<end||(f==end&&free[j]<free[s])){s=j;end=f;}
                }
                lane[i]=s;free[s]=end;
            }
            evaluate(sm,lane,false,"heft");
            if(sm==eq){
                for(int i=0;i<n;i++){
                    int j=std::min_element(load.begin(),load.end())-load.begin();
                    lane[i]=j;load[j]+=rows[i];
                }
                evaluate(sm,lane,false,"lpt");
                if(k==maxk)evaluate(sm,lane,false,"equal");
            }
            std::fill(load.begin(),load.end(),0);
            std::function<void(int)> dfs=[&](int i){
                if(i==n){evaluate(sm,lane,true);return;}
                for(int j=0;j<k;j++){
                    if(!load[j]&&j&&sm[j]==sm[j-1]&&!load[j-1])continue;
                    lane[i]=j;load[j]+=rows[i];dfs(i+1);load[j]-=rows[i];
                }
            };
            dfs(0);
        }
    }
    // CPA on independent contracted chains. Fixed disjoint groups cannot
    // borrow SMs from one another after launch. Allocate in aligned units.
    if(n>5)throw std::invalid_argument("CPA variant supports up to 5 chains");
    V sm(n,unit),lane(n);std::iota(lane.begin(),lane.end(),0);
    int left=total-n*unit;
    while(true){
        int j=0;double cp=0,area=0;
        for(int i=0;i<n;i++){
            double t=std::max(1.,double(rows[i])/(active*sm[i]));
            area+=sm[i]*t;
            if(t>cp){j=i;cp=t;}
        }
        if(left<unit){sm[j]+=left;break;}
        if(cp<=area/total||cp<=1)break;
        sm[j]+=unit;left-=unit;
    }
    evaluate(sm,lane,false,"cpa");
    return best;
}
}
