"""Freeze the best two-stream plan or a single-stream alternative before serving."""
import argparse
import csv
import json
import statistics
import subprocess
from pathlib import Path
from plan import digest, pick, run, schedule


def launch_stg(binary, graph, policy, *args):
    cmd=[binary,graph,policy,*map(str,args)]
    proc=subprocess.run(cmd,capture_output=True,text=True)
    if proc.returncode:
        raise RuntimeError(f'{cmd}: {proc.stderr} {proc.stdout[-500:]}')
    if not args:
        line,=[s for s in proc.stdout.splitlines() if s.startswith('plan_json ')]
        return json.loads(line[len('plan_json '):])
    line,=[s for s in proc.stdout.splitlines() if s.startswith('times_ms,')]
    samples=list(map(float,line.split(',')[1:]))
    if len(samples)!=args[1] or not all(0<t<1e9 for t in samples):
        raise ValueError('bad time data')
    return samples


def choose(plan, times, serial):
    best=pick(plan,times)
    use_serial=statistics.median(serial)<=statistics.median(times[best])
    return dict(policy='serial' if use_serial else 'rank',sm=0 if use_serial else best,
                parallel_sm=best,parallel_median_ms=statistics.median(times[best]),
                serial_median_ms=statistics.median(serial))


def embed(binary, folder):
    source=json.loads((folder/'plans.json').read_text())
    if digest(binary)!=source['binary_sha256']: raise ValueError('changed binary')
    with (folder/'calibration.csv').open() as f:
        data=list(csv.DictReader(f))
    plans=[]
    for p in source['plans']:
        if p['policy']!='rank': continue
        graph,blocks=p['graph'],p['blocks']
        samples={int(r['sm']):json.loads(r['samples_ms']) for r in data
                 if (r['graph'],int(r['blocks']),r['policy'])==(graph,blocks,'rank')}
        serial=run(binary,graph,'serial',blocks,0,source['calibration_seed'],21)
        decision=choose(p,samples,serial)
        decision.update(graph=graph,blocks=blocks,serial_samples=serial,
                        order=schedule(binary,graph,decision['policy'])['order'])
        plans.append(decision)
        print(graph,blocks,decision['policy'],decision['sm'],flush=True)
    path=folder/'deployment.json'
    with path.open('x') as f:
        json.dump(dict(binary_sha256=digest(binary),plans=plans),f,indent=2)
    with (folder/'deployment.csv').open('x') as f:
        w=csv.writer(f)
        w.writerow(['graph','blocks','seed','policy','sm','mean_ms','samples_ms'])
        for p in json.loads(path.read_text())['plans']:
            for i in range(1,7):
                seed=20000003*i
                values=run(binary,p['graph'],p['policy'],p['blocks'],p['sm'],seed,30)
                w.writerow([p['graph'],p['blocks'],seed,p['policy'],p['sm'],statistics.mean(values),json.dumps(values)])


def stg(binary,graph,path,reps,apply):
    if apply:
        plan=json.loads(path.read_text())
        if (plan['binary_sha256'],plan['input_sha256'])!=(digest(binary),digest(graph)):
            raise ValueError('input or executable changed, recalibrate')
        if launch_stg(binary,graph,plan['policy'])['order']!=plan['order']:
            raise ValueError('placement changed')
        print('fixed_times_ms',launch_stg(binary,graph,plan['policy'],plan['sm'],reps))
        return
    info=launch_stg(binary,graph,'rank')
    measurements={sm:launch_stg(binary,graph,'rank',sm,reps) for sm in info['candidates']}
    serial=launch_stg(binary,graph,'serial',0,reps) if len(measurements)>1 else measurements[0]
    plan=choose(info,measurements,serial)
    plan.update(binary_sha256=digest(binary),input_sha256=digest(graph),measurements=measurements,
                serial_samples=serial,order=launch_stg(binary,graph,plan['policy'])['order'])
    with path.open('x') as f: json.dump(plan,f,indent=2)
    print('saved',plan['policy'],plan['sm'],path)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase',choices=['embedding','calibrate','apply'])
    parser.add_argument('driver',type=Path)
    parser.add_argument('path',type=Path)
    parser.add_argument('--stg',type=Path)
    parser.add_argument('--reps',type=int,default=3)
    args=parser.parse_args()
    if args.phase=='embedding': embed(args.driver.resolve(),args.path)
    else:
        if not args.stg or args.reps<1: parser.error('specify --stg and positive repetitions')
        stg(args.driver.resolve(),args.stg,args.path,args.reps,args.phase=='apply')
