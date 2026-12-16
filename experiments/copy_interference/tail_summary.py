"""Verify the timing, profiler and block trace logs for the 16 MiB copy test."""
import csv
from pathlib import Path
from statistics import median

root = Path(__file__).resolve().parents[2] / "results/copy_interference/tail"
configs = {
    "plain114": (114, 114), "split114": (114, 114), "swap114": (114, 114),
    "split113_114": (113, 114), "split112_114": (112, 114),
    "plain112": (112, 112), "split112": (112, 112),
}

def load(name):
    return list(csv.DictReader((root / name).read_text().splitlines()))

def verify(rows, n):
    keys = [(r["config"],int(r["round"])) for r in rows]
    assert len(keys) == n*len(configs)
    assert set(keys) == {(c,i) for c in configs for i in range(n)}
    for r in rows:
        assert (int(r["blocks_a"]),int(r["blocks_b"])) == configs[r["config"]]
        assert r["mode"] == "parallel" and r["mib"] == "16" and r["reps"] == "32"
        assert float(r["overlap_us"]) > 0
    return keys

timings = load("timing.csv")
verify(timings,51)
blocks = load("blocks.csv")
assert len(blocks) == 11*sum(map(sum,configs.values()))
log = (root / "ncu.log").read_text().splitlines()
labels = list(csv.DictReader(line for line in log if line.startswith(("config,",*configs))))
labels = [r for r in labels if r["config"] != "config"]
ranges = list(csv.DictReader(line for line in log if line.startswith('"')))[1:]
n = len(ranges)
assert n == 3*len(configs) and len(labels) >= n and len(labels)%n==0
for i in range(0,len(labels),n):
    assert verify(labels[i:i+n],3) == verify(labels[:n],3)
for i,r in enumerate(ranges):
    assert int(r["ID"]) == i and r["Kernel Name"] == "range"
    hit,miss = [int(r["lts__t_sectors_op_read_lookup_"+k+".sum"]) for k in ("hit","miss")]
    r.update(config=labels[i]["config"],l2_read_pct=100*hit/(hit+miss),
             dram_read_mib=int(r["dram__bytes_read.sum"])/2**20)

rows = []
for cfg,grid in configs.items():
    times = [r for r in timings if r["config"]==cfg]
    row = dict(config=cfg,blocks_a=grid[0],blocks_b=grid[1])
    for field in ["a_us","b_us","total_us","overlap_us"]:
        row[field] = median(float(r[field]) for r in times)
    diff = [float(r["start_a_us"])+float(r["a_us"])-float(r["start_b_us"])-float(r["b_us"]) for r in times]
    row.update(end_a_minus_b_us=median(diff),a_finishes_last=sum(d>0 for d in diff))
    for field in ("l2_read_pct","dram_read_mib"):
        row[field] = median(r[field] for r in ranges if r["config"]==cfg)
    for j,task in enumerate("AB"):
        spans = [r for r in blocks if r["config"]==cfg and r["task"]==task]
        counts,starts,ends,sm_counts = [],[],[],[]
        for k in range(11):
            group = [r for r in spans if int(r["round"])==k]
            assert sorted(int(r["block"]) for r in group)==list(range(grid[j]))
            first_end = min(int(r["end_ns"]) for r in group)
            first_start = min(int(r["start_ns"]) for r in group)
            assert first_start < first_end
            counts.append(sum(int(r["start_ns"])>=first_end for r in group))
            starts.append((max(int(r["start_ns"]) for r in group)-first_start)/1000)
            ends.append((max(int(r["end_ns"]) for r in group)-first_start)/1000)
            sm_counts.append(len({r["sm"] for r in group}))
        prefix = "trace_"+task.lower()+"_"
        row[prefix+"sm_count"] = median(sm_counts)
        row[prefix+"late_min"] = min(counts)
        row[prefix+"late_max"] = max(counts)
        row[prefix+"last_start_us"] = median(starts)
        row[prefix+"end_us"] = median(ends)
    rows.append({key:round(value,6) if isinstance(value,float) else value for key,value in row.items()})

with (root/"summary.csv").open("w") as f:
    writer = csv.DictWriter(f,fieldnames=rows[0],lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
