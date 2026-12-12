#pragma once
#include <algorithm>
#include <cstdint>
#include <limits>
#include <stdexcept>
#include <vector>

namespace sharing {
// Device addresses live only while the workload's buffers are allocated.
// Record read-only byte intervals. Writes never create reuse scores.
struct Range { std::uintptr_t start, end; };
using Reads = std::vector<Range>;

template<typename T> Range read(const T* data, std::size_t count) {
  auto start=reinterpret_cast<std::uintptr_t>(data);
  if (!data || count > (std::numeric_limits<std::uintptr_t>::max()-start)/sizeof(T))
    throw std::invalid_argument("invalid read interval");
  return {start,start+count*sizeof(T)};
}

inline Reads normalize(Reads v) {
  std::sort(v.begin(),v.end(),[](Range x,Range y){return x.start<y.start;});
  Reads unique;
  for(auto r:v) {
    if(r.start>r.end) throw std::invalid_argument("reversed range");
    if(unique.empty() || unique.back().end < r.start) unique.push_back(r);
    else unique.back().end=std::max(unique.back().end,r.end);
  }
  return unique;
}

inline std::size_t overlap(const Reads& left,const Reads& right) {
  auto x=normalize(left),y=normalize(right);
  std::size_t i=0,j=0,bytes=0;
  while(i<x.size() && j<y.size()){
    auto begin=std::max(x[i].start,y[j].start),end=std::min(x[i].end,y[j].end);
    if(begin<end) bytes+=end-begin;
    if(x[i].end<y[j].end) ++i; else ++j;
  }
  return bytes;
}

struct Choice {
  std::size_t ab,bc;
  // For the tested A->C->D and B->D motif, B is the GC branch.
  // On a positive tie prefer the initially ready pair over waiting for C.
  bool b_first() const {return ab>0 && ab>=bc;}
};
inline Choice select(const Reads& a,const Reads& b,const Reads& c) {
  return {overlap(a,b),overlap(b,c)};
}
}
