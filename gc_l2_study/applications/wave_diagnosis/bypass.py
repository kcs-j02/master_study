"""Counterfactual run forcing .cg on loads, with identical plans and event code."""
from pathlib import Path
import csv,subprocess,sys,os
import measure as m
base=m.root
cg=base/'wave_cg'
cg.mkdir(exist_ok=True)
if 'build' in sys.argv:
    for name in ['wh.bin','lm.bin','mt.bin','qw.bin','kernels.cuh']:
        target=cg/name
        if not target.exists():target.symlink_to(base/name)
        assert m.sha(target)==m.sha(base/name)
    subprocess.run([sys.executable,'build.py',str(cg)],env=dict(os.environ,NVCC_APPEND_FLAGS='-Xptxas=-flcm=cg'),check=True)
if 'run' in sys.argv:
    m.root=cg
    groups=[[t+'_'+s for s in 'defnop'] for t in ['wh','tm','tl']]
    jobs=sum(groups,[])
    out=Path('cg');out.mkdir(exist_ok=True)
    assert not list(out.glob('*.csv'))
    assert all(m.sha(base/n)==m.sha(cg/n) for n in ['wh.bin','lm.bin','mt.bin','qw.bin','kernels.cuh'])
    prev=Path('plans.csv').read_text().splitlines()
    lines=subprocess.check_output(m.args(jobs,'plans'),text=True).splitlines()
    assert sorted(lines)==sorted(s for s in prev if s.split(',')[0] in jobs)
    m.save(out/'binary.sha256',m.sha(cg/'diagnose')+'  diagnose\n')
    m.metrics=['l1tex__t_sectors_pipe_lsu_mem_global_op_ld_lookup_hit.sum','l1tex__t_sectors_pipe_lsu_mem_global_op_ld_lookup_miss.sum',
               'lts__t_sectors_srcunit_tex_op_read_lookup_hit.sum','lts__t_sectors_srcunit_tex_op_read_lookup_miss.sum',
               'lts__t_sectors_lookup_hit.sum','lts__t_sectors_lookup_miss.sum','dram__bytes_read.sum','sm__ctas_launched.sum']
    for group in groups:
        print(group,flush=True)
        p=out/group[0][:2]
        r=subprocess.run(m.args(group,'timing'),capture_output=True,text=True,check=True)
        expected={(x['job'],x['source']) for x in m.plans if x['job'] in group}
        assert {f'{j},{x},verified' for j,x in expected}=={s for s in r.stderr.splitlines() if s.endswith(',verified')}
        assert len(r.stdout.splitlines())==101*len(expected)
        m.save(p.with_suffix('.log'),r.stderr)
        m.save(p.with_suffix('.csv'),r.stdout)
        m.save(out/(group[0][:2]+'_cache.csv'),m.profile(group))
