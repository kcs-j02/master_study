"""Collect app-range counters in order. One cudaProfilerStart/Stop per pair."""
from pathlib import Path
import csv,sys,subprocess,io
from summary import apps,parts
root=Path(sys.argv[1]).resolve()
for n in (1,2,3):
    dst=Path('prof'+str(n))
    dst.mkdir(exist_ok=True)
    for tag in apps:
        methods=['off','proposed']
        if tag in ('wh','tm','tl','mx'):methods+=['bounded','lpt']
        if n==2:methods.reverse()
        todo=[(tag+'_'+s,p) for s in parts for p in methods if not (dst/f'{tag}_{s}_{p}.csv').exists()]
        if not todo:continue
        print(dst,tag,len(todo),flush=True)
        cmd='ncu --replay-mode app-range --clock-control none --cache-control none --metrics lts__t_sectors_lookup_hit.sum,lts__t_sectors_lookup_miss.sum,dram__bytes_read.sum --csv --page raw --print-units base '.split()+[str(root/'app'),str(root)]+[k for pair in todo for k in pair]
        output=subprocess.check_output(cmd,text=True)
        rows=list(csv.DictReader(x for x in io.StringIO(output) if x.startswith('"')))
        assert len(rows)==len(todo)+1,(len(rows),output[-250:])
        for i,(job,p) in enumerate(todo):
            r=rows[i+1]
            assert int(r['ID'])==i and r['Kernel Name']=='range'
            with (dst/f'{job}_{p}.csv').open('w') as f:
                w=csv.DictWriter(f,fieldnames=list(r),quoting=csv.QUOTE_ALL)
                w.writeheader()
                w.writerows([rows[0],r])
