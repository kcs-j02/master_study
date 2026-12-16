"""Recheck the two placement policies with a shared auxiliary GC of 56 SMs.

python3 fixed56.py                 # summarize the saved run
python3 fixed56.py --measure DIR   # run the same experiment in a fresh directory
"""
import argparse
import csv
import hashlib
import os
from pathlib import Path
from statistics import median
import subprocess

BASE = Path(__file__).resolve().parents[3] / 'results/gc_two_stage'
SAVED = BASE / 'gaussian/fixed56'
METRICS = ('lts__t_sectors_lookup_hit', 'lts__t_sectors_lookup_miss', 'dram__bytes_read',
           'lts__t_sectors_op_read_lookup_hit', 'lts__t_sectors_op_read_lookup_miss')


def measure(out):
    exe = Path(os.getenv('TWO_BIN', '/tmp/gctwo')) / 'kodak'
    data = Path(os.getenv('SAMPLES', '/tmp/edge_public')) / 'kodak.bin'
    out.mkdir(parents=True, exist_ok=False)
    (out/'inputs.sha256').write_text(''.join(
        f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p}\n' for p in (exe, data)))
    with (out/'gpu.log').open('w') as stream:
        subprocess.run(['nvidia-smi','--query-gpu=name,driver_version,utilization.gpu,memory.used',
                        '--format=csv'], check=True, stdout=stream)
        subprocess.run(['ncu','--version'], check=True, stdout=stream)
    with (out/'plans.csv').open('w') as f:
        subprocess.run([exe,'gaussian','plan',data], check=True, stdout=f)
    with (out/'timing.csv').open('w') as f, (out/'verified.log').open('w') as log:
        subprocess.run([exe,'gaussian','time',data], check=True, stdout=f, stderr=log)
    flags = 'ncu --replay-mode app-range --clock-control none --cache-control none --csv --page raw --print-units base --metrics'.split()
    with (out/'ncu.log').open('w') as log:
        subprocess.run([*flags, ','.join(m+'.sum' for m in METRICS),exe,'gaussian','profile',data],
                       check=True, stdout=log, stderr=subprocess.STDOUT)


def summarize(out):
    with (out/'plans.csv').open() as f:
        plans = {(row[1],row[2]):row for row in csv.reader(f) if row[0]=='gaussian'}
    with (BASE/'block_validation/repeat/plans.csv').open() as f:
        old = {(r['method'],r['sm']):r['steps'] for r in csv.DictReader(f) if r['job']=='gaussian'}
    with (out/'timing.csv').open() as f:
        times = list(csv.reader(f))
    log = (out/'ncu.log').read_text().splitlines()
    labels = [x.split(',')[1:] for x in log if x.startswith('gaussian,')]
    counters = list(csv.DictReader(x for x in log if x.startswith('"')))[1:]
    n = len(counters)
    assert n == 12 and labels and labels == labels[:n]*(len(labels)//n)
    samples = {}
    for i,(row,(src,rep)) in enumerate(zip(counters,labels)):
        assert row['Kernel Name']=='range' and int(row['ID']) == i
        hit,miss,dram,rhit,rmiss = [int(row[k+'.sum']) for k in METRICS]
        assert min(hit,miss,dram,rhit,rmiss)>0
        samples[src,rep]=(100*hit/(hit+miss),100*rhit/(rhit+rmiss),dram/1e6)
    assert len(samples)==n
    result = []
    trials = []
    for method in ('hlf','proposed'):
        job,_,sm,src,k,ab,bc,steps = plans[method,'56']
        assert k=='5' and ab==bc=='0' and steps == old[method,'56'] == old[method,'64']
        assert any(r[1]+sm==src and r[2]==sm and r[7]==steps for r in plans.values())
        assert f'verified,gaussian,{src}' in (out/'verified.log').read_text().splitlines()
        lanes=[[] for _ in range(int(k))]
        for pair in steps.strip('/').split('/'):
            task,lane=map(int,pair.split('.'))
            lanes[lane].append(task)
        assert sorted(sum(lanes,[]))==list(range(96))
        consecutive = sum(b==a+24 for seq in lanes for a,b in zip(seq,seq[1:]))
        t=sorted((int(i),float(ms)) for j,s,i,ms in times if j==job and s==src)
        assert [i for i,_ in t]==list(range(51)) and all(ms>0 for _,ms in t)
        trials.append([v for _,v in t])
        l2,read,mb=map(median,zip(*(samples[src,str(i)] for i in range(3))))
        result.append(dict(method=method,sm=sm,source=src,consecutive_edges=consecutive,
                           gpu_ms=median(trials[-1]),l2_pct=l2,l2_read_pct=read,dram_read_MB=mb))
    base,test=result
    wins=sum(a>b for a,b in zip(*trials))
    for r in result:
        r.update(time_saved_pct=100*(1-r['gpu_ms']/base['gpu_ms']),
                 l2_delta_pt=r['l2_pct']-base['l2_pct'],
                 dram_saved_pct=100*(1-r['dram_read_MB']/base['dram_read_MB']))
    with (out/'summary.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=base.keys())
        writer.writeheader()
        writer.writerows(result)
    print(f'Faster in {wins}/51 rounds. GPU time excludes GC creation and destruction.')
    print((out/'summary.csv').read_text())


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--measure',type=Path)
    args=parser.parse_args()
    if args.measure:
        measure(args.measure)
    summarize(args.measure or SAVED)
