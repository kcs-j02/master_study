"""Independent CPU math checks for the first input of each public dataset."""
import sys
from pathlib import Path
import numpy as np
root=Path(sys.argv[1])

def check(app,expected):
    actual=np.fromfile(root/f'{app}-0.out',dtype='<f4').reshape(expected.shape)
    diff=np.abs(actual.astype(np.float64)-expected)
    np.testing.assert_allclose(actual,expected,rtol=3e-5,atol=2e-6)
    print(app,actual.size,'max_abs_error',float(diff.max()),'max_relative_to_peak',float(diff.max()/np.abs(expected).max()))

with (root/'movie-0.bin').open('rb') as f:
    n,m,k,h=np.fromfile(f,dtype='<i4',count=4)
    table=np.fromfile(f,dtype='<f4',count=m*k).reshape(m,k)
    pos,neg=np.fromfile(f,dtype='<i4').reshape(2,n,h)
    def avg(ids):
        return np.vstack([table[j].mean(axis=1,dtype=np.float64) for j in np.split(ids,32)])
    check('movie',2*avg(pos)-avg(neg))
with (root/'graph-0.bin').open('rb') as f:
    n,m,_,_=np.fromfile(f,dtype='<i4',count=4)
    p,q,r,t=[np.fromfile(f,dtype='<i4',count=count) for count in [n+1,m,n+1,m]]
    x,y=np.fromfile(f,dtype='<f4').reshape(2,n)
    def spmv(offsets,cols,val):
        return np.bincount(np.repeat(np.arange(n),np.diff(offsets)),weights=val[cols],minlength=n)
    check('graph',spmv(p,q,spmv(r,t,x))+spmv(p,q,y))
with (root/'image-0.bin').open('rb') as f:
    w,h,_,_=np.fromfile(f,dtype='<i4',count=4)
    x=np.fromfile(f,dtype='<f4').reshape(h,w)
    g=np.exp(-np.arange(-8,9)**2/8.)
    g/=g.sum()
    def conv(a):
        return np.apply_along_axis(lambda row:np.convolve(row,g,mode='same'),1,a)
    check('image',2*x-conv(conv(x).T).T)
