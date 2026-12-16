"""Extend the archived 16 MiB diagnostic to every input from 12 to 32 MiB."""
import argparse
import csv
from pathlib import Path
import subprocess
import sys
import tempfile

src = Path(__file__).resolve().parent
out = src.parents[1] / "results/copy_interference/tail_sweep"
sizes = (12,14,16,20,24,26,28,32)
binary = out / "gc_tail_sweep"
metrics = ("lts__t_sectors_op_read_lookup_hit.sum,lts__t_sectors_op_read_lookup_miss.sum,"
           "dram__bytes_read.sum,dram__bytes_write.sum")

def build():
    # Keep the previously measured 16 MiB source and its checksum intact.
    code = (src / "tail.cu").read_text()
    for old,new in [
        ('argc==2?argv[1]:"time";', 'argc==3?argv[1]:"time";\n    if(argc!=3)return 2;\n    int mib=std::stoi(argv[2]);\n    if(mib<1||mib>32)return 2;'),
        ("Span *spans){", "Span *spans,int mib){"),
        ("i<16*Mi/4", "i<mib*Mi/4"),
        ("device+j*114);", "device+j*114,mib);"),
        ("PARALLEL,16,32", "PARALLEL,mib,32"),
    ]:
        assert old in code
        code = code.replace(old,new)
    with tempfile.TemporaryDirectory() as temp:
        cu = Path(temp)/"sweep.cu"
        cu.write_text(code)
        subprocess.run(["nvcc","-O3","-std=c++17","-arch=sm_90","-I",str(src),str(cu),"-lcuda","-o",str(binary)],check=True)

def measure(size):
    target = out/str(size)
    target.mkdir(exist_ok=True)
    for mode,output,log in [('time','timing.csv','device.log'),('trace','blocks.csv','trace.log'),('profile','ncu.log','profile.log')]:
        cmd = [str(binary), mode, str(size)]
        if mode == "profile":
            cmd = ["ncu","--replay-mode","app-range","--clock-control","none","--cache-control","none",
                   "--csv","--page","raw","--print-units","base","--metrics",metrics]+cmd
        with (target/output).open("w") as f, (target/log).open("w") as g:
            subprocess.run(cmd,stdout=f,stderr=g,check=True)
    print(size, "MiB measured", flush=True)

def summarize(size):
    target = out/str(size)
    code = (src/"tail_summary.py").read_text()
    code = code.replace('Path(__file__).resolve().parents[2] / "results/copy_interference/tail"', 'Path.cwd()')
    code = code.replace('r["mib"] == "16"', f'r["mib"] == "{size}"')
    subprocess.run([sys.executable,"-c",code],cwd=target,check=True)
    with (target/"summary.csv").open() as f:
        return [dict(mib=size,**row) for row in csv.DictReader(f)]

def comparisons(rows):
    import numpy as np
    rng = np.random.default_rng(1847)
    for size in sizes:
        with (out/str(size)/"timing.csv").open() as f:
            times = {(r["config"],int(r["round"])):float(r["total_us"]) for r in csv.DictReader(f)}
        indices = rng.integers(0,51,(5000,51))
        data = {r["config"]:r for r in rows if r["mib"]==size}
        for grid in (114,112):
            base,test = f"plain{grid}",f"split{grid}"
            x,y = [np.array([times[(key,i)] for i in range(51)]) for key in (base,test)]
            delta = 100*(np.median(y)/np.median(x)-1)
            lo,hi = np.percentile(100*(np.median(y[indices],axis=1)/np.median(x[indices],axis=1)-1),[2.5,97.5])
            row = dict(mib=size,blocks_each=grid,plain_us=np.median(x),gc_us=np.median(y),
                       increase_pct=delta,lo_pct=lo,hi_pct=hi,gc_faster_rounds=int((y<x).sum()))
            for cfg,prefix in [(base,'plain'),(test,'gc')]:
                for k in ['a_us','b_us','l2_read_pct','dram_read_mib','end_a_minus_b_us','trace_a_late_min','trace_a_late_max','trace_b_late_max']:
                    row[prefix+'_'+k]=float(data[cfg][k])
            yield {k:round(v,6) for k,v in row.items()}

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action",choices=["build","measure","summary"])
    args = parser.parse_args()
    out.mkdir(exist_ok=True)
    if args.action == "build":
        build()
    elif args.action == "measure":
        for size in sizes:
            measure(size)
    else:
        rows = [r for size in sizes for r in summarize(size)]
        with (out/"summary.csv").open("w") as f:
            w = csv.DictWriter(f,fieldnames=rows[0],lineterminator="\n")
            w.writeheader()
            w.writerows(rows)

        compared = list(comparisons(rows))
        with (out/"comparison.csv").open("w") as f:
            w = csv.DictWriter(f,fieldnames=compared[0],lineterminator="\n")
            w.writeheader()
            w.writerows(compared)
