"""Paired GC and placement effects; independent diagnostics are never pooled."""
import csv,statistics as st,json
from pathlib import Path
out=Path('../../../results/gc_two_stage/summary')
def read(path):
    with (out/path).open() as f:return list(csv.DictReader(f))
def table(prefix):
    return {(r.get('job',r.get('subset')),r['base'],r['test']):r for name in ('pairs','aggregate') for r in read('../'+prefix+name+'.csv')}
def save(name,rows):
    with (out/name).open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader();w.writerows(rows)
main=table('');extra=table('extra/')
jobs=[j for j,x,y in main if (x,y)==('proposed0','proposed56') and 'job' in main[j,x,y]]
assert len(jobs)==63
def gc(j):return main[j,'proposed0','proposed56']
def comp(j,base='hlf56'):return main[j,base,'proposed56']
def f(x,n=2):return f'{float(x):.{n}f}'.replace('-','−')
def pct(x):return f(x)+'%'
def interval(r):return f(r['lo'])+' 〜 '+f(r['hi'])
def flag(r):return int(float(r['lo'])>0)-int(float(r['hi'])<0)
def gm(rows,key):return 100*(1-st.geometric_mean(1-float(r[key])/100 for r in rows))
names={'Web':'Webグラフ','Matrix':'工学系疎行列','pipeline':'前処理＋NCC','gaussian':'再帰ガウシアン','GPT2':'GPT-2','CT2':'CTranslate2','bag512':'EmbeddingBag 512','bag8192':'EmbeddingBag 8192','all63':'全63条件','wh':'Whisper','tm':'OPUS-MT','tl':'SmolLM2','Google':'web-Google','BerkStan':'web-BerkStan','llm192_1024':'版4　192 / 64','llm3_1024':'版4　128 / 64 / 64','llm255_1024':'版4　255 / 1','opt255_512':'版7　255 / 1','wh_g':'Whisper 224 / 32','tl_g':'SmolLM2 224 / 32'}
def name(j):return names.get(j,j)
widths={r['job']:int(r['k']) for r in read('../plans.csv') if r['method']=='proposed' and r['sm']=='56'}
def ct(j):return j[:3] in ('wh_','tm_','tl_')
detail=[]
for j in jobs:
    r=gc(j);h=comp(j);s=comp(j,'serial0')
    detail.append({**r,'streams':widths[j],'GC_95_direction':flag(r),'serial_ms':s['base_ms'],'vs_serial_pct':s['saving'],'hlf56_ms':h['base_ms'],'vs_hlf56_pct':h['saving'],'vs_hlf56_lo':h['lo'],'vs_hlf56_hi':h['hi'],'same_as_hlf':h['identical'],'repeat_GC_saving':extra[j,'proposed0','proposed56']['saving']})
save('all63.csv',detail)
groups={'all':jobs,'except_CT2':[j for j in jobs if not ct(j)],'CT2':[j for j in jobs if ct(j)]}
for k in range(2,6):groups['CT2_'+str(k)]=[j for j in jobs if ct(j) and widths[j]==k]
groups['L2_and_DRAM']=[j for j in jobs if float(gc(j)['l2pt'])>0 and float(gc(j)['read_saving'])>0]
groups['other']=[j for j in jobs if j not in groups['L2_and_DRAM']]
sums=[]
for key,js in groups.items():
    v=[gc(j) for j in js]
    sums.append(dict(group=key,n=len(v),saving=gm(v,'saving'),l2pt=st.mean(float(r['l2pt']) for r in v),DRAM_save=gm(v,'read_saving'),faster=sum(float(r['saving'])>0 for r in v),ci_faster=sum(flag(r)==1 for r in v),ci_slower=sum(flag(r)==-1 for r in v),triple=sum(int(r['triple']) for r in v)))
save('groups.csv',sums)
data={}
data['overview']=[]
for j in 'Web Matrix pipeline gaussian GPT2 CT2 bag512 bag8192 all63'.split():
    r=gc(j)
    data['overview'].append([name(j),f(r['l2pt']),pct(r['read_saving']),pct(r['saving']),pct(comp(j,'serial0')['saving']),r['triple']+'/'+r.get('n','1')])
def full(j):
    r=gc(j)
    return [name(j),f(r['base_ms'],4),f(r['test_ms'],4),f(r['l2pt']),pct(r['read_saving']),pct(r['saving'])]
