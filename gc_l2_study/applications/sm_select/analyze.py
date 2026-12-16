"""Verify plan identity, row rotations, raw trial coverage and paired effects."""
import csv
import math
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path
from cases import groups,ct,others,split
from criterion import eligible,rank_key
import os,subprocess

policies=['off','fair','half','merge','split','depth','reserve']

def read(name):
    with open(name) as f:return list(csv.DictReader(f))

def save(name,rows):
    with open(name,'w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

def check(plan,batches,methods):
    for g in batches:
        for job in g:
            rows=split(job)
            n=len(rows)
            assert sum(rows)==256 and min(rows)>0 and rows[int(job[-1])]==max(rows)
            expected={
                'off':'shared','fair':['56','40/40','32/32/24','24/24/24/24'][n-2],
                'half':'56','merge':['56','80','88','96'][n-2],
                'split':['56','32/24','24/16/16','16/16/16/8'][n-2],
                'depth':['32','40','48','56'][n-2],
                'reserve':['56','48','48','40'][n-2]}
            seen={}
            for m in methods:
                p=plan[job,m]
                assert p['sm']==expected[m] and p['source']==seen.setdefault(p['sm'],m)
                assert list(map(int,p['lanes'].split('/')))==list(range(n))*2
                assert list(map(int,p['order'].split('/')))==list(range(2*n))
                assert (p['total'],p['unit'],p['depth'])==('114','8','2')
    assert len(plan)==sum(map(len,batches))*len(methods)

def load(group,plan,partial,methods,stage):
    prefix='raw/'+group[0]+'_'
    if partial and not Path(prefix+'time.csv').is_file():return []
    data=defaultdict(dict)
    trials={'verified':1,'warm':101}
    for mode in ['time','profile','life']:
        if mode=='life' and (stage=='screen' or group[0][:2] not in ct):continue
        file=Path(prefix+mode+'.csv')
        if partial and not file.exists():continue
        if mode=='profile':trials['profile']=3
        if mode=='life':trials.update(life1=21,life100=7)
        with file.open() as f:
            for row in csv.reader(f):
                if mode=='profile':
                    j,m,t,h,u,b=row
                    h,u,b=map(int,[h,u,b])
                    assert min(h,u,b)>0
                    val=100*h/(h+u),b/1e6
                    phase='profile'
                else:
                    j,m,phase,t,ms,us=row
                    val=1000*float(ms) if phase=='warm' else float(us)
                    assert math.isfinite(val) and (val>0 or phase=='verified')
                key=j,m,phase
                assert int(t) not in data[key]
                data[key][int(t)]=val
    assert set(data)=={(j,plan[j,m]['source'],p) for j in group for m in methods for p in trials}
    out=[]
    for j in group:
        for m in methods:
            r=plan[j,m]
            src=r['source']
            for phase,n in trials.items():
                assert set(data[j,src,phase])==set(range(n))
            def median(phase):
                return st.median(data[j,src,phase].values()) if phase in trials else ''
            prof=data.get((j,src,'profile'),{})
            l2,mb=map(st.median,zip(*prof.values())) if prof else ('','')
            out.append(dict(r,rows='/'.join(map(str,split(j))),width=len(split(j)),gpu_us=median('warm'),
                            l2_pct=l2,dram_MB=mb,life1_us=median('life1'),life100_us=median('life100')))
    return out

def compare(results,js,base,method,label):
    a=[results[j,base] for j in js]
    b=[results[j,method] for j in js]
    pairs=list(zip(a,b))
    def ratio(k):
        if any(x[k]=='' for x in a):return ''
        return 100*(1-st.geometric_mean(y[k]/x[k] for x,y in pairs))
    faster=[(x,y) for x,y in pairs if y['gpu_us']<x['gpu_us']]
    same=sum(x['source']==y['source'] for x,y in pairs)
    l2a=l2b=delta=both=triple=margin=''
    if all(x['l2_pct']!='' for x in a):
        l2a,l2b=[st.mean(r['l2_pct'] for r in z) for z in [a,b]]
        delta=l2b-l2a
        dual=[(x,y) for x,y in faster if y['l2_pct']>x['l2_pct']]
        both=len(dual)
        triple=sum(y['dram_MB']<x['dram_MB'] for x,y in dual)
        margin=sum(y['l2_pct']>=x['l2_pct']+1 and y['dram_MB']<=x['dram_MB']*.99 and
                   y['gpu_us']<=x['gpu_us']*.99 for x,y in dual)
    return dict(subset=label,base=base,method=method,n=len(js),identical=same,base_l2=l2a,l2=l2b,
                delta_pt=delta,dram_saving=ratio('dram_MB'),gpu_saving=ratio('gpu_us'),faster=len(faster),
                both=both,triple=triple,margin=margin,life1_saving=ratio('life1_us'),life100_saving=ratio('life100_us'))

def main(stage,partial=False,lock=False):
    assert stage in ('screen','confirm')
    os.chdir(stage)
    subprocess.run(['sha256sum','--check','--quiet','fixed.sha256'],check=True)
    batches=groups(stage)
    winner=Path('../winner.txt').read_text().strip() if stage=='confirm' else None
    methods=[m for m in policies if stage=='screen' or m in ('off','fair','half',winner)]
    plan={(r['job'],r['policy']):r for r in read('fixed.csv')}
    check(plan,batches,methods)
    rows=[r for g in batches for r in load(g,plan,partial,methods,stage)]
    by={(r['job'],r['policy']):r for r in rows}
    jobs=[j for j,m in by if m=='off']
    c=[j for j in jobs if j[:2] in ct]
    sets_={'CT2':c,'CT2_45':[j for j in c if len(split(j))>=4],'all':jobs}
    for n in range(2,6):sets_[f'CT2_{n}']=[j for j in c if len(split(j))==n]
    for tag in ct+others:sets_[tag]=[j for j in jobs if j[:2]==tag]
    summaries=[]
    contrasts=[('off',m) for m in methods[1:]]
    if stage=='confirm':contrasts+=[(m,winner) for m in ('fair','half') if m!=winner]
    for a,b in contrasts:
        for label,js in sets_.items():
            if not js:continue
            r=compare(by,js,a,b,label)
            summaries.append(r)
            if label=='CT2':
                print(a,b,len(js),*[round(x,2) if isinstance(x,float) else x for x in list(r.values())[7:]])
    if partial:return
    save('results.csv',rows)
    save('aggregate.csv',summaries)
    save('pairs.csv',[compare(by,[j],a,b,j) for j in jobs for a,b in contrasts])
    if stage=='screen':
        ranking=[]
        for m in methods[1:]:
            subset={r['subset']:r for r in summaries if r['method']==m}
            ok=eligible([subset[t] for t in ct])
            ranking.append(dict(subset['CT2'],eligible=int(ok)))
        ranking.sort(key=lambda r:(r['eligible'],rank_key(r)),reverse=True)
        save('ranking.csv',ranking)
        if not ranking[0]['eligible']:raise RuntimeError('No candidate met the predeclared criterion')
        chosen=ranking[0]['method']
        print('Winner',chosen)
        if lock:
            path=Path('../winner.txt')
            if path.exists() and path.read_text().strip()!=chosen:
                raise RuntimeError('Start a new study instead of replacing an existing choice')
            path.write_text(chosen+'\n')
            Path('../selected.hpp').write_text('#pragma once\nnamespace sm_select { inline constexpr const char *selected="'+chosen+'"; }\n')
if __name__=='__main__':main(sys.argv[1],'--partial' in sys.argv,'--lock' in sys.argv)
