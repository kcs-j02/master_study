"""Compare the measured FP32 outputs with direct FP64 references."""
import sys
from pathlib import Path
import numpy as np
from numeric_inputs import CASES,GENERAL

root=Path(sys.argv[1])
for name in (GENERAL if '--general' in sys.argv else CASES):
    ref=np.fromfile(root/f'{name}.ref',dtype=np.float64)
    result=np.fromfile(root/f'{name}-0.out',dtype=np.float32)
    assert result.shape==ref.shape
    delta=np.abs(result-ref)
    rel=np.linalg.norm(delta)/np.linalg.norm(ref)
    print(name,len(ref),'max_abs_error',delta.max(),'relative_l2_error',rel)
    if name=='DIV2K':
        assert delta.max()<1e-6
    else:
        assert rel<1e-5 and delta.max()<1e-5*np.abs(ref).max()
