#include "policy.hpp"
#include <cassert>
#include <iostream>

int main(){
    using namespace sm_select;
    int count=0;
    for(int n=2;n<=5;++n)for(int d=1;d<=8;++d){
        std::vector<Vec> pred(n*d);
        for(int i=n;i<n*d;++i)pred[i]={i-n};
        assert(chain_depth(pred)==d);
        for(int unit:{2,4,8})for(int total:{48,80,108,114,132}){
            auto p=dag_share::choose(pred,total,unit);
            for(auto& m:methods){
                auto s=allocate(m,p,total,unit,d);
                assert(allocate(m,p,total,unit,d)==s);
                if(m=="off"){assert(s.empty());continue;}
                assert(s.size()==(m=="split"||m=="fair"?n-1:1));
                assert(std::accumulate(s.begin(),s.end(),0)<total);
                for(int width:s)assert(width>=unit && width%unit==0);
                if(m=="merge")assert(s.front()==std::accumulate(p.sm.begin(),p.sm.end(),0));
                if(m=="half")assert(s.front()==shared_gc::width(total,unit));
                ++count;
            }
        }
    }
    std::cout<<count<<" allocation checks passed\n";
}
