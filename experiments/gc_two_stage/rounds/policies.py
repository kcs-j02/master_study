"""Time- and counter-free H100 adaptations of Adriaens et al. HPCA 2012 §3.5."""
import csv
from collections import defaultdict
from pathlib import Path
from statistics import median

SPLIT = range(8,105,8)     # request for auxiliary pool, remainder for stream 0
SHARED = range(8,113,8)
EVEN = 56

def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))

def save(path, rows):
    with path.open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

def waves(blocks, r, sms):
    return (blocks+r*sms-1)//(r*sms)

def choose(layers):
    # Each item is (stream0 blocks, auxiliary blocks, occupancy limit)
    def cost(w):
        main=aux=whole=0
        for m,a,r in layers:
            wa=waves(a,r,w)
            main+=waves(m,r,114-w)
            aux+=wa
            whole+=max(wa,waves(m+a,r,114))
        return main,aux,whole
    scores={w:cost(w) for w in SHARED}
    # Smart Even: cap each group's useful SMs at its peak block count.
    # Minimize unusable SMs, breaking ties with the closest equal split.
    mpeak=max(m for m,a,r in layers)
    apeak=max(a for m,a,r in layers)
    def smart(w):
        return max(0,w-apeak)+max(0,114-w-mpeak),abs(114-2*w)
    def rounds(candidates):
        m0,a0,_=scores[EVEN]
        return min((w for w in candidates if scores[w][0]<=m0 and scores[w][1]<=a0),
                   key=lambda w:(sum(scores[w][:2]),abs(114-2*w)))
    def proposed(candidates):
        return min(candidates,key=lambda w:scores[w][2])
    # Preserve the deployed choice and the tie at 56. Compare Rounds
    # using both its full feasible grid and the same local candidates.
    local=(56,48,64)
    widths=dict(even=EVEN,smart=min(SPLIT,key=smart),rounds=rounds(SPLIT),
                rounds_local=rounds(local),proposed=proposed(local))
    return widths,scores

def plans(out):
    layers=defaultdict(list)
    for row in read(out/'layers.csv'):
        assert row['method']=='hlf'
        a,t,r=map(int,(row['aux_blocks'],row['total_blocks'],row['resident']))
        assert t>=a>=0 and r>0
        layers[row['job']].append((t-a,a,r))
    check={r['job']:int(r['guard_sm']) for r in read(out/'choices.csv')}
    assert len(layers)==len(check)==63
    selection=[]
    scores=[]
    for j,group in layers.items():
        widths,costs=choose(group)
        assert widths['proposed']==check[j]
        selection.append(dict(job=j,**widths))
        for w,(m,a,g) in costs.items():
            scores.append(dict(job=j,aux_sm=w,main_sm=114-w if w in SPLIT else '',
                main_rounds=m if w in SPLIT else '',aux_rounds=a,combined=g,
                rounds_feasible=int(w in SPLIT and m<=costs[56][0] and a<=costs[56][1])))
    save(out/'selection.csv',selection)
    save(out/'scores.csv',scores)

def profile_set(out):
    # Only after timing: add the observed minima for diagnostic reporting.
    t=defaultdict(list)
    for path in out.glob('*_time.csv'):
        with path.open() as f:
            for j,arm,i,v in csv.reader(f):
                t[j,arm].append(float(v))
    assert len(t)==63*29 and all(len(v)==51 for v in t.values())
    selected=set()
    for row in read(out/'selection.csv'):
        j=row.pop('job')
        selected.update([(j,'serial0'),(j,'hlf0')])
        for sign,widths in [(1,SHARED),(-1,SPLIT)]:
            best=min(widths,key=lambda w:median(t[j,'hlf'+str(sign*w)]))
            for w in {int(v) for v in row.values()}|{best}:
                selected.add((j,'hlf'+str(sign*w)))
    path=out/'profile_set.txt'
    contents=''.join(f'{j} {arm}\n' for j,arm in sorted(selected))
    if path.exists():
        assert path.read_text()==contents
    else:
        path.write_text(contents)
    return selected
