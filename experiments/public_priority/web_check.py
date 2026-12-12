"""Check each GPU output directly against FP64 edge-list aggregation, without CSR."""
from pathlib import Path
import gzip
import sys
import numpy as np
from web_inputs import WEB


def validate(root):
    for name,(n,m) in WEB.items():
        archive = 'google.gz' if name=='Google' else f'web-{name}.txt.gz'
        with gzip.open(root/archive) as f:
            edges = np.loadtxt(f, dtype=np.int32)
        assert edges.shape == (m,2)
        keys = np.unique(edges)
        assert len(keys)==n
        src,dst = np.searchsorted(keys,edges).T
        x = np.bincount(src,minlength=n)
        y = np.bincount(dst,minlength=n)
        a = np.bincount(dst,weights=x[src],minlength=n)
        b = np.bincount(src,weights=y[dst],minlength=n)
        c = np.bincount(src,weights=a[dst],minlength=n)
        expected = c+b
        actual = np.fromfile(root/name/'graph-0.out',dtype='<f4')
        np.testing.assert_allclose(actual,expected,rtol=3e-5,atol=2e-6)
        err = np.abs(actual-expected)
        print(name,actual.size,'max_abs',err.max(),'max_rel',np.max(err/np.maximum(expected,1)),
              'different_values',np.count_nonzero(err),flush=True)


if __name__=='__main__':
    validate(Path(sys.argv[1]))
