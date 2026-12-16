"""Validate recorded topologies and compare Nimble with the project Python implementation."""
import sys,csv
from pathlib import Path
from analysis import root
sys.path.insert(0,str(Path('../../nimble_dag_compare').resolve()))
import scheduler
def get(file):
    with file.open() as f:return list(csv.DictReader(f))
def parents(group,n):
    if group=='sparse':return [[],[],[1],[0,2]]
    if group=='ncc':return [[] for _ in range(8)]+[[i] for i in range(16)]+[list(range(16,24))]*2+[[24],[26],[25,27]]
    if group=='bag':return [[],[]]
    count=24 if group=='kodak' else n//2
    return [[] for _ in range(count)]+[[i-count] for i in range(count,n)]
plans=get(root/'plans.csv')
memo={}
known={}
for p in plans:
    key=p['job'],p['sm'],p['steps']
    a=p['job'],p['source']
    assert memo.setdefault(key,a)==a and known.setdefault(a,key)==key
    steps=[tuple(map(int,s.split('.'))) for s in p['steps'].rstrip('/').split('/')]
    n=len(steps);k=int(p['k'])
    g=parents(p['group'],n)
    assert len(g)==n
    seen=set()
    for t,lane in steps:
        assert t not in seen and 0<=lane<k<=5 and set(g[t])<=seen
        seen.add(t)
    if p['method']=='nimble':
        routes,_=scheduler.schedule(n,[(i,t) for t in range(n) for i in g[t]])
        assert steps==[(t,l%k) for t,l in enumerate(routes)],p
    if p['sm']!='0':
        assert any(x['job']==p['job'] and x['method']==p['method'] and x['sm']=='0' and x['steps']==p['steps'] for x in plans)
print(len(plans),'plans passed',len(memo),'unique')
if 'extra' in sys.argv:
    ref={(p['job'],p['method'],p['sm']):p['steps'] for p in plans}
    assert all(ref[p['job'],p['method'],p['sm']]==p['steps'] for p in get(root.parent/'plans.csv'))
    print('all original placements preserved')
