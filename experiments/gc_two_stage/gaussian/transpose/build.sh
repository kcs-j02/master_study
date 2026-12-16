#!/bin/bash
set -eu
pub=${SAMPLES:-/tmp/edge_public}
bin=${TWO_BIN:-/tmp/gctwo}
dct=$pub/Samples/2_Concepts_and_Techniques/dct8x8
python3 - "$pub" <<'PYGEN'
from pathlib import Path
import sys
s=(Path(sys.argv[1])/'Samples/5_Domain_Specific/recursiveGaussian/recursiveGaussian_kernel.cuh').read_text()
s=s[s.index('__global__ void d_transpose('):s.index('// RGBA version')].rstrip()
assert s.endswith('}')
s=s[:-1].replace('d_transpose(uint *odata','mapped_transpose(unsigned *ids, uint *odata')+r"""
  if(threadIdx.x==0 && threadIdx.y==0){
      unsigned sm;
      asm volatile("mov.u32 %0, %%smid;" : "=r"(sm));
      ids[blockIdx.x + gridDim.x*blockIdx.y]=sm;
  }
}
"""
Path('/tmp/ga_smids.cuh').write_text(s)
PYGEN
sed -e '/^#include "recursiveGaussian_cuda.cu"/a#include "ga_smids.cuh"' -e 's/if (mode=="time")/if (blur)/' -e '/    evaluate(job,mode,tasks,verify,reset);/c\#include "probe.inc"' "$bin/kodak.cu" > /tmp/ga_transpose.cu
nvcc -O3 -std=c++17 -arch=sm_90 -I. -I../.. -I"$pub/Common" -I"$dct" -I"$pub/Samples/2_Concepts_and_Techniques/convolutionSeparable" -I"$pub/Samples/5_Domain_Specific/recursiveGaussian" /tmp/ga_transpose.cu "$dct/BmpUtil.cpp" "$dct/DCT8x8_Gold.cpp" -L/usr/local/cuda/lib64/stubs -lcuda -o /tmp/ga_transpose
