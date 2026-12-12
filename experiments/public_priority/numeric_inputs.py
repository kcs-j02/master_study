"""Prepare real SuiteSparse matrices and one native DIV2K image."""
from pathlib import Path
import sys
import csv
import tarfile
import io
import zipfile
import numpy as np
from PIL import Image
from prepare import write

SOURCES = {'thermal2':(1228045,8580313), 'tmt_sym':(726713,5080961),
           'G3_circuit':(1585478,7660826), 'parabolic_fem':(525825,3674625)}
CASES = [*SOURCES, 'DIV2K']
GENERAL = {'atmosmodd':(1270432,8814880),'ASIC_680k':(682862,2638997)}


def matrix(root,name):
    general=name in GENERAL
    n,m=(GENERAL if general else SOURCES)[name]
    with tarfile.open(root/(name+'.tar.gz'),mode='r|gz') as tar:
        rhs=None
        for obj in tar:
            if obj.name not in [f'{name}/{name}.mtx', f'{name}/{name}_b.mtx']:
                continue
            f=tar.extractfile(obj)
            magic=f.readline().strip()
            dims=next(line for line in f if not line.startswith(b'%'))
            if obj.name.endswith('_b.mtx'):
                assert magic==b'%%MatrixMarket matrix array real general'
                nrhs=2 if name=='atmosmodd' else 1
                assert list(map(int,dims.split()))==[n,nrhs]
                # Matrix Market array format stores columns consecutively.
                rhs=np.loadtxt(f,dtype=np.float32).reshape(nrhs,n)[0]
            else:
                assert magic==b'%%MatrixMarket matrix coordinate real '+(b'general' if general else b'symmetric')
                rows,cols,stored=map(int,dims.split())
                assert rows==cols==n
                i,j,v=np.loadtxt(f,unpack=True)
                assert len(i)==stored
    assert (rhs is not None)==(name in ('thermal2','parabolic_fem','atmosmodd'))
    i=i.astype(np.int32)-1
    j=j.astype(np.int32)-1
    if general:
        keep=v!=0
        r,c,w=i[keep],j[keep],v[keep].astype(np.float32)
    else:
        off=i!=j
        r=np.concatenate((i,j[off]))
        c=np.concatenate((j,i[off]))
        w=np.concatenate((v,v[off])).astype(np.float32)
    assert len(w)==m and 0<=r.min() and r.max()<n and np.all(np.isfinite(w))
    order=np.lexsort((c,r))
    ptr=np.empty(n+1,dtype=np.int32)
    ptr[0]=0
    ptr[1:]=np.bincount(r,minlength=n).cumsum()
    # An identical reproducible initial-iterate rule for all four matrices.
    x=np.random.default_rng(604).uniform(-1,1,n).astype(np.float32)
    target=rhs if rhs is not None else np.ones(n,dtype=np.float32)
    assert len(target)==n
    arrays=[ptr,c[order],w[order],x,target]
    if general:
        tr=np.lexsort((r,c))
        tptr=np.empty_like(ptr)
        tptr[0]=0
        tptr[1:]=np.bincount(c,minlength=n).cumsum()
        arrays.extend([tptr,r[tr],w[tr]])
    write(root/(name+'-0.bin'),[n,m,int(general),0],arrays)
    # FP64 checks use coordinate entries rather than the sorted CSR.
    def product(vec):
        return np.bincount(r,weights=w.astype(np.float64)*vec[c],minlength=n)
    residual=product(x)-target
    ref=np.bincount(c,weights=w.astype(np.float64)*residual[r],minlength=n)
    ref.tofile(root/(name+'.ref'))
    return [name,n,m,'provided' if rhs is not None else 'ones',m*8/1e6]


def image(root):
    with zipfile.ZipFile(root/'div2k.zip') as archive:
        im=np.array(Image.open(io.BytesIO(archive.read('DIV2K_valid_HR/0801.png'))).convert('RGB'))
    x=np.ascontiguousarray(im.transpose(2,0,1),dtype=np.float32)/255
    k,h,w=x.shape
    write(root/'DIV2K-0.bin',[w,h,k,1],[x])
    windows=np.lib.stride_tricks.sliding_window_view(x,(3,3),axis=(1,2))
    np.var(windows,axis=(-2,-1),dtype=np.float64).tofile(root/'DIV2K.ref')
    return ['DIV2K',w,h,'RGB',x.nbytes/1e6]


if __name__=='__main__':
    root=Path(sys.argv[1])
    writer=csv.writer(sys.stdout)
    writer.writerow(['name','rows_or_width','nnz_or_height','rhs_or_channels','entries_or_pixels_MB'])
    for name in (GENERAL if '--general' in sys.argv else SOURCES):
        writer.writerow(matrix(root,name))
        sys.stdout.flush()
    if '--general' not in sys.argv:
        writer.writerow(image(root))
