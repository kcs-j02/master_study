"""Offline cross-check of schedule identity, lane binding and resource limits."""
from collections import Counter
from pathlib import Path
import subprocess
from summarize import read,tags,policies

def vec(s):
    return list(map(int,s.split('/'))) if s!='shared' else []

def check():
    subprocess.run(['sha256sum','--check','--quiet','fixed.sha256'],check=True)
    spec={(r['job'],r['policy']):r for r in read('fixed.csv')}
    assert len(spec)==784
    for orig in read('../cache_wave/fixed.csv'):
        actual=spec[orig['job'],orig['policy']]
        assert all(v==actual[k] for k,v in orig.items() if k not in ('rule','shared'))
        if orig['policy']=='new':assert actual==orig
    for m in ('half','new'):
        lines=Path(m+'.txt').read_text().splitlines()
        assert len(lines)==112
        for s in lines:
            job,*meta=s.split(',')
            fields=dict(v.split('=') for v in meta)
            p=spec[job,m]
            assert fields['workers']==p['sm'] and fields['lanes']==p['lanes']
            if m=='new':assert fields['rule']==p['rule'] and fields['shared_chain']==p['shared']
    counts=Counter()
    for tag in tags:
        for s in 'abcdefghijklmnop':
            job=tag+'_'+s
            r=spec[job,'new']
            rows=vec(r['rows']);n=len(rows)
            assert 2<=n<=5 and sum(rows)==256
            counts[r['rule']]+=1
            for m in policies:
                row=spec[job,m]
                assert vec(row['order'])==list(range(2*n))
                lane=vec(row['lanes'])
                assert lane[:n]==lane[n:] and sorted(lane[:n])==list(range(n))
                ref=spec[job,row['source']]
                assert all(row[k]==ref[k] for k in ('lanes','order','rows','sm','active','vocab'))
                target='new' if m in ('new','matched','binding','half_swap') else 'off'
                assert row['lanes']==spec[job,target]['lanes']
                sm=vec(row['sm'])
                if m in ('old','new','binding'):
                    assert len(sm)==n-1 and sum(sm)<=int(row['aligned'])
                    assert all(x>0 and x%int(row['unit'])==0 for x in sm)
                elif m in ('half','half_swap'):assert sm==[56]
                else:assert not sm
            b=int(r['active']);w=int(r['waves']);u=int(r['unit'])
            first=vec(r['lanes'])[:n].index(0)
            assert first==int(r['shared'])
            if r['rule']=='wave':
                assert first==max(i for i,v in enumerate(rows) if v==min(rows))
                for i,v in enumerate(vec(r['sm']),1):
                    size=rows[vec(r['lanes']).index(i)]
                    assert (v-u)*b*w<size<=v*b*w
            else:assert first==0
    assert counts==dict(wave=60,retain=36,capacity=16)
    unique=sum(r['policy']==r['source'] for r in spec.values())
    assert unique==558
    print('All 112 conditions verified.',counts,unique,'unique schedules')
if __name__=='__main__':check()
