"""Isolated HLFNET check. python3 run.py NEW_OUTPUT_DIRECTORY"""
import csv,os,statistics as st,subprocess,sys,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]
model=Path(os.getenv('MODEL','/tmp/gcapps')).resolve()
pub=Path(os.getenv('SAMPLES','/tmp/edge_public')).resolve()
out=Path(sys.argv[1]).resolve()
out.mkdir(parents=True,exist_ok=True)
if any(out.iterdir()):raise SystemExit('Use an empty output directory')
def run(args):
    return subprocess.run(args,check=True,stdout=subprocess.PIPE,text=True).stdout
def execute(tmp):
    # The build creates the .cu files in tmp. Their local include takes precedence.
    header=(root/'archive/bench.cuh').read_text()
    header=header.replace('for(int sm:{0,half,48})','for(int sm:{0,48,half,64})')
    header=header.replace('if((sm&&policy=="serial")||(sm==48&&(!share.bc||policy=="parent"||policy=="scf"||policy=="rank")))continue;', 'if(policy!="hlf")continue;')
    assert header.count('for(int sm:{0,48,half,64})')==2 and 'if(policy!="hlf")continue;' in header
    (tmp/'bench.cuh').write_text(header)
    subprocess.run([sys.executable,root/'build.py','ncc','llm','ct'],check=True,env=dict(os.environ,TWO_BIN=str(tmp)))
    def cmd(job,mode):
        if job=='pipeline':return [tmp/'ncc',job,mode]
        if job=='llm3_1024':return [tmp/'llm',job,mode,pub/'debug.bin']
        return [tmp/'ct',job,mode,model]
    jobs=['llm3_1024','wh_l','tm_l','tl_l','pipeline']
    plans=[r for j in jobs for r in csv.reader(run(cmd(j,'plan')).splitlines()) if len(r)==8]
    baseline={r['job']:r['steps'] for r in csv.DictReader((root.parents[1]/'results/gc_two_stage/plans.csv').open()) if r['method']=='hlf' and r['sm']=='56'}
    assert len(plans)==20 and all(r[7]==baseline[r[0]] for r in plans)
    with (out/'plans.csv').open('w') as f:csv.writer(f,lineterminator='\n').writerows(plans)
    flags='ncu --replay-mode app-range --clock-control none --cache-control none --metrics lts__t_sectors_lookup_hit.sum,lts__t_sectors_lookup_miss.sum,dram__bytes_read.sum --csv --page raw --print-units base'.split()
    fields=['lts__t_sectors_lookup_hit.sum','lts__t_sectors_lookup_miss.sum','dram__bytes_read.sum']
    for mode in ('time','profile'):
        with (out/(mode+'.csv')).open('w') as f:
            writer=csv.writer(f,lineterminator='\n')
            for job in jobs:
                print(job,mode,flush=True)
                lines=run((flags if mode=='profile' else [])+cmd(job,mode)).splitlines()
                labels=[v.split(',') for v in lines if v.startswith(job+',hlf')]
                if mode=='profile':
                    raw=list(csv.DictReader(s for s in lines if s.startswith('"')))[1:]
                    assert len(raw)==12 and len(labels)%12==0 and labels==labels[:12]*(len(labels)//12)
                    assert all(r['Kernel Name']=='range' and int(r['ID'])==i for i,r in enumerate(raw))
                    labels=[v+[int(r[k]) for k in fields] for v,r in zip(labels,raw)]
                reps=51 if mode=='time' else 3
                assert len(labels)==4*reps and {(v[1],int(v[2])) for v in labels}=={('hlf'+str(s),r) for s in (0,48,56,64) for r in range(reps)}
                writer.writerows(labels)
                f.flush()
def summarize():
    times=list(csv.reader((out/'time.csv').open()))
    prof=list(csv.reader((out/'profile.csv').open()))
    with (out/'summary.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['job','gc_sm','GPU_us','L2_hit_pct','DRAM_read_MB','saving_vs_56_pct'])
        for job in dict.fromkeys(v[0] for v in times):
            t={s:st.median(float(v[3])*1000 for v in times if v[:2]==[job,'hlf'+str(s)]) for s in (0,48,56,64)}
            for s in t:
                raw=[list(map(int,v[3:])) for v in prof if v[:2]==[job,'hlf'+str(s)]]
                w.writerow([job,s,t[s],st.median(100*h/(h+m) for h,m,b in raw),st.median(b/1e6 for h,m,b in raw),100*(1-t[s]/t[56])])
with tempfile.TemporaryDirectory() as tmp:execute(Path(tmp))
summarize()
