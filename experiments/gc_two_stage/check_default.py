"""Check normal execution on the same 63 inputs as the locked comparison."""
import csv,os,subprocess,sys
from pathlib import Path
root=Path(__file__).resolve().parent
data=root.parents[1]/'results/gc_two_stage'
binary=Path(sys.argv[1]).resolve()
hybrid=Path(sys.argv[2]).resolve()
model=Path(os.getenv('MODEL','/tmp/gcapps'))
samples=Path(os.getenv('SAMPLES','/tmp/edge_public'))
web=Path(os.getenv('WEB','/tmp/public_gpu_eval'))
num=Path(os.getenv('NUM','/tmp/num_priority'))
def run(args):
    r=subprocess.run(args,text=True,capture_output=True)
    if r.returncode: raise RuntimeError((args,r.stderr))
    return r.stdout.splitlines(),r.stderr.splitlines()
def commands(mode):
    yield [binary/'ncc','pipeline',mode]
    for j in ('llm3_1024','llm192_1024','llm255_1024','opt255_512'):
        yield [binary/j[:3],j,mode,samples/'debug.bin']
    yield [binary/'bag',mode]
    yield [binary/'kodak','gaussian',mode,samples/'kodak.bin']
    yield [binary/'sparse',mode]+[x for j in ('Google','BerkStan','atmosmodd','thermal2','tmt_sym','G3_circuit','parabolic_fem') for x in (j,(web if j in ('Google','BerkStan') else num)/(j+'-0.bin'))]
    for tag in ['wh','tm','tl']:
        yield [binary/'ct',model]+[v for suffix in 'abcdefghijklmnop' for v in (tag+'_'+suffix,mode)]
def rows(file):
    with (data/'block_validation/repeat'/file).open() as f:return list(csv.DictReader(f))
if __name__=='__main__':
    expect={(r['job'],r['method']):r['revised_sm'] for r in rows('timing_check.csv')}
    steps={(r['job'],r['method']):r['steps'] for r in rows('plans.csv')}
    checked={}
    for policy in ['proposed','hlf']:
        for c in commands(policy+'-plan'):
            for line in run(c)[0]:
                job,p,sm,plan=line.split(',')
                assert p==policy and sm==expect[job,p] and plan==steps[job,p],line
                checked[job,p]=sm
        print(policy,'plan OK',flush=True)
    assert checked==expect and len(checked)==126
    launched={}
    for c in commands('proposed'):
        output,err=run(c)
        for v in output:
            job,p,t=v.split(',')
            assert p=='proposed' and float(t)>0
        for v in err:
            if v.startswith('allocation,'):
                _,job,p,sm=v.split(',')
                assert sm==expect[job,p]
                launched[job]=sm
    assert len(launched)==63
    print('63 proposed runs OK',flush=True)
    for p,width in [('proposed-half','56'),('serial','0')]:
        assert 'allocation,pipeline,'+p+','+width in run([binary/'ncc','pipeline',p])[1]
    if hybrid.exists():
        jobs=[j for j,p in expect if p=='hlf' and j.startswith(('wh_','tm_','tl_'))]
        lines=run([hybrid,model]+[v for j in jobs for v in (j,'hybrid-plan')])[0]
        assert len(lines)==48
        for j,line in zip(jobs,lines):
            assert line.startswith(j+',') and 'workers='+expect[j,'hlf']+',rule=revised' in line
            assert 'lanes='+'/'.join(s.split('.')[1] for s in steps[j,'hlf'].strip('/').split('/'))+',' in line
        for mode in ['hybrid-run','hybrid-half-run','hybrid-wave-run']:
            assert 'mean_gpu_ms=' in run([hybrid,'wh_g',mode,model])[0][0]
        print('48 hybrid plans and 3 modes OK')
