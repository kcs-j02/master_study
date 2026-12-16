"""Extract pinned CUDA functions verbatim. Runtime type shims live in app.cu."""
from pathlib import Path
import sys
root=Path(sys.argv[1])
with (root/'kernels.cuh').open('w') as out:
    def emit(file,*pairs):
        lines=(root/file).read_text().splitlines()
        for a,b in pairs:
            print('#line',a,'"'+file+'"',file=out)
            print(*lines[a-1:b],sep='\n',file=out)
    emit('marian/src/tensors/gpu/tensor_operators.cu',(841,927))
    print('namespace ctranslate2 {namespace cuda {using index_t=unsigned int; constexpr int max_threads=1024;',file=out)
    emit('ct/src/cuda/helpers.h',(399,519))
    emit('ct/src/ops/softmax_gpu.cu',(46,237))
    gg='llama/ggml/src/ggml-cuda/'
    emit(gg+'common.cuh',(458,461),(528,565),(577,580),(630,637),(713,792),(1160,1170))
    emit(gg+'softmax.cu',(15,143))
