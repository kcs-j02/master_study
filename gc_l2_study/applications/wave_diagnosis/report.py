"""Typeset a reproducible summary of the controlled tests."""
from analyze import *
import json,typst
rows={(r['job'],r['method']):r for r in read('results.csv')}
g={(r['base'],r['group']):r for r in read('groups.csv')}
ls=read('lanes.csv')
h={r['method']:r for r in read('hierarchy_ct2.csv')}
def f(x,n=2):return f'{float(x):.{n}f}'.replace('-','−')
def pc(x):return f(x)+'%'
def signed(x):return ('+' if float(x)>0 else '')+f(x)
def stat(x):return [signed(x['l2_pt']),signed(x['dram_pct'])+'%',signed(x['time_pct'])+'%',x['slower']+'/'+x['n']]
def point(x):return [pc(x['l2_pct']),f(x['hit_M'],3),f(x['miss_M'],3),f(x['read_MB']),f(x['gpu_us'])]
def fixture(j,ms):return [[names[m]]+point(rows[j,m]) for m in ms]
names={'half':'共有・半分','new':'提案・個別','swap':'新配置・56共有','off':'GCなし','matched':'新配置GCなし','pool':'同数共有','old':'旧方式','plus4':'4番に8 SM追加'}
def completion(j,m):return [f(x['end_us'],1) for x in ls if x['job']==j and x['method']==m]+[f(rows[j,m]['gpu_us'],1)]
out={}
hc={(x["job"],x["method"]):x for x in read("hierarchy.csv")}
out["path"]=[[names[m]]+[pc(hc["wh_f",m][k]) for k in ("l1_pct","l2tex_pct")]+[f(hc["wh_f",m][k],3) for k in ("l2tex_hit_M","l2tex_miss_M")] for m in ("half","new")]
out['groups']=[[names[m]]+stat(g[m,'CT2-4/5']) for m in ['off','half','swap','pool']]
out['counts']=[[names[m],g[m,'previous']['n'],g[m,'previous']['reversal'],g[m,'previous']['slower']] for m in ['half','off','matched','old']]
out['cg']=[[names[r['method']],pc(r['base_l1']),pc(r['cg_l1']),f(r['base_us']),f(r['cg_us'])] for r in read('cg/aggregate.csv')]
out['ex']=fixture('wh_f',['half','new'])
out['g']=fixture('wh_g',['half','new'])
out['dur']=[[names[m]]+completion('wh_f',m) for m in ['half','new']]
out['five']=[[names[m]]+completion('wh_e',m) for m in ['pool','new','plus4']]
out['cache']=[[names[m]]+[f(h[m][k],3) for k in ('l1_requests_M','l1_hit_M','l1_miss_M','l2tex_hit_M','l2tex_miss_M')]+[f(h[m]['read_MB'])] for m in ['half','pool','new']]
out['other']=[]
for j,label in [('mt_o','Marian 512 O'),('mx_f','Marian 1024 F'),('lm_b','GGML 小 B'),('qw_k','GGML 大 K')]:
    a,b=rows[j,'off'],rows[j,'new']
    def pair(k):return f(a[k])+' → '+f(b[k])
    out['other'].append([label,pair('l2_pct'),pair('read_MB'),pair('gpu_us')])
out['sm']=[[names[m]]+[f(rows['wh_f',m][k]) for k in ('inst_M','warps_per_active_cycle','long_scoreboard_per_inst')] for m in ['half','new']]
out['diff']={m:{k:signed(r[k]) for k in ('time_pct','l2_pt','dram_pct','hit_pct','miss_pct','long_scoreboard_pct')} for (m,label),r in g.items() if label=='CT2-4/5'}
out['compare']=[]
for j in sorted({j for (j,m),r in rows.items() if j[:2] in ('wh','tm','tl') and int(r['streams'])>=4}):
    a,b,c,d=[rows[j,m] for m in ['half','swap','pool','new']]
    out['compare'].append([j,a['rows'],c['sm']]+[f(r['gpu_us']) for r in (a,b,c,d)]+[signed(pct(float(d['gpu_us']),float(c['gpu_us'])))+'%'])
assert len(out['compare'])==18 and len(rows)==639
pdf,w=typst.compile_with_warnings('report.typ',sys_inputs={'tables':json.dumps(out,ensure_ascii=False)},timestamp=1797120000)
assert not w,w
Path('../../../paper/gc_wave_diagnosis.pdf').write_bytes(pdf)
