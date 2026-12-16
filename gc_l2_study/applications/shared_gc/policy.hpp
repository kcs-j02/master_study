#pragma once
#include <stdexcept>
namespace shared_gc {
// Divide the whole device into two budgets, one for the regular stream
// in the calculation and one shared by all auxiliary streams. Only the
// auxiliary budget is a hardware limit. No workload measurements.
inline int width(int total,int unit){
    if(unit<=0 || total/unit<2)throw std::invalid_argument("need two SM groups");
    return (total/unit/2)*unit;
}
}
