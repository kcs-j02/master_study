"""Offline selection and independent evaluation of frozen two-stream plans."""
import argparse
import csv
import hashlib
import json
import random
import statistics
import subprocess
import time
from pathlib import Path

CASES = [('pair',512), ('pair',8192), ('dag',512), ('dag',8192)]
CALIBRATION_SEED = 0

def schedule(binary, graph, policy):
    return json.loads(subprocess.check_output([binary,graph,policy],text=True))

def run(binary, graph, policy, blocks, gc, seed, reps):
    command = [binary,graph,policy,str(blocks),str(gc),str(seed),str(reps)]
    proc = subprocess.run(command,capture_output=True,text=True)
    if proc.returncode:
        raise RuntimeError(f'{command}: {proc.stdout} {proc.stderr}')
    line, = [x for x in proc.stdout.splitlines() if x.startswith('verified_ms,')]
    data = list(map(float,line.split(',')[1:]))
    if len(data)!=reps or not all(0<t<1e6 for t in data):
        raise ValueError('invalid timing')
    return data

def digest(binary):
    return hashlib.sha256(binary.read_bytes()).hexdigest()

def pick(plan, measured):
    """Minimize the median whole-DAG time. Resolve exact ties deterministically."""
    if sorted(plan['candidates']) != sorted(measured):
        raise ValueError('incomplete calibration')
    return min(measured,key=lambda sm:(statistics.median(measured[sm]),sm!=0,abs(sm-plan['initial']),sm))

def calibrate(binary, out):
    out.mkdir(parents=True,exist_ok=False)
    plans = []
    rng = random.Random(42)
    with (out/'calibration.csv').open('w') as f:
        writer=csv.writer(f)
        writer.writerow(['graph','blocks','policy','sm','median_ms','samples_ms'])
        for graph, blocks in CASES:
            for policy in (['rank','id'] if graph=='dag' else ['rank']):
                begin=time.perf_counter()
                plan=schedule(binary,graph,policy)
                order=plan['candidates'].copy()
                rng.shuffle(order)
                measured={}
                for sm in order:
                    values=run(binary,graph,policy,blocks,sm,CALIBRATION_SEED,21)
                    measured[sm]=values
                    writer.writerow([graph,blocks,policy,sm,statistics.median(values),json.dumps(values)])
                    f.flush()
                chosen=pick(plan,measured)
                plans.append(dict(graph=graph,blocks=blocks,policy=policy,**plan,sm=chosen,
                                  setup_seconds=time.perf_counter()-begin))
                print('Frozen',graph,blocks,policy,chosen,flush=True)
    data=dict(binary_sha256=digest(binary),calibration_seed=CALIBRATION_SEED,plans=plans)
    (out/'plans.json').write_text(json.dumps(data,indent=2)+'\n')

def evaluate(binary,out,pairs):
    record=json.loads((out/'plans.json').read_text())
    if digest(binary)!=record['binary_sha256']:
        raise ValueError('binary changed after calibration')
    configs={}
    for entry in record['plans']:
        graph,blocks,policy=entry['graph'],entry['blocks'],entry['policy']
        plan=schedule(binary,graph,policy)
        if any(entry[k]!=v for k,v in plan.items()) or entry['sm'] not in plan['candidates']:
            raise ValueError('plan no longer matches the DAG')
        case=configs.setdefault((graph,blocks),{})
        if policy=='rank':
            case.update(auto=('rank',entry['sm']),shared=('rank',0),initial=('rank',entry['initial']),
                        serial=('serial',0))
            if graph=='dag':
                case['id_same_sm']=('id',entry['sm'])
        else:
            case['id_tuned']=('id',entry['sm'])
    rng=random.Random(123)
    with (out/'evaluation.csv').open('x') as f:
        writer=csv.writer(f)
        writer.writerow(['graph','blocks','pair','seed','method','policy','sm','mean_ms','samples_ms'])
        for pair in range(1,pairs+1):
            seed=1000003*pair
            tasks=list(configs)
            rng.shuffle(tasks)
            for graph,blocks in tasks:
                methods=list(configs[graph,blocks].items())
                rng.shuffle(methods)
                # Identical plans share an observation instead of measuring process noise twice.
                cache={}
                for name,(policy,sm) in methods:
                    if (policy,sm) not in cache:
                        cache[policy,sm]=run(binary,graph,policy,blocks,sm,seed,30)
                    values=cache[policy,sm]
                    writer.writerow([graph,blocks,pair,seed,name,policy,sm,statistics.mean(values),json.dumps(values)])
                f.flush()
            print('Verified matched inputs',pair,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('phase',choices=['calibrate','evaluate','both'])
    p.add_argument('driver',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--pairs',type=int,default=6)
    args=p.parse_args()
    if args.pairs<2: p.error('at least two pairs required')
    if args.phase!='evaluate': calibrate(args.driver.resolve(),args.out)
    if args.phase!='calibrate': evaluate(args.driver.resolve(),args.out,args.pairs)
