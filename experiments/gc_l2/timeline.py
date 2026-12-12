"""Measure kernel overlap from the matched two-stream runs, excluding warmup."""
import csv
import sqlite3
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path
from contextlib import closing

folder = Path(sys.argv[1])
output = []
for blocks in [512, 8192]:
    for sm in ([0,32,64] if blocks == 8192 else [0,32]):
        path = folder / f'trace-{blocks}-{sm}.nsys-rep'
        with tempfile.TemporaryDirectory() as d:
            db = Path(d)/'trace.sqlite'
            subprocess.run(['nsys','export','-t','sqlite','-o',db,path],
                           check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            with closing(sqlite3.connect(db)) as conn:
                kernels = conn.execute("""
                    SELECT k.start,k.end,k.streamId,k.contextId,r.start
                    FROM CUPTI_ACTIVITY_KIND_KERNEL k
                    JOIN StringIds s ON s.id=k.shortName
                    JOIN CUPTI_ACTIVITY_KIND_RUNTIME r ON r.correlationId=k.correlationId
                    WHERE s.value LIKE '%bag_sum%' ORDER BY r.start
                """).fetchall()
        assert len(kernels)==62, kernels[:3]
        group = []
        for i in range(1,31):
            a,b = kernels[2*i:2*i+2]
            assert a[2:4] != b[2:4]
            overlap = max(0,min(a[1],b[1])-max(a[0],b[0]))
            total = max(a[1],b[1])-min(a[0],b[0])
            row = dict(blocks=blocks, sm=sm, trial=i, a_ms=(a[1]-a[0])/1e6,
                       b_ms=(b[1]-b[0])/1e6, overlap_ms=overlap/1e6,
                       after_a_ms=max(0,b[1]-a[1])/1e6, total_ms=total/1e6)
            group.append(row)
        print(blocks,sm,{k: round(statistics.mean(x[k] for x in group),5)
                         for k in group[0] if k.endswith('_ms')})
        output.extend(group)
with (folder/'timeline.csv').open('w') as f:
    w=csv.DictWriter(f,fieldnames=output[0])
    w.writeheader()
    w.writerows(output)
