"""Sequential speedup for both groups of non-link benchmarks."""
from pathlib import Path
import sys
from web_plot import plot

root=Path(sys.argv[1])
labels={'atmosmodd':'大気','ASIC_680k':'回路','thermal2':'熱伝導','tmt_sym':'電磁場',
        'G3_circuit':'回路','parabolic_fem':'移流拡散','DIV2K':'局所分散'}
items=[(root/'general' if g in ('atmosmodd','ASIC_680k') else root,g,label+'\n'+g)
       for g,label in labels.items()]
plot(root,Path(sys.argv[2]),items)
