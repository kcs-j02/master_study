"""Typeset paired static-scheduler measurements and mark reused plans."""
from summarize import tags,extra,read,methods,contrasts
import typst,json
from pathlib import Path
plans=read("plans.csv")
r={(x['job'],x['method']):x for x in read('results.csv')}
a={(x['subset'],x['baseline'],x['test']):x for x in read('aggregate.csv')}
p={(x['job'],x['baseline'],x['test']):x for x in read('pairs.csv')}
names=dict(zip(tags+['CT2','outputs']+extra,['Whisper / CT2','OPUS-MT / CT2','SmolLM2 / CT2','Marian 512','Marian 1024','GGML 小','GGML 大','CT2 3設定','全7設定','画像処理','機械学習','HSOpticalFlow']))
def fmt(x,n=2):return f'{float(x):.{n}f}'.replace('-','−')
def pc(x):return fmt(x)+'%'
def sign(x):return ('+' if float(x)>0 else '')+fmt(x)
def get(t,ab=('base','gc')):return a[(t,)+ab]
def stat(row):return [sign(row['l2_pt']),pc(row['read_saving']),pc(row['saving'])]
def cnt(row,k):return row[k]+'/'+row['n']
def time(t):
    row=get(t)
    return [fmt(row[k],4 if t not in extra else 3) for k in ('base_ms','test_ms')]
def metrics(t):
    x=get(t)
    return [names[t]]+time(t)+stat(x)+[cnt(x,'faster'),cnt(x,'triple')]
def pair(x,key,unit=''):return ' → '.join(fmt(x[z+'_'+key])+unit for z in ['base','test'])
data={'output':[metrics(t) for t in tags+['CT2','outputs']],
      'summary':[metrics(t)[:6] for t in ['CT2','outputs']+extra],
      'dag':[[names[t]]+[fmt(r[t,m]['ms'],3) for m in methods] for t in extra],
      'detail':[[names[t],pair(get(t),'l2','%'),pair(get(t),'MB'),pc(get(t)['saving'])] for t in extra],
      'branches':[[names[t],r[t,'base']['rank'],r[t,'base']['k'],next(u["tasks"] for u in plans if u["job"]==t),r[t,'base']['waits']] for t in extra],
      'cache':[[names[t],pair(get(t),'l2','%'),pair(get(t),'MB')] for t in tags+['CT2','outputs']]}
for t in ['CT2','outputs']:
    x=get(t)
    data[t]=dict(speed=pc(x['saving']),l2=sign(x['l2_pt']),dram=pc(x['read_saving']),wins=cnt(x,'faster'),three=cnt(x,'triple'))
data['compare']=[]
for label,ab in [('A → B　GC追加',contrasts[0]),('B → D　担当変更',contrasts[3]),('C → D　GC追加',contrasts[1]),('A → D　両方',contrasts[2])]:
    data['compare'].append([label]+[pc(get(t,ab)['saving']) for t in extra])
data['interval']=[]
for t in extra:
    for x,y in [('base','gc'),('base','both')]:
        u=p[t,x,y]
        data['interval'].append([names[t],'A → B' if y=='gc' else 'A → D',pc(u['saving']),fmt(u['lo'])+' ～ '+fmt(u['hi']),u['wins']+'/'+u['rounds']])
data['split']=[]
for s in 'abcdefghijklmnop':
    data['split'].append([s.upper()]+[fmt(p[t+'_'+s,'base','gc']['saving'],1) for t in tags])
data['bars']=[[names[t],*time(t)] for t in tags[:3]]
assert len(r)==460 and len(a)==60 and len(p)==575
pdf,w=typst.compile_with_warnings('report.typ',sys_inputs={'tables':json.dumps(data,ensure_ascii=False)},timestamp=1797120000)
assert not w,w
Path('../../../paper/gc_static_pair.pdf').write_bytes(pdf)
