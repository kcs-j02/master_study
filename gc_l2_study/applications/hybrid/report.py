"""Create the supplement and verify the numerical claims against the measurements."""
import json,os,statistics as st,math
from pathlib import Path
import typst
from summarize import read
here=Path(__file__).resolve().parent
os.chdir(here)
ct=['wh','tm','tl']
apps=ct+['mt','mx','lm','qw']
names=dict(zip(apps,['Whisper','OPUS-MT','SmolLM2','Marian 512','Marian 1024','GGML 小','GGML 大']))
H={r['job']:r for r in read('summary.csv')}
F={r['job']:r for r in read('../sm_sweep/summary.csv')}
R={(r['job'],r['workers']):r for r in read('allocations.csv') if r['release']=='as_done'}
A=read('../sm_sweep/allocations.csv')
fmt=lambda x,n=2:f'{float(x):.{n}f}'.replace('-','−')
pct=lambda x:fmt(x)+'%'
ms=lambda x:fmt(x,4)
def pair(r,a,b,n):return fmt(r[a],n)+' → '+fmt(r[b],n)
def leaders(job):
    return '・'.join(map(str,sorted(int(m) for (j,m),r in R.items() if j==job and r['time_rank']=='1')))
data={k:[] for k in 'summary sub live full comp multi programs ranking across'.split()}
for n in [1,4]:
    tests=[r for r in read('live.csv') if int(r['workers'])==n]
    retained=[r for r in read('sm_reuse.csv') if int(r['workers'])==n]
    assert len(tests)==24 and len(retained)==12
    w=16 if n==1 else 56
    assert all(int(r['main_before'])==114-w and int(r['main_after'])==114 and int(r['shared_after'])==w and r['shared_before']=='0' for r in tests)
    assert all(int(r['busy_distinct'])==114-w and int(r['free_distinct'])==114 and int(r['after_release_distinct'])==114 for r in retained)
    for pol in ['as_done','end']:
        group=[r for r in tests if r['release_policy']==pol]
        assert len(group)==12 and all(int(r['early_releases'])==(n if pol=='as_done' else 0) for r in group)
        times=[fmt(st.median(float(r[key]) for r in group),4) for key in ('last_worker_ms','main_ms')]
        data['live'].append([str(n),'完了時' if pol=='as_done' else '最後',str(114-w),'114',str(w),*times])
for t in apps:
    j=t+'_b'; h=H[j];f=F[j]
    top=R[j,h['best_l2_sm']]
    data['programs'].append([names[t],h['chosen'],pair(h,'off_l2','chosen_l2',2),h['l2_rank'],pair(h,'off_ms','chosen_ms',4),h['time_rank'],leaders(j)])
    data['comp'].append([names[t],f['selected'],fmt(f['chosen_l2_pct']),f['l2_rank'],ms(f['chosen_ms']),f['time_rank'],f['fastest_sm'],ms(f['fastest_ms'])])
    if t not in ct:continue
    assert h['time_rank']=='25' and h['workers_first']=='0' and h['chosen']=='16'
    s=R[j,'16']
    data['summary'].append([names[t],pair(h,'off_l2','chosen_l2',2),pair(h,'off_ms','chosen_ms',4),pct(-float(h['saving'])),h['time_rank']+' / 27'])
    data['sub'].append([names[t],ms(s['main_ms']),ms(s['workers_ms']),h['best_l2_sm'],fmt(h['best_l2']),leaders(j),ms(h['fastest_ms'])])
    data['ranking'].append([names[t],f['best_l2_sm'],fmt(f['best_l2_l2_pct']),ms(f['best_l2_ms']),fmt(f['fastest_l2_pct']),pct(f['slowdown_pct'])])
    for tag in 'de':
        h=H[t+'_'+tag]
        data['multi'].append([names[t]+' '+tag.upper(),pair(h,'off_l2','chosen_l2',2),pair(h,'off_ms','chosen_ms',4),pct(h['saving']),h['released_first'],pair(h,'off_total_us','total_us',1)])
