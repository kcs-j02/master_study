"""Independent checks on the port, using the minima described in HPCA 2012 §3.5."""
from collections import defaultdict
from pathlib import Path
from math import ceil
from statistics import mean, geometric_mean as gm
import sys
from policies import read, save, choose
out=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[3]/'results/gc_two_stage/rounds'
# The symmetric example has a tie at 48 and 64, resolved by distance to 57.
assert choose([(128,128,2)])[0]['rounds']==64
assert choose([(128,128,2)])[0]['proposed']==56
assert choose([(255,1,2)])[0]['smart']==8
assert choose([(192,64,2)])[0]['smart']==56
assert choose([(256,256,1)])[0]['rounds']==56
layers=defaultdict(list)
for r in read(out/'layers.csv'):
    layers[r['job']].append((int(r['resident']),int(r['total_blocks']),int(r['aux_blocks'])))
plans=read(out/'selection.csv')
assert len(plans)==63
for x in plans:
    j=x['job']
    def main(n):return sum(ceil((t-a)/(n*r)) for r,t,a in layers[j])
    def aux(n):return sum(ceil(a/(n*r)) for r,t,a in layers[j])
    # First find the minimum required by each group; then redistribute.
    need0=min(n for n in range(10,107,8) if main(n)==main(58))
    need1=min(n for n in range(8,105,8) if aux(n)==aux(56))
    for k,candidates in [('rounds',range(8,105,8)),('rounds_local',(48,56,64))]:
        valid=[w for w in candidates if w>=need1 and 114-w>=need0]
        assert min(valid,key=lambda w:(main(114-w)+aux(w),abs(57-w)))==int(x[k])
    assert int(x['even'])==56
    # On these inputs peak demand of stream 0 always exceeds the even share.
    assert max(t-a for _,t,a in layers[j])>=58
    assert int(x['smart'])==min(56,8*ceil(max(a for _,_,a in layers[j])/8))
    def est(w):return sum(max(ceil(t/(114*r)),ceil(a/(w*r))) for r,t,a in layers[j])
    assert int(x['proposed'])==(64 if est(64)<est(56) else 56)
print('All 63 static decisions checked.')
# Repeat the shared-GC contrasts on a separate earlier run of the same inputs.
old=Path(__file__).resolve().parents[3]/'results/gc_two_stage/frontier'
assert read(out/'layers.csv')==read(old/'layers.csv')
assert [r for r in read(out/'plans.csv') if int(r['sm'])>=0]==read(old/'plans.csv')
data={(r['job'],r['source']):r for r in read(old/'measurements.csv')}
rows=[]
for k in ('even','smart','rounds','rounds_local'):
    pairs=[(data[x['job'],'hlf'+x[k]],data[x['job'],'hlf'+x['proposed']]) for x in plans]
    def gain(metric):return 100*(1-gm(float(b[metric])/float(a[metric]) for a,b in pairs))
    rows.append(dict(reference=k,proposed_time_saved_pct=gain('us'),
        l2_change_pt=mean(float(b['l2_pct'])-float(a['l2_pct']) for a,b in pairs),
        read_saved_pct=gain('read_MB')))
save(out/'previous_run.csv',rows)
print(rows)
