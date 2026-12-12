"""Evaluation only. No measurements are read by the CUDA application."""
import csv
import statistics as stat
from pathlib import Path
from collections import defaultdict

def counters(path):
    with path.open() as src:
        rows=list(csv.DictReader(line for line in src if line.startswith('"')))
    if len(rows)!=2 or rows[1]['Kernel Name']!='range':
        raise ValueError(f'expected one application range in {path}')
    r=rows[1]
    return [float(r[k]) for k in ('lts__t_sector_hit_rate.pct','lts__t_sector_op_read_hit_rate.pct',
        'dram__bytes_read.sum','dram__bytes_write.sum','lts__t_sectors_op_read_lookup_hit.sum',
        'lts__t_sectors_op_read_lookup_miss.sum')]

with open('summary.csv','w') as out:
    writer=csv.writer(out,lineterminator='\n')
    writer.writerow('pixels plan sm_dot sm_stats q1_ms median_ms q3_ms vs_shared_pct serial_speedup profile_count l2_pct l2_read_pct dram_read_MB dram_write_MB read_hits read_misses'.split())
    for f in sorted(Path('.').glob('time_*.csv'),key=lambda f:int(f.stem[5:])):
        n=int(f.stem[5:])
        data=defaultdict(dict)
        sm={}
        with f.open() as src:
            for r in csv.DictReader(src):
                plan=r['plan']
                trial=int(r['trial'])
                assert int(r['pixels'])==n and trial not in data[plan]
                data[plan][trial]=float(r['ms'])
                value=(int(r['sm_dot']),int(r['sm_stats']))
                assert sm.setdefault(plan,value)==value
        assert all(set(d)==set(range(101)) for d in data.values())
        for plan in ['serial','shared','equal','depth','reverse']:
            times=sorted(data[plan].values())
            t=times[50]
            saving=100*(1-t/stat.median(data['shared'].values()))
            profiles=[counters(p) for p in Path('.').glob(f'profiles*/{n}_{plan}.csv')]
            perf=['']*6
            if profiles:
                perf=list(map(stat.median,zip(*profiles)))
                for i in (2,3):
                    perf[i]=round(perf[i]/1e6,3)
            writer.writerow([n,plan,*sm[plan],times[25],t,times[75],round(saving,2),
                round(stat.median(data['serial'].values())/t,4),len(profiles),*perf])
