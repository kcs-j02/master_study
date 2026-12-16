#pragma once
#include "bench.cuh"
namespace persistent {
// Reuse the app's task list and the exact same Session implementation.
// Measure the whole lifetime in one host interval, including destruction.
inline void lifetime(std::string job,const Vec &rows,int active,int vocab,
                     const std::vector<Task>& tasks){
    const auto c=capacity(active,vocab);
    const auto p=allocate_streams(rows,c.total);
    const auto d=select_wave(p,c);
    const auto old=assign(p,c);
    const Vec sm[]={{},old,d.sm};
    const char* name[]={"off","old","new"};
    Vec ids={0,1};
    if(d.physical.lane!=p.lane || d.sm!=old)ids.push_back(2);
    std::mt19937 gen(10649);
    std::cout<<std::setprecision(10);
    for(int repeat:{1,100}){
        int count=repeat==1?21:7;
        for(int r=-1;r<count;++r){
            std::shuffle(ids.begin(),ids.end(),gen);
            for(int i:ids){
                auto start=Clock::now();
                {
                    Session s(i==2?d.physical:p,sm[i]);
                    for(int t=0;t<repeat;t++)s.run(tasks);
                }
                double us=elapsed(start,Clock::now())/repeat;
                if(r>=0)std::cout<<job<<','<<name[i]<<','<<repeat<<','<<r<<','<<us<<'\n';
            }
        }
    }
}
}
