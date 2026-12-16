#include "policy.hpp"
#include <cassert>
#include <iostream>

int main(){
    using shared_gc::width;
    assert(width(114,8)==56);
    int count=0;
    for(int unit:{1,2,4,8,16})for(int n=0;n<=256;++n){
        if(n<2*unit){
            try{width(n,unit);assert(false);}
            catch(const std::invalid_argument&){}
        }else{
            int sm=width(n,unit);
            assert(sm>=unit && sm%unit==0 && 2*sm<=n && 2*(sm+unit)>n);
        }
        ++count;
    }
    for(int invalid:{0,-1}){
        try{width(114,invalid);assert(false);}
        catch(const std::invalid_argument&){}
    }
    std::cout<<count+2<<" cases checked\n";
}
