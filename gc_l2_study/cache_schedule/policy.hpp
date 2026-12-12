#pragma once
// Inputs are public launch dimensions, buffer sizes and device attributes.
namespace cacheplan {
using V=std::vector<int>;
struct Plan {
    V sm,lane;
    int peak=0, waves=0;
    double imbalance=0;
};
inline std::map<std::string,Plan> choose(V rows,int total,int unit,int active,int rowbytes,int capacity){
    int n=rows.size();
    if(n<2||!std::is_sorted(rows.rbegin(),rows.rend()))throw std::invalid_argument("use descending row counts");
    int maxk=std::min(n,5);
    std::map<std::string,Plan> best;
    using Score=std::tuple<double,double,double,V,V>;
    std::map<std::string,Score> scores;
    auto offer=[&](std::string label,Plan p,double a,double b,double c){
        Score s{a,b,c,p.sm,p.lane};
        if(!scores.count(label)||s<scores[label]){scores[label]=s;best[label]=p;}
    };
    for(int k=2;k<=maxk;k++){
        auto full=joint::splits(total,unit,unit,k);
        auto equal=joint::even(full);
        std::set<V> choices=full;
        // Leave at least one group unused if allocating less than the GPU.
        for(int t=k*unit;t<=total-unit;t+=unit)
            for(auto m:joint::splits(t,unit,unit,k))choices.insert(m);
        for(auto sm:choices){
            int used=std::accumulate(sm.begin(),sm.end(),0);
            V lane(n),load(k),peak(k),waves(k);
            std::function<void(int)> dfs=[&](int i){
                if(i<n){
                    for(int j=0;j<k;j++){
                        if(!load[j]&&j&&sm[j]==sm[j-1]&&!load[j-1])continue;
                        int old=peak[j],slots=sm[j]*active,w=(rows[i]+slots-1)/slots;
                        lane[i]=j;load[j]+=rows[i];waves[j]+=w;
                        peak[j]=std::max(old,std::min(rows[i],slots));
                        dfs(i+1);
                        peak[j]=old;load[j]-=rows[i];waves[j]-=w;
                    }
                    return;
                }
                if(*std::min_element(load.begin(),load.end())==0)return;
                int bytes=rowbytes*std::accumulate(peak.begin(),peak.end(),0);
                int rounds=*std::max_element(waves.begin(),waves.end());
                double finish=0;
                for(int j=0;j<k;j++)finish=std::max(finish,double(load[j])/sm[j]);
                Plan p{sm,lane,bytes,rounds,finish};
                // Same information, one objective relaxes the cache constraint.
                offer("waves",p,rounds,finish,-used);
                offer("cache",p,rounds*std::max(1.,double(bytes)/capacity),-double(used),finish);
                if(k==maxk && used==total && std::is_sorted(lane.begin(),lane.end())){
                    if(sm==equal)offer("equal",p,0,0,0);
                    int sum=std::accumulate(load.begin(),load.end(),0);
                    double d=0;
                    for(int j=0;j<k;j++)d+=std::pow(sm[j]-double(load[j])*total/sum,2);
                    offer("prop",p,d,0,0);
                }
            };
            dfs(0);
        }
    }
    return best;
}
}