data['seven']=[full(j) for j in jobs[:7]]
data['model']=[full(j) for j in ['llm192_1024','llm3_1024','llm255_1024','opt255_512','wh','tm','tl']]
data['split']=[[str(k)+'本',str(v['n']),f(v['l2pt']),pct(v['DRAM_save']),pct(v['saving']),str(v['faster'])+'/'+str(v['n'])] for k,v in zip(range(2,6),sums[3:7])]
data['slow']=[[name(j),pct(gc(j)['saving']),interval(gc(j)),pct(extra[j,'proposed0','proposed56']['saving']),f(gc(j)['l2pt'])] for j in ['wh_g','tl_g','opt255_512','gaussian']]
data['compare']=[]
for title,m in [('親ストリーム継承','parent'),('SCFNET','scf'),('段数＋件数','rank'),('HLFNET','hlf'),('HLFNET＋共有判定','hlf_shared'),('依存辺優先のみ','edge'),('Nimble式（追加）','nimble')]:
    src=extra if m=='nimble' else main
    a=src['all63',m+'56','proposed56']
    data['compare'].append([title,pct(a['saving']),' / '.join(a[k] for k in ['faster','identical','slower'])]+[pct(src[j,m+'56','proposed56']['saving']) for j in ['pipeline','gaussian']])
data['sparse']=[]
for j in jobs[3:7]:
    a,b=[next(r for r in read('trace_summary_us.csv') if r['job']==j and r['method']==m) for m in ('hlf56','aux_first56')]
    def diff(k):return f(float(b[k])-float(a[k]))
    data['sparse'].append([j,pct(comp(j)['saving']),f(comp(j)['l2pt'],3),diff('t2_end'),diff('span'),pct(extra[j,'hlf48','proposed48']['saving'])])
data['external']=[]
for label,j in zip(['CTranslate2 3モデル','Marian 512','Marian 1024','GGML SmolLM2','GGML Qwen2.5','全7設定'],['CT2','mt','mx','lm','qw','outputs']):
    r=next(r for r in read('../../../gc_l2_study/applications/static_pair/aggregate.csv') if r['baseline']=='base' and r['test']=='gc' and r['subset']==j)
    data['external'].append([label,f(r['l2_pt']),pct(r['read_saving']),pct(r['saving']),r['faster']+'/'+r['n']])
save('comparisons.csv',[dict(zip(['baseline','saving','wins_same_losses','ncc','gaussian'],v)) for v in data['compare']])
if __name__=='__main__':
    for k in ['overview','sparse','compare','slow']:print(k,data[k])
adj=[]
for j,stride,limit in [('pipeline',8,24),('gaussian',24,96)]:
    for r in read('../plans.csv'):
        if r['job']!=j or r['sm']!='56' or r['method'] not in ('hlf','proposed'):continue
        last={};count=0
        for k in r['steps'].strip('/').split('/'):
            i,s=map(int,k.split('.'))
            if i>=limit:continue
            if i>=stride and last.get(s)==i-stride:count+=1
            last[s]=i
        assert count==(limit-stride if r['method']=='proposed' else 0)
        adj.append(dict(job=j,policy=r['method'],direct_consecutive=count,chain_edges=limit-stride))
save('adjacent.csv',adj)
data['bags']=[[str(n)]+[f(t,4)+' ms' for t in (comp(j,'serial0')['base_ms'],gc(j)['base_ms'],gc(j)['test_ms'])] for n,j in [(512,'bag512'),(8192,'bag8192')]]
data['slow'][2][0]='GPT-2 版7 255 / 1'

def placement_effects():
    """Compare time saved by placement at each GC setting on matched rounds."""
    import numpy as np
    rng=np.random.default_rng(74569)
    rows=[]
    for job,source in [('pipeline','ncc'),('gaussian','kodak')]:
        methods=('hlf0','edge0','hlf56','edge56')
        trials={m:{} for m in methods}
        with (out.parent/(source+'_time.csv')).open() as handle:
            for j,m,r,t in csv.reader(handle):
                if j==job and m in trials:
                    assert int(r) not in trials[m]
                    trials[m][int(r)]=float(t)*1000
        assert all(set(t)==set(range(51)) for t in trials.values())
        x=np.array([[trials[m][i] for i in range(51)] for m in methods])
        a,b,c,d=np.median(x,axis=1)
        control=next(r for r in read('../results.csv') if r['job']==job and r['method']=='hlf0')
        expected=[control['ms'],gc(job)['base_ms'],comp(job)['base_ms'],gc(job)['test_ms']]
        assert np.allclose([a,b,c,d],np.array(expected,dtype=float)*1000)
        idx=rng.integers(0,51,(5000,51))
        aa,bb,cc,dd=np.median(x[:,idx],axis=2)
        lo,hi=np.quantile((cc-dd)-(aa-bb),[.025,.975])
        rows.append(dict(job=job,hlf0_us=a,proposed0_us=b,hlf56_us=c,proposed56_us=d,
                         off_saving_pct=100*(1-b/a),gc_saving_pct=100*(1-d/c),
                         off_saved_us=a-b,gc_saved_us=c-d,additional_us=(c-d)-(a-b),
                         lo_us=lo,hi_us=hi))
    return rows
