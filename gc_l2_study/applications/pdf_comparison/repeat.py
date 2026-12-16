"""Follow up split H using only the two matched variants in fresh processes."""
from pathlib import Path
import csv,hashlib,subprocess,sys,tempfile
from collections import defaultdict
import statistics as st
from summarize import tags,save,read

def build(root):
    # Reuse the original runner, restricting candidate creation to the matched pair.
    code=Path('bench.cuh').read_text()
    marker='        auto& p=plans.at(name);'
    assert code.count(marker)==1
    code=code.replace(marker,'        if(name!="grcuda" && name!="half")continue;\n'+marker)
    builder=Path('build.py').read_text().replace('#include "pdf_comparison/bench.cuh"','#include "H_only.cuh"').replace("root/'pdf_compare'","root/'pdf_repeat'")
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)
        (p/'H_only.cuh').write_text(code)
        program=p/'build_H.py'
        program.write_text(builder.replace('H_only.cuh',str(p/'H_only.cuh')).replace('here=Path(__file__).resolve().parent','here=Path.cwd()'))
        subprocess.run([sys.executable,str(program),str(root)],check=True)

def run(root):
    jobs=[t+'_h' for t in tags]
    cmd=[str(root/'pdf_repeat'),str(root)]
    def args(mode):return cmd+[s for j in jobs for s in (j,'pdf-'+mode)]
    folder=Path('repeat_h')
    folder.mkdir(exist_ok=True)
    for line in Path('inputs.sha256').read_text().splitlines():
        h,f=line.split()
        if f!='pdf_compare':assert hashlib.sha256((root/f).read_bytes()).hexdigest()==h
    expected=[r for r in read('fixed.csv') if r['job'] in jobs and r['method'] in ('grcuda','half')]
    assert subprocess.check_output(args('freeze'),text=True).splitlines()==[','.join(r.values()) for r in expected]
    ncu='ncu --replay-mode app-range --clock-control none --cache-control none --metrics lts__t_sectors_lookup_hit.sum,lts__t_sectors_lookup_miss.sum,dram__bytes_read.sum --csv --page raw --print-units base'.split()
    for i in range(1,6):
        print('H',i,flush=True)
        tf=folder/f'{i}_time.csv'
        if not tf.exists():
            trial=subprocess.run(args('time'),text=True,capture_output=True,check=True)
            tf.write_text(trial.stdout);tf.with_suffix('.log').write_text(trial.stderr)
        cf=folder/f'{i}_profile.csv'
        if cf.exists():continue
        lines=subprocess.check_output(ncu+args('counters'),text=True).splitlines()
        labels=[x for x in lines if x.split(',')[0] in jobs]
        counters=list(csv.DictReader(x for x in lines if x.startswith('"')))[1:]
        assert len(counters)==42 and labels and labels==labels[:42]*(len(labels)//42)
        out=[]
        for j,r in enumerate(counters):
            assert int(r['ID'])==j and r['Kernel Name']=='range'
            vals=[int(r[k+'.sum']) for k in ['lts__t_sectors_lookup_hit','lts__t_sectors_lookup_miss','dram__bytes_read']]
            assert min(vals)>0
            out.append(labels[j]+','+','.join(map(str,vals)))
        cf.write_text('\n'.join(out)+'\n')
def summarize():
    records=[]
    for i in range(1,6):
        folder=Path('repeat_h')
        obs=defaultdict(dict)
        with (folder/f'{i}_time.csv').open() as f:
            for j,m,t,ms in csv.reader(f):
                assert int(t) not in obs[j,m]
                obs[j,m][int(t)]=ms if int(t)<0 else float(ms)
        prof=defaultdict(dict)
        with (folder/f'{i}_profile.csv').open() as f:
            for j,m,t,h,u,b in csv.reader(f):
                assert int(t) not in prof[j,m]
                prof[j,m][int(t)]=100*int(h)/(int(h)+int(u)),int(b)/1e6
        for tag in tags:
            job=tag+'_h'
            def get(m):
                values=obs[job,m];counts=prof[job,m]
                assert set(values)==set(range(-1,101)) and values[-1]=='verified' and set(counts)=={0,1,2}
                return st.median(values[k] for k in range(101)),*map(st.median,zip(*counts.values()))
            t,x,d=get('grcuda');s,y,b=get('half')
            records.append(dict(job=job,repeat=i,off_ms=t,half_ms=s,off_l2=x,half_l2=y,off_MB=d,half_MB=b,
                                delta_pt=y-x,dram_saving=100*(1-b/d),saving=100*(1-s/t),
                                triple=int(y>x and b<d and s<t),margin=int(y-x>=1 and b/d<=.99 and s/t<=.99)))
    save('repeat_h/results.csv',records)
    for t in tags:
        g=[r for r in records if r['job']==t+'_h']
        print(t,*[round(st.median(r[k] for r in g),2) for k in ['delta_pt','dram_saving','saving']],sum(r['triple'] for r in g),sum(r['margin'] for r in g))
if __name__=='__main__':
    if 'build' in sys.argv:build(Path(sys.argv[1]).resolve())
    if 'run' in sys.argv:run(Path(sys.argv[1]).resolve())
    if 'run' in sys.argv or len(sys.argv)==1:summarize()