for m in ['off']+sorted([k[1] for k in R if k[0]=='wh_b' and k[1]!='off'],key=int):
    line=['GCなし' if m=='off' else m]
    for t in ct:
        r=R[t+'_b',m]
        line.extend([fmt(r['l2_pct']),ms(r['ms']),r['time_rank'] or '—'])
    data['full'].append(line)
assert data['full'][3][0]=='16'
def scatter(mixed,points):
    # Tick positions and markers are in a common coordinate system in the SVG.
    svg=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 620 192" width="620" height="192">']
    def label(x,y,s,anchor='middle'):
        svg.append(f'<text x="{x}" y="{y}" font-family="DejaVu Sans" font-size="12" fill="#334e61" text-anchor="{anchor}">{s}</text>')
    def line(x,y,x2,y2,c='#dce6eb'):
        svg.append(f'<path d="M{x} {y} L{x2} {y2}" stroke="{c}" stroke-width="1"/>')
    xmin,xmax,dx,lo,hi,dy=(44,54,1,12,26,2) if mixed else (30,80,10,10,50,5)
    X=lambda x:54+(float(x)-xmin)*540/(xmax-xmin)
    Y=lambda y:157-130*(float(y)*100-lo)/(hi-lo)
    for i in range(xmin,xmax+1,dx):
        x=X(i);line(x,22,x,157);label(x,174,str(i)+'%')
    for i in range(lo,hi+1,dy):
        y=Y(i/100);line(54,y,594,y);label(47,y+4,f'{i/100:.2f}','end')
    label(29,13,'ms')
    for mark in (0,1):
        for x,y,sh in points:
            if (sh!='base')!=mark:continue
            c={'base':'#66879e','pick':'#ba470b','fast':'#006661','max':'#6e49a4','off':'#26394e'}[sh]
            a,b=X(x),Y(y)
            assert 54<=a<=594 and 22<=b<=157
            if sh=='pick':svg.append(f'<circle cx="{a}" cy="{b}" r="6" stroke="{c}" fill="none" stroke-width="2.6"/>')
            else:svg.append(f'<circle cx="{a}" cy="{b}" fill="{c}" r="{2.7 if not mark else 4.8}"/>')
    return ''.join(svg)+'</svg>'
data['mixed']=scatter(True,[(r['l2_pct'],r['ms'],'off' if m=='off' else 'pick' if m=='16' else 'fast' if r['time_rank']=='1' else 'max' if r['l2_rank']=='1' else 'base') for (j,m),r in R.items() if j=='wh_b'])
data['static']=scatter(False,[(r['l2_pct'],r['ms'],'off' if r['sm']=='off' else 'pick' if r['selected']=='1' else 'fast' if r['time_rank']=='1' else 'max' if r['l2_rank']=='1' else 'base') for r in A if r['job']=='wh_b'])
for letter in 'abcdefgh':
    line=[letter.upper(),F['wh_'+letter]['rows']]
    for t in ct:
        r=H[t+'_'+letter]
        line.extend([pct(r['saving']),r['released_first']])
    data['across'].append(line)
for t in ct:
    b=t+'_b'
    assert float(H[b]['off_total_us'])<min(float(a['total_us']) for (j,m),a in R.items() if j==b and m!='off')
    assert F[b]['selected']=='48/16' and F[b]['fastest_sm']=='50/64'
    assert all(float(H[t+'_'+s]['total_us'])>float(H[t+'_'+s]['off_total_us']) for s in 'abcdefgh')
    assert H[t+'_e']['released_first']=='101'
assert set(H)==set(F) and len(H)==28 and len(R)==628
try:pdf,w=typst.compile_with_warnings(here/'report.typ',sys_inputs={'tables':json.dumps(data,ensure_ascii=False)},timestamp=1797033600)
except typst.TypstError as e:
    print(e.diagnostic);raise
for warning in w:print(warning)
(here.parents[2]/'paper'/'gc_sm_release.pdf').write_bytes(pdf)