effects=placement_effects()
save('placement_by_gc.csv',effects)
data['bygc']=[[name(r['job']),pct(r['off_saving_pct']),pct(r['gc_saving_pct']),
               f(r['off_saved_us']),f(r['gc_saved_us'])] for r in effects]

# Retain the original eight-family aggregate for comparison.
def application_times():
    groups = [
        ('gaussian',['gaussian']),('Web',jobs[:2]),('Matrix',jobs[2:7]),
        ('pipeline',['pipeline']),('bag512',['bag512']),('bag8192',['bag8192']),
        ('GPT2',[j for j in jobs if j.startswith(('llm','opt'))]),
        ('CT2',[j for j in jobs if ct(j)])]
    assert sorted(j for _,members in groups for j in members)==sorted(jobs)
    results={(r['job'],r['method']):float(r['ms']) for r in read('../results.csv')}
    rows=[]
    for family,members in groups:
        times=[st.geometric_mean(results[j,m] for j in members) for m in ('serial0','hlf0','hlf56')]
        expected=main[family,'hlf0','hlf56']
        assert len(members)==int(expected.get('n',1))
        assert abs(times[1]-float(expected['base_ms']))<1e-8
        assert abs(times[2]-float(expected['test_ms']))<1e-8
        rows.append(dict(application=name(family),n=len(members),serial_ms=times[0],
                         hlfnet_ms=times[1],hlfnet_gc_ms=times[2],
                         gc_saving_pct=100*(1-times[2]/times[1]),
                         serial_speedup=1.0,hlfnet_speedup=times[0]/times[1],
                         hlfnet_gc_speedup=times[0]/times[2]))
    return rows
app_times=application_times()
save('application_times.csv',app_times)

# P9 is a post-hoc selection of individual cases; keep all controls in the CSV.
app_labels={
    'BerkStan': ('web-BerkStan','リンク集計','SNAP'),
    'tmt_sym': ('tmt_sym','最小二乗勾配','SuiteSparse'),
    'pipeline': ('NCC画像照合','前処理＋照合','合成画像1,024枚'),
    'llm3_1024': ('GPT-2 124M','llm.c 出力処理','128 / 64 / 64 行'),
    'wh_l': ('Whisper tiny.en','CTranslate2 出力処理','152 / 72 / 32 行'),
    'tm_l': ('OPUS-MT en-de','CTranslate2 出力処理','152 / 72 / 32 行'),
    'tl_l': ('SmolLM2-135M','CTranslate2 出力処理','152 / 72 / 32 行'),
}
def application_cases():
    results={(r['job'],r['method']):float(r['ms']) for r in read('../results.csv')}
    rows={}
    for j in jobs:
        serial,hlf,with_gc=[results[j,m] for m in ('serial0','hlf0','hlf56')]
        r=main[j,'hlf0','hlf56']
        assert (hlf,with_gc)==(float(r['base_ms']),float(r['test_ms']))
        l2,dram=float(r['l2pt']),float(r['read_saving'])
        eligible=l2>0 and dram>0 and with_gc<min(hlf,serial)
        assert eligible==(r['triple']=='1' and with_gc<serial)
        rows[j]=dict(job=j,eligible=int(eligible),shown_on_p9=int(j in app_labels),
                     label=' | '.join(app_labels.get(j,())),serial_ms=serial,hlfnet_ms=hlf,
                     hlfnet_gc_ms=with_gc,serial_speedup=1.,hlfnet_speedup=serial/hlf,
                     hlfnet_gc_speedup=serial/with_gc,hlfnet_l2_pct=r['base_l2'],
                     hlfnet_gc_l2_pct=r['test_l2'],l2_change_pt=l2,
                     hlfnet_dram_MB=r['base_MB'],hlfnet_gc_dram_MB=r['test_MB'],
                     dram_saving_pct=dram,gc_saving_pct=r['saving'])
    assert all(rows[j]['eligible'] for j in app_labels)
    return rows
app_cases=application_cases()
save('application_cases.csv',list(app_cases.values()))
