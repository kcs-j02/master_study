#pragma once
#include "../paired/schedule.hpp"

namespace persistent {
struct Decision {
    Placement physical;
    Vec sm;
    int shared, waves;
    std::string rule;
};

// One block per row. The wave count is a lower bound, not a prediction of
// achieved occupancy. Stream zero overlaps the GC resources.
inline Decision select_wave(const Placement &p,const Capacity &c){
    int k=int(p.peak.size())-1;
    budget(c,k,false); // validate alignment and available groups
    if(*std::min_element(p.peak.begin(),p.peak.end())<=0)
        throw std::invalid_argument("empty lane");
    auto ceildiv=[](int64_t a,int64_t b){return int(1+(a-1)/b);};
    auto total=std::accumulate(p.peak.begin(),p.peak.end(),int64_t{0});
    int w=ceildiv(total,int64_t(c.total)*c.active);
    int small=0;
    for(int i=1;i<=k;++i)if(p.peak[i]<=p.peak[small])small=i;
    // Do not squeeze a multi-wave launch if even its mean input alone
    // exceeds the whole cache. Distribute groups by rows per assigned SM.
    if(w>1 && 4LL*c.vocab*ceildiv(total,w)>c.l2)
        return {p,assign(p,c,false),0,w,"capacity"};
    if(c.active==1 || int64_t(p.peak[small])*w>p.peak[0])
        return {p,assign(p,c),0,w,"retain"};

    // Preserve logical chains, their relative order and submission order.
    // The smallest chain uses the ordinary stream. The others get the
    // minimum aligned width for w waves. Rounding can require more waves.
    Placement q=p;
    std::rotate(q.peak.begin(),q.peak.begin()+small,q.peak.begin()+small+1);
    for(int &i:q.lane)i=i==small?0:(i<small?i+1:i);
    Vec sm(k);
    for(;;++w){
        for(int j=0;j<k;++j)
            sm[j]=c.unit*ceildiv(q.peak[j+1],int64_t(w)*c.active*c.unit);
        if(std::accumulate(sm.begin(),sm.end(),0)<=c.aligned)
            return {q,sm,small,w,"wave"};
    }
}
}
