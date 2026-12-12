#include "sharing.hpp"
#include <cassert>
using namespace sharing;
int main(){
  int a[16]{},b[16]{};
  assert(overlap({read(a,10),read(a+3,9)}, {read(a+5,9)})==7*sizeof(int));
  assert(overlap({read(a,2)}, {read(a+2,3)})==0);
  assert(overlap({read(a,16)}, {read(b,16)})==0);
  assert(!select({read(a,3)},{read(b,3)},{read(b,3)}).b_first());
  assert(select({read(a,3)},{read(a,3)},{read(a,3)}).b_first());
  assert(select({read(a,3)},{read(a,3)},{}).b_first());
  assert(!select({},{},{}).b_first());
  assert(!select({read(a,1)},{read(a,3)},{read(a,2)}).b_first());
}
