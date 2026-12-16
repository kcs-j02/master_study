from analysis import root,read
from pathlib import Path
import json,typst
def tables(path):
    return {(r.get('job',r.get('subset')),r['base'],r['test']):r for f in ['pairs.csv','aggregate.csv'] for r in read(path+f)}
m=tables('');r=tables('extra/')
names={'Google':'web-Google','BerkStan':'web-BerkStan','pipeline':'前処理＋NCC','gaussian':'再帰ガウシアン','bag512':'埋め込み 512','bag8192':'埋め込み 8192','llm192_1024':'GPT-2 版4  192/64','llm3_1024':'GPT-2 版4  128/64/64','llm255_1024':'GPT-2 版4  255/1','opt255_512':'GPT-2 版7  255/1','wh':'Whisper','tm':'OPUS-MT','tl':'SmolLM2','Web':'Webグラフ 2件','Matrix':'疎行列 5件','GPT2':'GPT-2  4条件','CT2':'CT2  48条件','all63':'全63条件','S7':'Web・疎行列 7件'}
def label(j):return names.get(j,j)
def f(x,n=2):return f'{float(x):.{n}f}'.replace('-','−')
def s(row):return f(row['saving'])+'%'
def pair(row,key='ms',n=3):return [f(row[p+'_'+key],n) for p in ['base','test']]
def full(j):
    a=m[j,'proposed0','proposed56']
    return [label(j)]+pair(a,n=4)+[' → '.join(pair(a,'l2',2)),f(a['read_saving'])+'%',s(a)]
def count(row):
    return f"{row['faster']} / {row['identical']} / {row['slower']}"
def short(j):
    a=m[j,'proposed0','proposed56']
    return [label(j),f(a['l2pt']),f(a['read_saving'])+'%',s(a),str(a.get('faster',int(float(a['saving'])>0)))+'/'+str(a.get('n',1)),a['triple']+'/'+str(a.get('n',1))]
seven='Google BerkStan atmosmodd thermal2 tmt_sym G3_circuit parabolic_fem'.split()
others='pipeline gaussian bag512 bag8192 llm192_1024 llm3_1024 llm255_1024 opt255_512 wh tm tl'.split()
summary='Web Matrix pipeline GPT2 CT2 gaussian bag512 bag8192 all63'.split()
data=dict(detail=list(map(full,seven+others)),overview=list(map(short,summary)))
def comp(j):
    return [label(j)]+[f(m[j,k+'56','proposed56']['base_ms'],4) for k in ['parent','scf','rank','hlf','edge']]+[f(m[j,'hlf56','proposed56']['test_ms'],4)]
data['comp']=[comp(j) for j in ['S7','pipeline','gaussian','GPT2','CT2','bag512','bag8192']]
data['compare']=[]
for title,method in [('親を継承','parent'),('SCFNET','scf'),('段数＋件数','rank'),('HLFNET','hlf'),('HLFNET＋共有判定','hlf_shared'),('依存辺優先のみ','edge')]:
    x=m['all63',method+'56','proposed56']
    data['compare'].append([title,s(x),count(x),s(m['S7',method+'56','proposed56']),s(m['pipeline',method+'56','proposed56']),s(m['gaussian',method+'56','proposed56'])])
data['bars']=[[label(j),*pair(m[j,'hlf56','proposed56'],n=4)] for j in ['pipeline','gaussian']]
data['rep']=[]
for j in summary:
    a=r[j,'proposed0','proposed48']
    data['rep'].append([label(j),s(a),f(a['l2pt']),s(r[j,'proposed56','proposed48']),s(r[j,'hlf48','proposed48']),s(r[j,'nimble48','proposed48'])])
data['seven']=[]
for j in seven+['S7']:
    x=m[j,'hlf48','proposed48']
    data['seven'].append([label(j)]+pair(x,n=4)+[s(x),s(m[j,'hlf56','proposed56']),s(r[j,'hlf48','proposed48'])])
data['confirm']=[]
for name,k in [('Nimble式','nimble'),('親を継承','parent'),('SCFNET','scf'),('段数＋件数','rank'),('HLFNET','hlf'),('HLFNET＋共有判定','hlf_shared'),('依存辺優先のみ','edge')]:
    x,y=[r['all63',k+sm,'proposed'+sm] for sm in ['48','56']]
    data['confirm'].append([name,s(x),count(x),s(y),count(y)])
data['interval']=[]
for j in ['pipeline','gaussian','bag512','bag8192','opt255_512','wh_g','tl_g']:
    a,b=m[j,'proposed0','proposed56'],m[j,'hlf56','proposed56']
    def ci(u):return '同一計画' if u['identical']=='1' else f(u['lo'])+' ～ '+f(u['hi'])
    data['interval'].append([label(j),s(a),ci(a),s(b),ci(b)])
pdf,w=typst.compile_with_warnings('report.typ',sys_inputs={'tables':json.dumps(data,ensure_ascii=False)})
assert not w,w
Path('../../paper/gc_two_stage.pdf').write_bytes(pdf)
