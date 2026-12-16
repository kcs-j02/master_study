"""Same baseline, split and scoring checks as in the previous GPT-2 evaluation."""
from pathlib import Path
import csv, statistics as st, sys, zipfile
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'methods'))
from report import validate,write
apps=['wh','tm','tl','mt','mx','lm','qw']
parts='abcdefgh'
names={'wh':'Whisper / CT2','tm':'OPUS / CT2','tl':'SmolLM2 / CT2','mt':'OPUS / Marian','mx':'OPUS / Marian 1024','lm':'SmolLM2 / GGML','qw':'Qwen / GGML'}
def main():
    partial='--partial' in sys.argv
    archive=Path('measurements.zip')
    live=Path('wh_a_times.csv').exists()
    if not live:
        z=zipfile.ZipFile(archive)
    def lines(name):
        return (Path(name).read_text() if live else z.read(name).decode()).splitlines()
    def table(name):
        return list(csv.DictReader(lines(name)))
    profiles=[]
    def metrics(job,p):
        raw=[]
        for n in (1,2,3):
            file=Path(f'prof{n}/{job}_{p}.csv')
            if (not file.is_file() if live else str(file) not in z.NameToInfo):continue
            r=list(csv.DictReader(s for s in lines(str(file)) if s.startswith('"')))
            if len(r)!=2 and partial:continue
            assert len(r)==2 and r[1]['Kernel Name']=='range',file
            h,m,d=[int(r[1][k+'.sum']) for k in ('lts__t_sectors_lookup_hit','lts__t_sectors_lookup_miss','dram__bytes_read')]
            assert min(h,m,d)>0
            raw.append((100*h/(h+m),d/1e6))
            profiles.append(dict(job=job,method=p,run=file.parent.name,hits=h,misses=m,read_bytes=d))
        if not partial:
            expected=p in ('off','proposed') or (p in ('bounded','lpt') and job[:2] in ('wh','tm','tl','mx'))
            assert len(raw)==3*expected,(job,p,len(raw))
        if not raw:return dict(ncu=0,l2='',read_MB='')
        a,b=zip(*raw)
        return dict(ncu=len(raw),l2=st.median(a),read_MB=st.median(b))
    results=[];pairs=[];aggregate=[]
    for tag in apps:
        ratios={}
        for part in parts:
            job=tag+'_'+part
            cfg={r['method']:r for r in table(job+'_plans.csv')}
            log=lines(job+'.log')
            meta=dict(x.split('=') for x in log[0].split())
            assert float(meta['max_error'])<1e-4 and abs(float(meta['mean'])-float(meta['file']))<1e-4
            times={p:{} for p in cfg}
            for r in table(job+'_times.csv'):
                t=times[r['method']];i=int(r['trial'])
                assert i not in t and float(r['ms'])>0
                t[i]=float(r['ms'])
            assert len(cfg)==14 and all(sorted(t)==list(range(101)) for t in times.values())
            ref=cfg['proposed'];t=times['proposed'];med=st.median(t.values())
            batch={}
            for p,r in cfg.items():
                assert p+' verified' in log and meta['active']==r['active']
                order=validate(r,int(meta['v']))
                same=all(r[k]==ref[k] for k in ('sm','lanes','idle'))
                a=sorted(times[p].values())
                ratio=1.0 if same else med/a[50]
                ratios.setdefault(p,[]).append((ratio,same))
                row=dict(job=job,**r,vocab=meta['v'],block=meta['block'],smem=meta['smem'],max_error=meta['max_error'],
                         order='/'.join(map(str,order)),q1=a[25],ms=a[50],q3=a[75],
                         same=int(same),saving=100*(1-ratio),wins='' if same else sum(t[i]<times[p][i] for i in t),
                         **metrics(job,p))
                results.append(row);batch[p]=row
            a,b=batch['off'],batch['proposed']
            assert a['lanes']==b['lanes'] and a['order']==b['order']
            assert batch['grcuda']['order']==batch['equal']['order']
            ok=b['ncu']==a['ncu'] and b['ncu']>0
            if not partial:assert ok,job
            pairs.append(dict(job=job,rows=b['rows'],sm=b['sm'],idle=b['idle'],lanes=b['lanes'],serial_ms=batch['serial']['ms'],
                off_ms=a['ms'],gc_ms=b['ms'],gc_saving=a['saving'],wins=a['wins'],ncu=b['ncu'],
                off_l2=a['l2'],gc_l2=b['l2'],off_MB=a['read_MB'],gc_MB=b['read_MB'],
                three=int(a['l2']<b['l2'] and a['read_MB']>b['read_MB'] and a['ms']>b['ms']) if ok else '',
                vs_cpa=batch['cpa']['saving'],vs_heft=batch['heft']['saving'],vs_lpt=batch['lpt']['saving'],vs_bound=batch['bounded']['saving']))
        for p,l in ratios.items():
            r,s=zip(*l)
            aggregate.append(dict(tag=tag,method=p,faster=sum(k<1 for k in r),same=sum(s),slower=sum(k>1 for k in r),
                geometric_saving=100*(1-st.geometric_mean(r))))
        print(tag,*[f"{p} {next(r['geometric_saving'] for r in aggregate if r['method']==p and r['tag']==tag):.2f}" for p in ('off','bounded','serial','heft','cpa','lpt')])
    if not live:z.close()
    if not partial:
        assert len(profiles)==528 and len(results)==784
        by_run={(r['job'],r['method'],r['run']):(r['hits']/(r['hits']+r['misses']),r['read_bytes']) for r in profiles}
        for row in pairs:
            checks=0
            for run in ('prof1','prof2','prof3'):
                (x,d),(y,e)=[by_run[row['job'],m,run] for m in ('off','proposed')]
                checks+=int(y>x and e<d)
            row['counter_pairs_improved']=checks
            row['three_margin']=int(row['gc_l2']-row['off_l2']>=1 and row['gc_MB']<=0.99*row['off_MB'] and row['gc_saving']>=1)
    write('results.csv',results);write('aggregate.csv',aggregate);write('effects.csv',pairs)
    if profiles:write('counters.csv',profiles)
if __name__=='__main__':main()
