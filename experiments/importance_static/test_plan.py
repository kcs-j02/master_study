"""CPU-only regression checks. The compiled programs only print plans here."""
import sys
from pathlib import Path
from plan import pick, schedule
from deploy import choose, launch_stg

def check(binary,stg):
    base=schedule(binary,'pair','rank')
    assert base['initial']==56 and sorted(base['candidates'])==list(range(0,105,8))
    assert [r['rank'] for r in base['order']]==[1,1]
    for policy,expected in [('rank','ABCD'),('id','BACD'),('serial','ABCD')]:
        plan=schedule(binary,'dag',policy)
        assert ''.join(r['task'] for r in plan['order'])==expected
        assert {r['task']:r['rank'] for r in plan['order']}==dict(A=3,B=2,C=2,D=1)
        assert [r['stream'] for r in plan['order']]==([0]*4 if policy=='serial' else [0,1,0,1])
    scores={k:[2.,3.,2.] for k in base['candidates']}
    assert pick(base,scores)==0
    scores[80]=[1.,1.,20.]
    assert pick(base,scores)==80
    assert choose(base,scores,[1.,1.,1.])['policy']=='serial'
    assert choose(base,scores,[2.,2.,2.])['sm']==80
    try: pick(base,{0:[1.]})
    except ValueError: pass
    else: raise AssertionError('missing candidate was accepted')
    for name in ['image_processing','hits','synthetic_sequential_chain']:
        path=Path(__file__).resolve().parents[2]/'benchmarks/benchmark_inputs'/(name+'.stg')
        plan=launch_stg(stg,path,'rank')
        nodes=[r['id'] for r in plan['order']]
        assert len(set(nodes))==len(nodes)
        if name=='image_processing':
            assert len(nodes)==11 and nodes[0]==1 and plan['order'][0]['rank']==6
        if name=='synthetic_sequential_chain': assert plan['candidates']==[0]
    print('PASS: priorities, placement, calibration, serial choice and STG inputs')

if __name__=='__main__': check(*[Path(s).resolve() for s in sys.argv[1:]])
