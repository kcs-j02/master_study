"""Verify upstream llm.c functions and the public GPT-2 reference tensors."""
import hashlib,sys,subprocess
from pathlib import Path
root=Path(sys.argv[1])
base='https://raw.githubusercontent.com/karpathy/llm.c/f1e2ace651495b74ae22d45d1723443fd00ecd3a/dev/cuda/'
data='https://huggingface.co/datasets/karpathy/llmc-starter-pack/resolve/main/gpt2_124M_debug_state.bin?download=true'
for name,sha in [
 ('softmax_forward.cu','5bc29aae3b655fbccdb40a9dc3a071e64f9b9f53e2c98d0fb0c82e346990013e'),
 ('crossentropy_forward.cu','bd2f6db35e07170173faa00b76d543709dcc9eca90b30c978bb98b242dfe4867'),
 ('common.h','cf73117df76f26ce18ba03a5c67c4de96478fb627c0467675c316ad9b05bcfed'),
 ('debug.bin','a80c4448eed47c561314a2189e62c49b2c7477c265fc2f15c8470d18401693d9')]:
    path=root/name
    if not path.exists():
        subprocess.run(['curl','-fLsS','--retry','2','-o',path,data if name=='debug.bin' else base+name],check=True)
    with path.open('rb') as f:
        h=hashlib.sha256()
        for b in iter(lambda:f.read(2**20),b''): h.update(b)
        if h.hexdigest()!=sha:raise ValueError(name)
with (root/'llm_kernels.cuh').open('w') as f:
    for name,func in [('common.h','warpReduceSum'),('softmax_forward.cu','warpReduceMax'),
                      ('softmax_forward.cu','softmax_forward_kernel4'),
                      ('softmax_forward.cu','softmax_forward_kernel7'),
                      ('crossentropy_forward.cu','crossentropy_forward_kernel1')]:
        src=(root/name).read_text()
        start=src.index(('__device__ float ' if func.startswith('warp') else '__global__ void ')+func+'(')
        f.write(src[start:src.index('\n}',start)+2]+'\n')
