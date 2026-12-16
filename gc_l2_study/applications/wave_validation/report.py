"""Numerical tables and figure from the paired H100 rerun."""
import json,statistics as st
from pathlib import Path
import typst
from summarize import tags,read
names=dict(zip(tags+['CT2','all'],['Whisper / CT2','OPUS-MT / CT2','SmolLM2 / CT2','Marian 512','Marian 1024','GGML 小','GGML 大','CT2 全体','全7設定']))
methods=dict(off='GCなし',matched='新配置GCなし',old='引用中の旧方式',half='共有・半分',binding='担当変更＋旧式',half_swap='担当変更＋56共有',new='提案方式')
rows={(x['job'],x['policy']):x for x in read('results.csv')}
metrics={(x['group'],x['subset'],x['base'],x['test']):x for x in read('aggregate.csv')}
def get(b,t='new',tag='CT2',g='A-P'):return metrics[g,tag,b,t]
def f(x):
    v=float(x)
    return ('≈0.00' if 0<abs(v)<.005 else f'{v:.2f}'.replace('-','−'))
def pct(x):return f(x)+'%'
def signed(x):return ('+' if float(x)>=.005 else '')+f(x)
def contrast(r):return [signed(r['delta_pt']),pct(r['dram_saving']),pct(r['gpu_saving'])]
def count(r,key):return r[key]+'/'+r['n']
def detail(r):return contrast(r)+[count(r,'faster'),count(r,'triple')]
def mean(m,k):return st.geometric_mean(float(x[k]) for (j,p),x in rows.items() if p==m and j[:2] in tags[:3])
def example(j,m):
    r=rows[j,m]; i=r['lanes'].split('/').index('0')
    return [methods[m],r['rows'].split('/')[i],r['sm'] if r['sm']!='shared' else 'なし',pct(r['l2_pct']),f(r['dram_MB']),f(r['gpu_us'])]
bases=['off','matched','old','half']
out={}
out['ct']=[[methods[m]]+detail(get(m)) for m in bases]
out['bars']=[[methods[m],f(mean(m,'gpu_us'))] for m in ['off','old','half','new']]
out['old']=detail(get('old'))
out['half']=detail(get('half'))
out['from_l2']=pct(get('off')['base_l2'])
out['to_l2']=pct(get('off')['test_l2'])
out['from_mb']=f(mean('off','dram_MB'))
out['to_mb']=f(mean('new','dram_MB'))
out['ex']=[example('wh_g',m) for m in bases+['new']]
out['ex2']=[example('wh_e',m) for m in ['off','old','half','half_swap','new']]
out['parts']=[[label]+detail(get(a,b)) for a,b,label in [
 ('old','binding','旧方式 → 担当変更＋旧式'),('binding','new','担当変更＋旧式 → 提案'),('old','new','旧方式 → 提案'),
 ('half','half_swap','共有 → 担当変更＋56共有'),('half_swap','new','担当変更＋56共有 → 提案'),('half','new','共有 → 提案')]]
out['full']=[[names[t]]+detail(get('off',tag=t)) for t in tags+['CT2','all']]
out['diff']=[[names[t]]+contrast(get('half',tag=t))+contrast(get('old',tag=t)) for t in tags+['CT2','all']]
out['life']=[[methods[m],f(mean(m,'life1_us')),f(mean(m,'life100_us'))]+([pct(get(m)[k+'_saving']) for k in ['life1','life100']] if m!='new' else ['—','—']) for m in bases+['new']]
out['splits']=[[g,methods[m]]+detail(get(m,g=g)) for g in ['A-H','I-P'] for m in ['off','old','half']]
out['width']=[[r['group']+'本']+detail(r) for r in read('by_width.csv') if r['subset']=='CT2' and r['base']=='half' and r['test']=='new']
assert len(rows)==784 and len(metrics)==270
# The prose refers to the stored rerun, so require review on new measurements.
assert (out['old'][0],out['old'][2],out['half'][2])==('+5.15','4.60%','1.41%')
assert out['life'][0][-2:]==['−10.00%','7.24%']
assert out['life'][3][-1]=='−0.24%'
pdf,w=typst.compile_with_warnings('report.typ',sys_inputs={'tables':json.dumps(out,ensure_ascii=False)},timestamp=1797120000)
assert not w,w
Path('../../../paper/gc_wave_validation.pdf').write_bytes(pdf)
