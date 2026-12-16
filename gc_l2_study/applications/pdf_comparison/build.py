"""Reuse the application driver and upstream kernels without changing older studies."""
import subprocess,sys,tempfile
from pathlib import Path
root=Path(sys.argv[1]).resolve()
here=Path(__file__).resolve().parent
src=(here.parent/'app.cu').read_text()
call='if(selection)sm_select::execute(job,mode,tasks,reset,verify);'
assert src.count(call)==1 and src.count('if(mode=="time"||mode=="control"')==1
src=src.replace('#include "sm_select/bench.cuh"','#include "sm_select/bench.cuh"\n#include "pdf_comparison/bench.cuh"')
src=src.replace('if(mode=="time"||mode=="control"','if(mode=="pdf-time"||mode=="time"||mode=="control"')
src=src.replace(call,'''if(mode.find("pdf-")==0)pdfbench::execute(job,mode,rows,resident,v,tasks,first,second,reset,verify);
    else '''+call)
with tempfile.TemporaryDirectory() as d:
    unit=Path(d)/'app.cu'
    unit.write_text(src)
    subprocess.run(['nvcc','-O3','-std=c++17','-arch=sm_90','-DHYBRID_GC','-I'+str(here.parent),'-I'+str(root),
                    '-L/usr/local/cuda/lib64/stubs','-lcuda',str(unit),'-o',str(root/'pdf_compare')],check=True)
