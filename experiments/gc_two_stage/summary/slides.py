"""Build a native PowerPoint and matching PDF / offline viewer. Run in this folder."""
import collections.abc, csv, json, base64, html
from pathlib import Path
import subprocess
from functools import lru_cache
from PIL import ImageFont
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR,PP_ALIGN,MSO_AUTO_SIZE
from pptx.dml.color import RGBColor
from pptx.util import Pt
from pptx.oxml.xmlchemy import OxmlElement
import pymupdf,typst
from revised import (read,f,app_labels,app_cases,summary,cases,placements,ncc_diff,extra_comparison)
OUT=Path('../../../paper/gc_summary_slides')
# 表紙・本文の色は共通。図表では青・緑・オレンジを比較系列に使う。
N='00235B'; I='142F53'; G='49607E'; RED='DF002B'; PAPER='F8F9FB'
B='416597'; T='007168'; A='B34D09'; NEG='A41C3C'
LT='E4F2EF'; LA='FFF0DF'; LB='EDF2F8'; W='FFFFFF'; L='CCD7E6'
LEFT=42
CONTENT=876
TITLE=27
BODY=18
WID,HEI=960,540
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from method_cases import summarize as paired
METHOD_INDEX=54  # 1-based page of the appendix index
TOTAL=METHOD_INDEX+2*len(paired.methods)
pages=[]
def frame(section='',device=''):
    box(0,0,WID,HEI,PAPER)
    box(0,0,WID,4,N)
    box(0,4,WID,4,RED)
    box(LEFT,505,CONTENT,1,L)
    if section:txt(LEFT,510,622,22,section,12,G)
    if device:txt(668,510,192,22,device,12,G,0,'r')
    txt(866,510,52,22,str(len(pages)),12,N,1,'r')

def new(section,title,subtitle,notes,device='H100 PCIe   /   114 SM'):
    pages.append(dict(section=section,title=title,notes=notes,shapes=[]))
    frame(section or '単一GPU向け静的スケジューリング',device)
    txt(LEFT-1,23,CONTENT+2,44,title,TITLE,N,1)
    assert pages[-1]['shapes'][-1][6]==TITLE,title
    box(LEFT,76,112,3,RED)
    if subtitle:bullet(96,subtitle)

def box(x,y,w,h,c):
    assert x>=0 and y>=0 and x+w<=960.1 and y+h<=540.1 and w>0 and h>0
    pages[-1]['shapes'].append(('rect',x,y,w,h,c))
@lru_cache(None)
def font(bold):
    style='Bold' if bold else 'Regular'
    path=subprocess.check_output(['fc-match','-f','%{file}',f'Noto Sans CJK JP:style={style}'],text=True)
    return ImageFont.truetype(path,100,index=0)
def txt(x,y,w,h,t,s=18,c=I,b=0,a='l'):
    t=str(t)
    size=min(s,w*.967*100/max(1,font(b).getlength(t)))
    if size<s*.88: print('fit',len(pages),round(size,1),s,t)
    assert size>9.5 and x>=0 and x+w<=960.5 and y>=0 and y+h<=540.1,(t,size)
    pages[-1]['shapes'].append(('text',x,y,w,h,t,round(size,2),c,b,a))
def bullet(y,text,x=LEFT,w=CONTENT,h=27,c=I,b=False):
    # 本文は自動縮小せず、収まらない項目は原稿の段階で分ける。
    box(x,y+h/2-3,6,6,RED)
    txt(x+22,y,w-22,h,text,BODY,c,b)
    assert pages[-1]['shapes'][-1][6]==BODY,(len(pages),text)
def bullet_group(y,heading,items,step=33):
    txt(LEFT,y,CONTENT,28,heading,BODY,N,1)
    for i,text in enumerate(items):bullet(y+step*(i+1),text)
def takeaway(t,sub='',y=425):
    box(LEFT,y,CONTENT,1,L)
    items=[t,sub] if sub else [t]
    dy=(490-y)/len(items)
    for i,text in enumerate(items):
        bullet(y+dy*i,text,h=dy,c=I if i else N,b=not i)
def table(x,y,widths,headers,rows,rh=33,sz=16,hi=(),accent=(),align=None):
    if align is None:align='l'+'r'*(len(headers)-1)
    for i,row in enumerate([headers,*rows]):
        assert len(row)==len(widths)
        v=y+rh*i
        box(x,v,sum(widths),rh,N if not i else LA if i in hi else LB if i%2==0 else W)
        if i:box(x,v+rh-.6,sum(widths),.6,L)
        u=x
        for j,(cell,width) in enumerate(zip(row,widths)):
            c=W if not i else T if (i,j) in accent else A if i in hi else NEG if cell and cell.startswith('−') else I
            if cell is not None:txt(u+9,v,width-18,rh,cell,sz-1 if not i else sz,c,not i or i in hi or (i,j) in accent,align[j])
            u+=width
def label(x,y,w,t,c=N):
    bullet(y,t,x,w,28,c,True)
def arrow(x,y,c=G):
    txt(x,y,32,32,'→',21,c,1,'c')
def block(x,y,w,h,t,bg,fg,size=18):
    box(x,y,w,h,bg);txt(x+3,y,w-6,h,t,size,fg,1,'c')
def chain(x,y,letters,bg):
    for j,t in enumerate(letters):
        if j:arrow(x+j*70-32,y+2)
        block(x+j*70,y,38,36,t,bg,W,17)
def strip(x,y,width,height,parts):
    for amount,c in parts:
        box(x,y,width*amount,height,c);x+=width*amount
def pct(x):return f(x)+'%'
# 01 表紙
cover_title=('依存タスクの重要度に基づくストリーム割当てと',
             'SM配分を用いた単一GPU向け静的スケジューリング')
pages.append(dict(section='表紙',title=''.join(cover_title),notes=''.join(cover_title),shapes=[]))
frame()
for i,line in enumerate(cover_title):
    txt(62,94+36*i,837,37,line,29,N,1)
box(60,194,361,3,RED)
for x,name,marks in [(62,'◎小林智輝','†'),(177,'高野恵輔','†'),(273,'井口寧','† ‡')]:
    txt(x,218,19*len(name)+5,26,name,19,N)
    end=x+19*len(name)
    txt(end+1,218,32,15,marks,13,N)
    if marks=='†':txt(end+9,218,10,26,',',19,N)
txt(62,244,825,26,'† 北陸先端科学技術大学院大学，‡ 金沢大学',19,N)
# 02 目次。各形式で同じ順序・リンク先を使用する。
contents=[('背景',3),('関連研究',4),('提案手法',11),('評価',14),('まとめ',35)]
new('','目次',None,'背景と関連研究を踏まえ、SM配分とタスク配分を提案し、両者の効果を順に評価します。',device='')
toc_rows=[]
for i,(name,target) in enumerate(contents,1):
    y=106+75*(i-1)
    if i>1:box(LEFT,y-6,CONTENT,1,L)
    txt(LEFT+12,y,56,63,f'{i:02}',22,RED,1,'c')
    txt(LEFT+95,y,618,63,name,22,N,1)
    txt(LEFT+CONTENT-123,y,105,63,f'P{target}',22,G,0,'r')
    toc_rows.append((y,name,target))

# 03 研究背景
background=[
    '生成AIの発展に伴い、GPUには大規模な学習や推論を高速に処理することが求められている。',
    'GPUは多数の演算器を備え、独立した複数のカーネルを同時に実行できる。',
    '一方、複数のカーネルがL2キャッシュで競合すると、再読み出しで処理が遅れることがある。']
new('','背景','','\n'.join(background),device='')
for i,item in enumerate(background):
    bullet(98+117*i,item,h=32)
STUDY_URL='https://anakli.inf.ethz.ch/papers/gpu_interference_socc25.pdf#page=4'
STUDY_REF='Elvinger et al., Understanding GPU Resource Interference One Level Deeper, ACM SoCC 2025, §4.3, 図3・本文'
# 04 関連研究
gc_demo_url='https://developer.nvidia.com/blog/control-how-your-gpu-shares-work-with-green-contexts/'
lock_url='https://drops.dagstuhl.de/storage/01oasics/oasics-vol114-wcet2023/OASIcs.WCET.2023.3/OASIcs.WCET.2023.3.pdf#page=7'
reuse_url='https://rsim.cs.illinois.edu/Pubs/20-TACO-Inter.pdf#page=15'
new('','関連研究','',
    'Elvingerらは、別のカーネルが共有L2を使うと、繰り返し読むデータが追い出され、DRAMからの再読み出しが必要になると説明しています。H100のSMをGCで64基と68基に分けても、L2は共有されます。各入力16 MBのとき、2本のコピー処理の入出力は計64 MBで、L2の50 MBを超えました。片方の所要時間は単独時の2.15倍です。図3のL2ヒット率は単独時の値です。詳細はP36〜41に示します。\n'
    '対策の一つは、再利用するデータをL2に残すことです。Mascareñas Gonzálezらは、Jetson AGX Orinで他のカーネルと同時に実行する2次元畳み込みに8 SMを使い、データをL2に優先的に残す設定で平均実行時間が設定なしに比べて13.24%短縮したと報告しました。\n'
    'もう一つは再利用までの間隔を短くすることです。Huzaifaらはカーネル間でスレッドブロックの実行順を反転させ、直前のカーネルで最後に処理したデータを早く使うFlipを提案しました。GPU-largeのシミュレーションでは、各カーネルで同じ順に実行するResetに比べてL2ヒット率が0%から29%に上がり、実行時間が23%短縮しました。これはブロックの順序に関する結果で、依存タスクのストリーム配置は本研究で検証します。\n'
    'NVIDIAはGCで重要なカーネルに8 SMを確保し、優先度だけを上げた場合に比べて応答時間を140 µsから7 µsに短縮しました。これはSMの空き待ちを減らした例です。本研究では、補助側のSM数を制限すれば、一度に動くブロックの上限が下がり、共有L2に流入する別のデータが減ると考えました。親子を続けて配置すれば、親の出力が追い出される前に子が読み出せる可能性があります。\n'
    '各研究は対象と比較条件が異なり、数値を直接比較できません。本研究では、二つの効果をそれぞれ切り分け、両方を組み合わせたときに依存タスク全体が速くなるかを調べます。\n\n'
    +STUDY_REF+'\n'+STUDY_URL+'\n'
    'Mascareñas González et al., Exploring iGPU Memory Interference Response to L2 Cache Locking, WCET 2023, §4.2, Fig. 6b.\n'+lock_url+'\n'
    'Huzaifa et al., Inter-kernel Reuse-aware Thread Block Scheduling, ACM TACO 17(3), 2020, §6.1, Fig. 4.\n'+reuse_url+'\n'
    'Perelygin et al., Control How Your GPU Shares Work with Green Contexts, NVIDIA, 2026, Table 1.\n'+gc_demo_url,device='')
related=[
    (STUDY_URL, 'Elvingerら（2025）は、L2競合でデータが追い出され、DRAMからの読み直しが増えると指摘した。'),
    (lock_url, 'Mascareñas Gonzálezら（2023）は、再利用するデータをL2に優先的に残すことで、',
     '他のカーネルと同時に実行した2次元畳み込みの平均実行時間を13.24%短縮できると示した。'),
    (reuse_url, 'また、Huzaifaら（2020）は、前のカーネルの出力を早く再利用するようブロックの実行順を変えた。',
     'GPU-largeのシミュレーションでは、L2ヒット率が0%から29%に上がり、実行時間が23%短縮した。'),
    (None, 'Green Context（GC）を用いると、カーネルが使用できるSMの数を実行前に指定できる。'),
    (gc_demo_url, 'NVIDIA（2026）はGCで重要なカーネル専用に8基のSMを確保し、SMの空き待ちを減らした。',
     'その結果、応答時間は、優先度だけを上げた場合の140 µsから7 µsに短縮した。'),
    (None, 'ただし、これらの研究では依存タスクの配置とGCによるSM配分を組み合わせた効果は未検証である。'),
    (None, '本研究では、両方を実行前に決めるスケジューラを提案し、既存手法と実行時間を比べる。')]
pages[-1]['refs']={first:url for url,first,*_ in related if url}
y=98
for _,first,*continuation in related:
    bullet(y,first)
    for line in continuation:
        y+=27
        txt(64,y,854,27,line,BODY,I)
        assert pages[-1]['shapes'][-1][6]==BODY,line
    y+=45

# 05 研究目的と2つの課題
new('','研究目的と2つの課題','',
    '目的は、単一GPUで依存タスク全体の実行時間を短縮することです。ここでいう全体の実行時間は、最初のタスクの開始から最後のタスクの完了までの時間です。\n'
    '課題1は、GCを共有する補助ストリームが使えるSM数をどう決めるかです。少なすぎると並列性が低下し、多すぎると共有L2で再利用したいデータが追い出される可能性があります。\n'
    '課題2は、GCを使うときに、どのタスクをどのストリームに割り当て、どの順に投入するかです。依存関係と重要度に基づく規則を、同じSM配分のもとで既存の規則と比較します。',device='')
bullet(98,'本研究の目的は、単一GPUで依存タスク全体の実行時間を短縮することである。',h=32,c=N,b=True)
bullet(153,'依存関係と重要度に基づくストリーム割当てと、GCによるSM配分を実行前に決める。',h=32)
bullet(191,'再利用するデータをL2に残し、ヒット率を高めることで、DRAMからの読み直しを減らす。',h=32)
for y,number,first,second in [
    (258,1,'どのようなSM配分スケジューラが実行時間の短縮に有効かを明らかにする。',
     '並列性を保ちながらL2の競合を抑えるには、補助側に何基のSMを割り当てればよいか。'),
    (363,2,'GCを用いる場合に、どのようなタスク配分スケジューラが有効かを明らかにする。',
     '依存関係と重要度に応じて、どのタスクをどのストリームに割り当て、どの順に投入するか。')]:
    bullet(y,f'課題{number}',w=88,h=32,c=N,b=True)
    txt(130,y,788,32,first,BODY,I)
    txt(130,y+35,788,32,second,BODY,I)
assert all(m[6]==BODY for m in pages[-1]['shapes'] if m[0]=='text' and 90<m[2]<500)

# 06–23 Independent full-width sweep. Never use the profiled minimum to choose SMs.
from statistics import geometric_mean as geom,mean as avg
def sweep_data(file):
    return read('../frontier/'+file+'.csv')
copies={(int(z['mib']),z['mode']):{k:float(v) for k,v in z.items() if k not in ('mib','mode')} for z in sweep_data('copy_summary')}
demouth='https://developer.nvidia.com/blog/cuda-pro-tip-minimize-the-tail-effect/'
def cite_bullet(y,caption,url):
    bullet(y,caption)
    pages[-1].setdefault('refs',{})[caption]=url
def task1(topic,title,subtitle,notes):
    new('課題 1   /   '+topic,title,subtitle,notes)

geometry=read('../block_validation/repeat/layers.csv')
layers=sweep_data('layers')
def predicted(job,w):
    rows=[]
    for z in layers:
        if z['job']!=job:continue
        r,a,b=[int(z[k]) for k in ('resident','aux_blocks','total_blocks')]
        u=(a+w*r-1)//(w*r)
        v=(b+114*r-1)//(114*r)
        rows.append((u,v,max(u,v)))
    return (*rows[0][:2],sum(z[2] for z in rows))
def numeric(z,strings):
    return {k:v if k in strings else float(v) for k,v in z.items()}
front={r['job']:numeric(r,('job',)) for r in sweep_data('comparison')}
total={(r['group'],r['method']):numeric(r,('group','method')) for r in sweep_data('summary')}
arms=[('serial','逐次実行'),('hlf','HLFNET単体'),('fixed','HLFNET＋固定56 SM'),('selected','HLFNET＋提案配分')]
sweep_rows={(r['job'],r['source']):numeric(r,('job','source')) for r in sweep_data('measurements')}
assert len(front)==63 and len(sweep_rows)==1008 and sum(r['chosen_sm']==64 for r in front.values())==10
for j,r in front.items():
    assert all(predicted(j,w)[2]==r['estimate'+str(w)] for w in (56,64))
s_all=total['all','selected']
s_base=total['all','hlf']
s_fixed=total['all','fixed']
s_int={r['reference']:r for r in sweep_data('intervals')}
def interval(k):
    lo=s_int[k]['saving_low'];hi=s_int[k]['saving_high']
    return f(lo)+'〜'+pct(hi)

def slowdown(s):return copies[s,'parallel']['a_us']/copies[s,'A']['a_us']

# 06 Two independent FP32 matrix additions. Only B is limited.
ncc=front['pipeline']
def nc(w):return sweep_rows['pipeline','hlf'+str(w)]
res=int(next(z for z in layers if z['job']=='pipeline' and z['depth']=='0')['resident'])
assert res==8
# Separate experiment: identical input and 32 passes, including single-kernel controls.
boundary={(int(r['a']),int(r['b_blocks']),int(r['b_sm'])):
          {k:float(v) for k,v in r.items() if v} for r in read('../matrix_add/boundary/summary.csv')}
assert len(boundary)==14
solo_a=boundary[1,0,0]
free,limit64,limit56,narrow=[boundary[1,512,w] for w in (0,64,56,8)]
assert len({z['instructions'] for z in (free,limit64,limit56,narrow)})==1
def change_pct(old,new,field='total_us'):
    return 100*(new[field]/old[field]-1)
liang_url='https://ceca.pku.edu.cn/media/lw/9bc854b82f958a68eaf46f6995256d1c.pdf#page=3'
occupancy_url='https://docs.nvidia.com/nsight-compute/ProfilingGuide/'
paver_url='https://www.cs.ucr.edu/~dtrip003/publication/Website_PAVER_TACO2021_CameraReady.pdf#page=1'
heft_url='https://www.iccs-meeting.org/archive/iccs2020/papers/121370008.pdf#page=7'
task1('SM配分','課題1 / 目的',None,
    '課題1では、タスクのストリーム割当てと投入順をそろえ、SM配分の違いが、最初のタスクの開始から最後のタスクの完了までの時間にどう影響するかを調べます。\n'
    '同じカーネルを実行する場合、使用できるSM数と1 SMあたりの同時常駐可能ブロック数の積が、一度に常駐できるブロック数の上限です。実際に動く数は起動ブロック数や他の処理による資源の使用状況にも左右されます。\n'
    'Liangらは、SMを増やしたときに性能が飽和する点がカーネルごとに異なることを示しました。Tripathyらは、並列に動くスレッドが増えるほど、各スレッドが実質的に使えるキャッシュ容量が減り、データの追い出しが起きやすくなると指摘しました。\n'
    'Elvingerらの実験では、H100上で64 SMと68 SMに分けた2本のコピー処理を同時に実行しました。入力が各16 MBのとき、入出力は計64 MBとなり、共有L2の50 MBを超えました。片方の処理時間は単独時の2.15倍でした。補助側のSM数を減らすとL2競合が緩和するかは、今回検証する仮説です。\n'
    '例えば、タスクCがAとBの出力を両方使う場合、CはAとBの両方が完了するまで開始できません。Aを速くしてもBの完了が遅れると、Cの開始が遅れ、全体の時間が延びる場合があります。そこで、必要な並列性を確保し、L2競合を抑え、後続タスクの開始を遅らせないようにSMを割り当てることを目指します。\n'
    'P8〜10の基礎実験では、依存タスク全体の評価に先立ち、独立した行列加算AとBでSM制限の影響を調べます。通常側Aは全114 SMを利用でき、補助側Bと同じSMも使えます。P8〜9ではBをGCなし、64、56、8 SMの4条件で比較し、P10ではB単独で起動ブロック数を変えます。\n'
    'AとBは別々の2,048 × 2,048要素の単精度行列を使います。それぞれ同じ入力2枚を読み、同じ位置の値を足し、結果を出力先に上書きする処理を32回繰り返します。P8〜9では各512ブロック、1ブロック256スレッドです。共通イベントで待機を解除し、先に始まった方の開始から両方の完了までを測ります。\n'
    '時間はCUDAイベント52試行、L2とDRAMはNsight Computeのapp-rangeで6試行、ブロック開始時刻は診断用カーネルで24試行のそれぞれ中央値です。転送、GC作成と破棄、開始前の待機は時間から除きました。\n\n'
    'NVIDIA, Nsight Compute Profiling Guide, Waves.\n'+occupancy_url+'\n'
    'Liang et al., Efficient GPU Spatial-Temporal Multitasking, IEEE TPDS 26(3), 2015, Fig. 1.\n'+liang_url+'\n'
    'Tripathy et al., PAVER: Locality Graph-based Thread Block Scheduling for GPUs, Abstract.\n'+paver_url+'\n'
    +STUDY_REF+'\n'+STUDY_URL+'\n'
    'An Efficient New Static Scheduling Heuristic for Accelerated Architectures, ICCS 2020, Eq. (4).\n'+heft_url)
bullet(96,'課題1では、単一GPUで依存タスク全体の実行時間を短縮するSM配分手法を明らかにする。')
cite_bullet(140,'同時常駐できるブロック数の上限は、使用可能なSM数と1 SMあたりの常駐上限の積で決まる。',occupancy_url)
cite_bullet(184,'Liangら（2015）は、SM数を増やしたときに性能が飽和する点はカーネルごとに異なると示した。',liang_url)
cite_bullet(228,'Tripathyらは、並列に動くスレッドが増えると、各スレッドが使えるキャッシュ容量が減り、',paver_url)
txt(64,255,854,27,'再利用するデータがキャッシュから追い出されやすくなると指摘した。',BODY)
cite_bullet(299,'Elvingerら（2025）は、GCでSMを分けても共有L2で競合が起きることを示した。',STUDY_URL)
txt(64,326,854,27,'H100でコピー処理を2本同時に実行すると、片方の実行時間は最大で単独時の2.15倍になった。',BODY)
cite_bullet(370,'後続タスクは、必要なデータを出力する先行タスクがすべて完了するまで開始できない。',heft_url)
box(LEFT,415,CONTENT,1,L)
bullet(428,'したがって、依存タスク全体の実行時間を短縮するには、各カーネルに必要な並列性を確保し、',c=N,b=True)
txt(64,457,854,27,'L2の競合を抑えながら、後続タスクの開始遅延を最小限にするSM配分手法が必要である。',BODY,N,1)
assert all(m[6]==BODY for m in pages[-1]['shapes'] if m[0]=='text' and 90<m[2]<500)

# 07 Accepted review slide. Keep the following experiments in sequence.
def existing_sm_methods():
    rows=[
        ('STM','Liangら（2015）',
        'カーネルごとの実行時間とメモリ帯域の使用量を事前に測る。',
        '帯域の競合による遅れを見積もり、同時に動かすカーネルの組とSM数を決める。',
        'https://ceca.pku.edu.cn/media/lw/9bc854b82f958a68eaf46f6995256d1c.pdf#page=4',
        'Efficient GPU Spatial-Temporal Multitasking, IEEE TPDS, 2015, §3.'),
        ('Themis','Zhaoら（2019）',
        '共有L2とメモリ帯域の競合が、それぞれ処理をどれだけ遅らせるかを予測する。',
        '各アプリケーションに必要な性能を保つため、実行中にSM数を調整する。',
        'https://www.cs.sjtu.edu.cn/~leng-jw/resources/Files/wzhao_ipdps19.pdf',
        'Themis: Predicting and Reining in Application-level Slowdown on Spatial Multitasking GPUs, IPDPS, 2019, §V–VII.'),
        ('SPSRR','Zhangら（2025）',
        '実行前にGPUの中間命令（PTX）を解析し、必要な記憶資源の量を求める。',
        '各カーネルの要求量からSMの配分比を決め、実行中にも配分を調整する。',
        'https://doi.org/10.1016/j.jpdc.2025.105158',
        'SPSRR: An Effective Streaming Multiprocessor Partitioning Based on On-chip Storage Resource Requirement of Kernels, JPDC, 2025. 公開抄録とHighlightsを参照。'),
        ('PD-Flow','Yuら（2026）',
        'L2の容量とデータの流入速度から、データがL2に残る時間を見積もる。',
        'DRAMからの再読み出しも含めて実行時間を予測し、最短の方法を選ぶ。',
        'https://arxiv.org/html/2612.10676v1#S5.SS2.SSS2',
        'PD-Flow: Turning Parallel Dataflows into Kernel Holobionts for Unified Multimodal Model Training, arXiv:2612.10676, §5.2.2–5.2.3. プレプリント。')]
    notes=('複数のカーネルが同時に動くとき、何を手がかりに資源の競合を判断するかに注目します。\n'
        'STMはカーネルの組合せとSM数を決めます。Themisは複数のアプリケーションを対象に、共有L2とメモリ帯域への負荷を区別し、学習モデルと実行中の統計を使って性能低下を予測します。\n'
        'SPSRRでは、実行前の命令解析から各カーネルが必要とするオンチップ記憶資源の量を見積もります。\n'
        'PD-Flowはマルチモーダル学習における演算対を対象とします。次のブロックが同じデータを使うまでにデータがL2から追い出されると、DRAMからの読み直しが必要です。その遅れも含めて並列実行の候補を比較します。GPUごとの計測でモデルを補正します。\n\n'
        +'\n\n'.join(name+'　'+author+'\n'+ref+'\n'+url for name,author,_,_,url,ref in rows))
    new('課題 1   /   SM配分とL2キャッシュの競合','課題1 / 既存手法',None,notes,device='PD-Flowはプレプリント')
    bullet(94,'複数のカーネルを同時に動かすとき、既存手法は何を基準にSM配分や実行方法を決めるのか。',c=N,b=True)
    p=pages[-1]
    p['refs']={}
    for i,(name,author,a,b,link,_) in enumerate(rows):
        y=145+i*72
        if i:box(LEFT,y-9,CONTENT,0.8,L)
        box(LEFT,y+10,6,6,RED)
        txt(64,y,163,27,name,BODY,N,1)
        txt(64,y+27,163,27,author,BODY,G)
        p['refs'][name]=link
        txt(233,y,685,27,a,BODY)
        txt(233,y+27,685,27,b,BODY)
    takeaway('配分の判断材料は、各カーネルが必要とする資源の量や、同時実行時の競合による遅れである。',y=433)
    assert all(z[6]==BODY for z in p['shapes'] if z[0]=='text' and 90<z[2]<500)
existing_sm_methods()

# 08 Control for co-execution by measuring A alone. The L2 counters cover both kernels.
task1('行列加算   /   L2の競合','課題1 / 検証①　BのSM制限でL2のミスは減るか',
    'Aを単独で動かしたときと、Bを同時に動かしたときで、同じ加算Aにかかる時間を比べた。',
    'AとBは別の入力を使用します。GCなしで並行実行すると、A単独よりAの時間が延びます。通常側Aを変えずにBだけを64 SMに制限し、その差が縮まるかを調べました。棒はAの時間で、全体時間は下の表に示します。全体時間と各タスクの時間を別々に集計しています。\n'
    '表のL2ヒット率は読み書きなどを含む全検索セクタのヒット数を検索数で割った値です。読み出しミスは読み出しに限ったミスセクタ数です。両指標の分母は異なります。Nsight Computeの集計範囲はAとBの両方で、A単体のミス数は切り分けていません。\n'
    f'Bを64 SMにすると全体のL2読み出しミスが{pct(-change_pct(free,limit64,"read_misses"))}減少し、Aの時間も短くなりました。L2の競合緩和と整合する結果ですが、実際の追い出し回数やメモリ帯域の変化による寄与は分離していません。')
for i,(cap,z,c) in enumerate([('A単独',solo_a,B),('A＋B　GCなし',free,N),('A＋B　Bを64 SMに制限',limit64,T)]):
    y=135+32*i
    txt(42,y,230,31,cap,17,c,1)
    box(276,y+7,486*z['a_us']/1650,17,c)
    txt(761,y,157,31,f'A  {z["a_us"]:,.2f} µs',17,c,1,'r')
bullet(238,'次に、AとBを並行実行した2条件で、両方を合わせたL2の利用状況と全体の時間を比べた。')
table(42,276,[119,134,234,189,200],
      ['Bの設定','L2ヒット率','L2読出ミス（百万セクタ）','DRAM読出量（MB）','全体の時間（µs）'],
      [[name,pct(r['l2_pct']),f(r['read_misses']/1e6),f'{r["read_MB"]:,.2f}',f'{r["total_us"]:,.2f}']
       for name,r in [('GCなし',free),('64 SM',limit64)]],35,17,accent=tuple((2,j) for j in range(5)))
bullet(389,f'Bを64 SMに制限すると、L2ヒット率が{f(limit64["l2_pct"]-free["l2_pct"])}ポイント上がり、DRAM読み出し量が{pct(-change_pct(free,limit64,"read_MB"))}減った。')
takeaway(f'GCなしの並行実行に比べ、Aの時間は{pct(-change_pct(free,limit64,"a_us"))}、全体の時間は{pct(-change_pct(free,limit64))}短縮した。',
         'L2の競合が緩和した可能性がある。さらにBのSM数を減らせば、全体の時間も短くなるだろうか。')

# 09 Keep the workload fixed while reducing the width granted to B.
task1('行列加算   /   並列性の低下','課題1 / 検証②　SMを絞りすぎるとBの完了が遅れる',
    'Bの512ブロックを同時常駐上限（SM数 × 8個）で割り、切り上げて必要回数を見積もった。',
    'P8の64 SMを基準に、56 SMと8 SMに絞った場合を比較します。AとBはそれぞれ512ブロックです。Bだけの必要回数は、512を同時常駐上限で割って切り上げます。容量から見た下限で、AとSMを共有するとさらに遅れることがあります。\n'
    'BのSM数を8に絞ると、Bは少なくとも8回分の容量が必要になります。AとBを合わせた1 SMあたりの累計ブロック数の最大値は、64 SMと8 SMでそれぞれ14.5個と70個でした。各試行の最大値の中央値です。SMごとの稼働サイクル数の最大値も約293万から約520万に増えました。\n'
    '52ラウンドすべてで8 SMの全体時間は64 SMより長くなりました。L2とDRAMの値は両カーネルの合計範囲です。時間は開始から完了までの区間を個別に測ったもので、AとBの時間の和は全体時間とは一致しません。')
table(42,140,[108,151,135,140,173,169],
      ['BのSM数','同時常駐上限','Bの必要回数','L2ヒット率','DRAM読出（MB）','全体時間（µs）'],
      [[f'{w} SM',f'{r["b_capacity"]:g}個',f'{r["b_rounds"]:g}回分',pct(r['l2_pct']),f'{r["read_MB"]:,.2f}',f'{r["total_us"]:,.2f}']
       for w,r in [(64,limit64),(56,limit56),(8,narrow)]],33,17,hi=(3,),accent=((1,5),(3,3),(3,4)))
for i,(task,w,z,c) in enumerate([('A',64,limit64,B),('A',8,narrow,B),('B',64,limit64,T),('B',8,narrow,A)]):
    y=282+i*30+(5 if i>=2 else 0)
    val=z[task.lower()+'_us']
    txt(42,y,218,29,f'加算{task}（Bは{w} SM）',17,c,1)
    box(263,y+6,509*val/3100,17,c)
    txt(778,y,140,29,f'{val:,.2f} µs',17,c,1,'r')
takeaway(f'64 SMから8 SMに絞ると、L2ヒット率は{f(narrow["l2_pct"]-limit64["l2_pct"])}ポイント上がったが、全体の時間は{pct(change_pct(limit64,narrow))}延びた。',
         'Aが早く終わっても、Bの並列性が下がり、Bの完了が遅れた。次にブロックの開始時刻を調べる。')

# 10 Separate the residency boundary from interference with A.
fit_b,extra_b=boundary[0,448,56],boundary[0,449,56]
fit_ab,extra_ab=boundary[1,448,56],boundary[1,449,56]
task1('行列加算   /   ブロックの開始時刻','課題1 / 追加検証　同時常駐の上限を超えると何が起きるか',
    'Bだけを56 SMで実行した。同時に置けるのは最大56 × 8 ＝ 448ブロックである。',
    'Bの入力、要素数、32回の反復、1ブロックあたり256スレッドを固定しました。総加算回数は同じです。起動ブロック数を変えると各スレッドの担当要素やメモリアクセスの順序も変わります。B単独での測定が表の対象です。\n'
    '開始時刻の差は、Bで最初に開始したブロックと最後に開始したブロックの時刻の差です。診断用カーネル内で各ブロックの先頭スレッドがglobaltimerを読み、24試行の中央値を集計しました。両カーネルで常駐上限8個を確認しました。開始の差はキュー滞在時間や全体への加算時間そのものではありません。\n'
    '448個と449個では、最初のブロックが終了した後に開始する個数は全24試行でそれぞれ0個と1個でした。B単独の時間は52試行すべてで449個の方が長く、SMごとの最大稼働サイクル数は約183万から約215万に増えました。\n'
    f'Aも並行実行した別条件では、全体時間は{f(fit_ab["total_us"])} µsから{f(extra_ab["total_us"])} µsへ延びました。投入順別の差はA先行で{pct(change_pct(fit_ab,extra_ab,"first_A_us"))}、B先行で{pct(change_pct(fit_ab,extra_ab,"first_B_us"))}です。L2ヒット率も変わるので、時間差の全てを開始の遅れに帰属できません。\n'
    'P8〜9のようにブロック数を固定したままSM数を比較する際には、補助側とGPU全体で必要な容量の大きい方を採ります。全体の1,024個に対して114 SM × 8 ＝ 912枠です。56 SMと64 SMはともに全体で2回分となります。')
bullet(132,'加算の総量を保ってブロック数を変え、最初と最後のブロックの開始時刻の差を測った。')
table(42,174,[147,129,172,130,144,154],
      ['ブロック数','必要回数','開始の差（µs）','L2ヒット率','DRAM読出（MB）','Bの時間（µs）'],
      [[f'{count}個',f'{r["b_rounds"]:g}回分',f(r['start_span_us']),pct(r['l2_pct']),f'{r["read_MB"]:,.2f}',f'{r["total_us"]:,.2f}']
       for count in (440,448,449,456,512) for r in [boundary[0,count,56]]],
      33,17,hi=(3,),accent=((2,2),(5,3),(5,4),(5,5)),align='rrrrrr')
bullet(383,f'448個から449個に増やすと、最後の1個は他のブロックの終了を待ち、Bの時間は{pct(change_pct(fit_b,extra_b))}延びた。')
takeaway('一方、512個では開始が遅れるブロックがあっても、L2ヒット率が上がり、実行時間は最短だった。',
         'そこで、L2の競合を抑えつつ、ブロック数と同時常駐上限から並列性の低下を見積もる。')

# 11 State the allocation rule. Keep the worked example in the speaker notes.
matrix_scores={sm:max(boundary[1,512,sm][k] for k in ('b_rounds','gpu_rounds')) for sm in (56,64)}
matrix_choice=min(matrix_scores,key=lambda sm:(matrix_scores[sm],sm))
assert matrix_choice==56 and set(matrix_scores.values())=={2}
task1('SM配分','課題1 / 提案手法　GCによるSM配分',None,
    '加算Aは通常ストリームで全114 SMを使えます。GCで上限を決めるのは加算Bだけです。L2に同時に持ち込むデータを抑えるため、SM数の半分を目安にしています。8 SM刻みで57の前後にある56と64を候補とする設計で、全配分から最適な値を探すわけではありません。\n'
    'ブロック数はCUDA Graphに記録した起動設定から、1 SMあたりの同時常駐上限はCUDAの占有率APIから取得できます。実行時間やL2ヒット率を測ってから配分を選ぶ必要はありません。\n'
    'Bは512ブロックなので56 SMでは2回分、64 SMでは1回分です。AとBを合わせた1,024個はGPU全体の912枠に収まらず、どちらでも2回分です。各候補で大きい方を採ると同点なので56 SMを選びます。実測時間の小さな差まで予測することはできません。\n'
    '複数段の処理では、依存関係の段と1 SMあたりの常駐上限が同じタスクをまとめます。Bに相当する補助側の回数とGPU全体の回数の大きい方を組ごとに足し、合計が減る場合だけ64 SMにします。')
bullet(119,'提案手法では、L2キャッシュの競合を抑えながら、並列性を維持できるSM数を実行前に決める。')
bullet(195,'SM数を絞ると、L2ヒット率が上がっても、並列性が低下して全体の実行時間が延びることがある。')
bullet(271,'そこで、L2キャッシュへの同時アクセスの集中と、SM制限による並列性の低下を考慮する。')
bullet(347,'カーネルのブロック数と1 SMあたりの同時常駐可能ブロック数から、必要な処理回数を見積もる。')
bullet(423,'全体の推定処理回数が増えない範囲で、GCを使って補助タスクに割り当てるSM数を抑える。',c=N,b=True)

# 12 課題2 比較の根拠とアルゴリズム
new('課題 2   /   GCを用いたタスク配分','課題2 / 提案手法　重要度と依存関係によるストリーム割当て',
    '各タスクを1単位とし、終端までの最長段数を重要度とする。実行時間の事前計測は不要。',
    '比較対象には親のストリームを継ぐGPU向け規則、Nimble式、段数を用いる一般の静的配置規則を含めました。主な比較基準は、終端までの残り段数を優先するHLFNETです。提案方式はDAGだけで親子を優先できます。Webと疎行列では登録済みの入力のアドレス範囲を使う拡張も試し、それを除いた場合とも比較しました。')
for j,(cap,sub,rows) in enumerate([
 ('既存方式　HLFNET','終端までの残り段数を優先',[
 '実行可能な中で残り段数が多い順に選ぶ。','親の完了後、最も早く空く列に配置する。','同じ段数なら、タスクIDで順序が決まる。']),
 ('提案方式　依存辺を優先','親の直後に子を置ける組を優先',[
 '直前の計画段に親がいる列を優先する。','同点なら残り段数、ID、列番号で決める。','実行時には段ごとの一括同期を入れない。'])]):
    x=42+450*j
    block(x,143,426,41,cap,N if not j else T,W,18)
    box(x,184,426,154,LB if not j else LT)
    for i,t in enumerate([sub,*rows]):bullet(195+35*i,t,x+10,406,b=i==0)
bullet(354,'Web・疎行列の7件では、登録した入力の共有量に応じて最初の2タスクの投入順を変える。')
bullet(383,'この規則を含む提案と、依存辺だけで決める方式を分けて測定し、追加情報の効果を確かめる。')
takeaway('HLFNETを主な比較基準にし、GPU向けの親継承方式やNimble式とも比べる。','入力ごとにHLFNETが選ぶ56か64 SMにそろえ、依存辺からデータの受け渡しを推定する。')
# 13
new('課題 2   /   アプローチの具体例','依存辺を手がかりに、親の直後に子を配置する',
    'NCCの各列の先頭3タスクを示す。数字は画像群の番号。通常は1本で、補助4本が64 SMを共有。',
    'HLFNETは終端までの段数を優先し、最早の空き枠へ配置します。提案では直前の計画段で同じ列に親がいる組を優先し、同点なら残り段数、ID、列番号の順に決めます。図の横幅は実行時間ではありません。')
plans=read('../block_validation/repeat/plans.csv')
for j,method in enumerate(['hlf','proposed']):
    x=42+j*450
    plan=next(r['steps'] for r in plans if r['job']=='pipeline' and r['method']==method and r['sm']=='64')
    lanes=[[] for i in range(5)]
    for z in plan.strip('/').split('/'):
        task,lane=map(int,z.split('.'));lanes[lane].append(task)
    block(x,141,426,36,['HLFNET　残り段数を優先','提案　親子の連続を優先'][j],N if not j else T,W,17)
    for s,lane in enumerate(lanes):
        y=186+s*37
        txt(x,y,81,32,f'列 {s}'+(' 通常' if s==0 else ' 補助'),14,G,1)
        for q,t in enumerate(lane[:3]):
            group=t%8
            title=['横ぼかし','縦ぼかし','鮮鋭化'][t//8]+' '+str(group)
            block(x+84+q*115,y,110,32,title,LA if not group else LB if not j else LT,A if not group else N if not j else T,14)
    txt(x,372,426,32,'同じ列で連続する親子　'+['0 / 16 辺','16 / 16 辺'][j],18,A if j else G,1,'c')
takeaway('画像群0では、横ぼかしの直後に同じ列で縦ぼかしを実行する。','前処理の全16辺で親子が連続した。L2ヒット率が上がり、時間も短くなるかを調べる。')

# 14 Hold the HLFNET placement fixed. Show one real workload per decision.
web_case,mt_case=front['BerkStan'],front['tm_l']
assert web_case['chosen_sm']==64 and mt_case['chosen_sm']==56
task1('実アプリケーション   /   4方式の比較','課題1 / 評価　Webのリンク集計と英独翻訳の出力採点',
    '並列3方式はHLFNETのタスク配置と投入順をそろえ、GCの有無と補助側のSM数だけを変えた。',
    '全63条件から、64 SMを選ぶ例と56 SMを選ぶ例を1件ずつ示します。WebはSNAPのweb-BerkStanを用いたリンク集計です。英独翻訳はMulti30Kの参照訳をOPUS-MTで採点する際のCTranslate2の確率変換と採点（152、72、32行）です。翻訳全体の推論時間は含みません。\n'
    '左列の矢印は56 SMから64 SMに変えた場合の推定回数です。棒の長さは各処理の逐次実行を基準とします。並列3方式は同じタスク配置と投入順です。HLFNET単体はGCなし、固定と提案は補助ストリームが1つのGCを共有します。翻訳の固定と提案は同一の計画なので同じ測定値を使っています。\n'
    f'Webは固定56 SMから64 SMに増やすとL2ヒット率がわずかに下がっても、時間は{pct(web_case["saving_vs_fixed_pct"])}短縮しました。翻訳ではSM数を増やす理由がなく、56 SMを維持しました。GCなしと比べると、両方でL2ヒット率が上がりDRAM読み出し量が減りました。L2改善だけの寄与時間は分離していません。\n'
    f'評価用の14配分中の最短時間との差は、Webが{pct(web_case["gap_pct"])}、翻訳が{pct(mt_case["gap_pct"])}です。選択には実測値を使っていません。計算過程はP18、全63条件の集計はP19以降です。\n'
    'GPU時間はCUDAイベント51回の中央値で、計画・転送・GC作成と破棄を除きます。L2は全検索セクタのヒット率、DRAMは読み出し量です。Nsight Computeのapp-rangeで別計測した3回の中央値です。')
for x,w,title in [(42,176,'処理と推定回数'),(218,210,'比較方式'),(428,220,'GPU時間（µs）'),(648,114,'L2ヒット率'),(762,156,'DRAM読出（MB）')]:
    block(x,135,w,32,title,N,W,16)
for group,(app_label,desc,r) in enumerate([('web-BerkStan','リンク集計',web_case),('OPUS-MT','英独翻訳の出力採点',mt_case)]):
    top_y=167+group*111
    box(42,top_y,176,108,LB)
    for j,t in enumerate([app_label,desc,f'{r["estimate56"]:,.0f} → {r["estimate64"]:,.0f}回分']):
        txt(44,top_y+12+28*j,172,28,t,17,N if j!=2 else A,j!=1,'c')
    for i,(k,name) in enumerate(arms):
        y=top_y+i*27
        c=[B,N,T,A][i]
        box(218,y,700,27,LA if i==3 else LB if i==1 else W)
        txt(228,y,199,27,f'HLFNET＋提案{int(r["chosen_sm"])} SM' if k=='selected' else 'HLFNET単体（GCなし）' if k=='hlf' else name,17,c,1)
        val=r[k+'_us']
        box(433,y+7,118*val/r['serial_us'],13,c)
        txt(552,y,87,27,f(val),17,c,1,'r')
        for x,w,key in [(648,114,'l2_pct'),(762,156,'read_MB')]:
            best=r[k+'_'+key]==(max if key=='l2_pct' else min)(r[q+'_'+key] for q,_ in arms)
            txt(x+4,y,w-20,27,(pct if key=='l2_pct' else f)(r[k+'_'+key]),17,T if best else I,best,'r')
bullet(391,'矢印は56 SMと64 SMの推定回数を示す。棒の長さは各処理の逐次実行を基準とする。')
takeaway(f'リンク集計では64 SMを選び、HLFNET単体から{pct(web_case["saving_vs_hlf_pct"])}、56 SM固定から{pct(web_case["saving_vs_fixed_pct"])}短縮した。',
         f'翻訳の出力採点では56 SMを選び、HLFNET単体から{pct(mt_case["saving_vs_hlf_pct"])}短縮した。固定配分と同じ結果である。')

# 15 One kernel vs itself. Never divide a two-kernel makespan by one kernel's time.
task1('補足実験   /   先行研究の再現   /   A単独とA・B同時の比較',f'各16 MiBで同時実行すると、コピーAの時間は単独時の{slowdown(16):.2f}倍',
    'AとBは独立した処理。各自の入力を読み、出力に書く処理を同じ領域に対して32回繰り返す。',
    STUDY_REF+'\n'+STUDY_URL+'\n論文ではH100 NVL、64 / 68 SM、入力16 MBで2.15倍と報告しています。今回はH100 PCIeで56 / 58 SM、各SMに1ブロック、1ブロック1,024スレッド。各ブロックが担当部分を32回コピーし、L1を経由しない命令を使いました。\n'
    '条件を変えた追試で、3サイズにおける傾向を比較します。Aのみと同時実行時でAのGCとブロック数は共通です。CUDAイベントで各51回測った中央値の比です。')
for idx,letter in enumerate('AB'):
    y=139+46*idx
    block(42,y,157,36,letter+['　56 SM','　58 SM'][idx],N if not idx else T,W)
    for k,(x,w,text) in enumerate([(231,184,'入力'+['X','Y'][idx]+'を読む'),(447,195,'出力'+letter+'に書く'),(674,244,'同じ領域で計32回')]):
        arrow(x-32,y+2)
        block(x,y,w,36,text,LB if not idx else LT,I)
table(42,242,[143,152,182,203,196],['入力 / 本','2本の入出力','A単独 (µs)','同時のA (µs)','同時 ÷ 単独'],
      [[f'{s} MiB',f'{4*s} MiB',f(copies[s,'A']['a_us']),f(copies[s,'parallel']['a_us']),f(slowdown(s))+'倍'] for s in [8,16,28]],36,17,hi=(2,))
cite_bullet(392,'Elvingerら（SoCC 2025、図3）はH100 NVLを64 / 68 SMに分け、各16 MBで2.15倍と報告した。',STUDY_URL)
takeaway('3サイズのうち、単独時にL2に収まり、同時には収まらない各16 MiBで遅れが最大になった。',
         'GPUと配分が異なるため倍率は一致しない。ここではAだけの時間を比較した。')

# 16 Matched work for traffic and makespan.
cs,cp=copies[16,'serial'],copies[16,'parallel']
task1('補足実験   /   2本を完了するまでの時間',f'各16 MiBの同時実行ではDRAM読み出し量が逐次の{cp["read_MB"]/cs["read_MB"]:.1f}倍',
    '両条件ともAとBを各32回コピーする。Aは56 SM、Bは58 SMに固定し、実行順だけを変えた。',
    'AとBの入出力はそれぞれ32 MiB、合計64 MiBです。GPUが報告したL2は52,428,800バイトです。容量を超えた14 MiBは追い出し量の実測値ではありません。測定の前に128 MiBを別領域へ書き込みました。\n'
    '時間はCUDAイベント51回の中央値です。読み出しセクタのヒット率とDRAM読出バイト数はNsight Computeのapp-rangeで各3回の中央値を取りました。AとBを合わせた範囲を測りました。')
for i,(text,w) in enumerate([('Aの入出力　32 MiB',384),('Bの入出力　32 MiB',384)]):
    block(96+384*i,157,w,41,text,[N,T][i],W)
block(96,202,600,39,'共有L2　50 MiB',LB,N)
block(696,202,168,39,'超過　14 MiB',LA,A)
table(42,263,[240,196,222,218],['実行順','L2読出ヒット率','DRAM読出量 (MB)','全体時間 (µs)'],
      [[name,pct(r['read_l2']),f(r['read_MB']),f(r['total_us'])] for name,r in [('逐次　A → B',cs),('同時　A と B',cp)]],38,17,accent=((1,1),(1,2),(1,3)))
bullet(388,'時間は51回、Nsight Computeの値は別計測3回の中央値。L2は読み出しだけを集計した。')
takeaway(f'同時実行で2本の完了までの時間が{100*(cp["total_us"]/cs["total_us"]-1):.2f}%延びた。SMを分けても、共有L2で競合が起こり得る。',
         'そこで、補助側のSM数を制限し、一度にL2へ読み込むデータ量を抑える。')

# 17 A separate, traced run of the same 32-pass workload, holding the SM count fixed.
trace={z['config']:z for z in read('../../copy_interference/block_compare/summary.csv') if z['mib']=='16'}
late,fit=trace['split114'],trace['split112']
assert (late['trace_a_late_min'],late['trace_a_late_max'],fit['trace_a_late_max'])==('2','2','0')
task1('補足実験   /   並列性の制約   /   ブロックの開始待ち','56 SMで114ブロックを起動すると、最後の2個が待つ',
    '各16 MiBを32回コピーする別試験。Aは56 SM、Bは58 SMのまま、両方の起動数を変えた。',
    'ブロック数の影響を切り分けるために、保存済みの開始時刻の診断実験を使いました。コピーは1ブロック1,024スレッド、1 SMに最大2個です。Aでは先頭のブロックが終わった後に開始した個数を11試行で数えました。通常の実行時間は計時用命令を入れずに各51回測定した中央値です。\n'
    '下図はAの常駐上限を示す模式図で、実行時間を表しません。112個の場合も総バイト数は一定で、1ブロックの担当範囲は変わります。\nJulien Demouth, CUDA Pro Tip: Minimize the Tail Effect. '+demouth)
bullet(137,'Aの常駐上限は、56 SM × 2ブロック ＝ 112個。各ブロックは1,024スレッド。')
for idx,(n,z) in enumerate([(114,late),(112,fit)]):
    y=187+65*idx
    txt(42,y,140,42,f'Aに{n}個',18,N,1)
    box(174,y+4,403,34,T)
    txt(174,y,403,42,'同時に常駐できるのは最大112個',18,W,1,'c')
    block(595,y+4,127,34,'2個が待つ' if not idx else '待ちなし',LA if not idx else LT,A if not idx else T)
    txt(732,y,186,42,f(z['total_us'])+' µs',18,I,1,'r')
bullet(315,'右端は2本の完了時間。11試行とも、Aで遅れて開始したブロックは2個から0個に減った。')
cite_bullet(365,'Demouth（NVIDIA）は、最後に少数のブロックだけが残るとGPUの利用率が下がると説明した。',demouth)
takeaway(f'同じデータを各112個に分担し直すと、全体時間は{100*(1-float(fit["total_us"])/float(late["total_us"])):.2f}%短縮した。詳細は付録のP45〜46。',
         '実アプリではブロック数を変えず、起動数に合わせて補助側のSM数を選ぶ。')

# 18 Apply the matrix-addition rule to the two workloads on P14.
task1('配分の計算例   /   HLFNETのタスク配置','リンク集計は64 SM、翻訳の出力採点は56 SMを選ぶ',
    'P14の2例で、行列加算のBに当たる補助側とGPU全体の必要回数を、処理の段ごとに比べる。',
    '依存関係の段と1 SMあたりの同時常駐上限が同じ処理をまとめ、各組で補助側と全体の必要回数の大きい方を採ります。表の右端はその値を全段にわたって足した合計です。合計は実行前の見積もりで、同期回数や実行時間を直接測った値ではありません。\n'
    'web-BerkStanの先頭段は補助側685,230ブロック、全体1,370,460ブロック、1 SMに最大8個です。続く2段は補助側に処理がなく、どちらの候補でも752回分と1回分です。\n'
    'OPUS-MTの先頭段は補助側104ブロック、全体256ブロックで、1 SMに最大2個です。補助側は56 SMで112個を収容できます。GPU全体は228個が上限なので2回分が必要です。次の段は両候補で1回分です。')
bullet(136,'リンク集計の先頭段は補助側が685,230ブロック、全体が1,370,460ブロック。1 SMに最大8個。')
bullet(172,'翻訳の出力採点の先頭段は補助側が104ブロック、全体が256ブロック。1 SMに最大2個。')
exrows=[]
for name,j in [('web-BerkStan','BerkStan'),('OPUS-MT','tm_l')]:
    for w in (56,64):
        u,v,tot=predicted(j,w)
        exrows.append([name,str(w),*[f'{n:,}回分' for n in (u,v,max(u,v),tot)]])
table(42,214,[166,83,153,158,165,151],['処理','SM数','先頭・補助側','先頭・全体','先頭の大きい方','全段の合計'],exrows,38,17,hi=(2,3))
takeaway('リンク集計は64 SMで先頭段が27回分減る。翻訳の出力採点は両候補で全段の合計が同じになる。',
         f'全{len(front)}条件にこの規則を適用すると、56 SMを選んだのは{sum(r["chosen_sm"]==56 for r in front.values())}条件、64 SMを選んだのは{sum(r["chosen_sm"]==64 for r in front.values())}条件だった。')

# 19 Summary across all inputs
task1('4方式の比較   /   全63条件',f'提案配分でHLFNET単体からGPU時間を{pct(s_all["saving_vs_hlf_pct"])}短縮',
    'Web・疎行列7件、画像2件、GPT-2が4件、CTranslate2が48件、EmbeddingBagが2件。',
    '各入力を等しく重み付けしています。速度と短縮率は入力ごとの比の幾何平均、L2ヒット率と読み出し量の表の値は条件ごとの算術平均です。DRAM削減率は入力ごとの比の幾何平均から求めるため、表の平均MBの比とは一致しません。\n'
    '短縮率の95%区間は同一入力内の51ラウンドを対応付けて5,000回復元抽出したものです。条件集合は固定し、未知のデータに対する区間ではありません。')
table(42,151,[245,141,157,150,183],['方式','逐次比','HLFNET比短縮','L2ヒット率','DRAM読出 (MB)'],
      [[name,f(r['speedup'],3)+'倍',pct(r['saving_vs_hlf_pct']) if k!='hlf' else '基準',pct(r['l2_pct']),f(r['mean_read_MB'])]
        for k,name in arms for r in [total['all',k]]],38,17,hi=(4,),
      accent=tuple((i,col) for col,key,fn in [(1,'speedup',max),(3,'l2_pct',max),(4,'mean_read_MB',min)]
                   for i,(k,_) in enumerate(arms,1) if total['all',k][key]==fn(total['all',a][key] for a,_ in arms)))
bullet(352,'表のL2は読み書きを含む全検索セクタのヒット率。L2と読出量は各条件の値の算術平均。')
bullet(385,f'HLFNET単体より{int(s_all["faster_hlf"])}条件で短縮。うち{int(s_all["triple"])}条件でL2も上がり、DRAM読出量も減った。')
takeaway(f'単体比でL2は平均{f(s_all["l2_pct"]-s_base["l2_pct"])}ポイント上がり、DRAM読出量は比の幾何平均で{pct(s_all["dram_saving_vs_hlf_pct"])}減った。',
         f'時間短縮率の95%区間は{interval("hlf")}。同じ63条件内の測定のばらつきを示す。')

# 20 All workloads, no favorable subset.
from revised import groups as study_groups
workloads=[('Webグラフ',study_groups['Web']),('工学系疎行列',study_groups['Matrix']),('NCC画像照合',['pipeline']),
           ('再帰ガウシアン',['gaussian']),('GPT-2 124M',study_groups['GPT2']),
           ('CTranslate2',study_groups['CT2']),('EmbeddingBag',['bag512','bag8192'])]
assert sorted(sum((js for _,js in workloads),[]))==sorted(front)
def family_ratio(js,k):return geom(front[j]['serial_us']/front[j][k+'_us'] for j in js)
task1('4方式の比較   /   処理別の逐次比','提案配分はWeb、工学系疎行列、NCC画像照合で単独最速',
    '各処理の逐次実行を1倍とする。緑はその行で最も速い方式。同じ配分を選んだ場合は値も同じ。',
    '全63条件を処理別に集計しました。各行は時間比の幾何平均です。WebはSNAP、工学系はSuiteSparseの行列を使います。NCC画像照合は合成画像の前処理と照合、再帰ガウシアンはKodak画像の処理、GPT-2とCTranslate2は出力処理のみです。EmbeddingBagは2種類の起動数を使った合成入力です。')
family_rows=[];best_cells=[]
for i,(name,js) in enumerate(workloads,1):
    ratios=[family_ratio(js,k) for k,_ in arms]
    family_rows.append([name,str(len(js)),*[f(x,3)+'倍' for x in ratios]])
    best_cells.extend((i,2+n) for n,x in enumerate(ratios) if x==max(ratios))
table(42,145,[200,78,118,144,166,170],['対象','条件数','逐次','HLFNET','＋固定56 SM','＋提案配分'],family_rows,33,16,accent=best_cells)
takeaway('GPT-2とCTranslate2では全52条件で56 SMを選び、固定配分と同じ結果になった。',
         '再帰ガウシアンはHLFNET単体が最速。EmbeddingBagは2条件の幾何平均で逐次が最速だった。')

# 21 Make the allocation tradeoff visible for every aligned width.
sm_list=list(range(8,113,8))
assert ncc['fastest_sm']==72 and max(sm_list,key=lambda w:nc(w)['l2_pct'])==8
task1('全14配分   /   NCC画像照合','NCCでL2ヒット率が最大なのは8 SM、時間が最短なのは72 SM',
    '補助側だけを8 SM刻みで変更した。オレンジは提案の64 SM、緑は時間が最短の72 SM。',
    '各段の棒は0を起点とします。GPU時間はマイクロ秒、DRAM読出量は10の6乗バイト単位です。L2は全検索セクタのヒット率です。8 SMでは同時常駐できるブロックの上限が小さく、キャッシュの再利用が増えても実行時間が延びる可能性があります。')
for row,(key,cap,unit,ceiling) in enumerate([('us','GPU時間','µs',3800),('l2_pct','L2ヒット率','%',75),('read_MB','DRAM読出','MB',1400)]):
    y=140+82*row
    txt(42,y+14,118,24,cap,16,N,1)
    txt(42,y+39,118,22,unit,15,G)
    box(158,y+73,760,1,L)
    for i,w in enumerate(sm_list):
        x=158+i*54.25
        c=A if w==64 else T if w==72 else B
        v=nc(w)[key];h=50*v/ceiling
        box(x+12,y+73-h,30,h,c)
        txt(x,y+52-h,54,21,f(v,1 if key=='l2_pct' else 0),14,c,1,'c')
        if row==2:txt(x,383,54,26,str(w),16,c,1,'c')
txt(42,383,118,26,'補助SM数',16,N,1)
takeaway(f'提案は{f(ncc["selected_us"])} µs、実測最短は{f(ncc["best_us"])} µs。差は{f(ncc["selected_us"]-ncc["best_us"])} µsで、最短より{pct(ncc["gap_pct"])}長い。',
         '8 SMでは並列性が限られ、80 SM以上ではDRAM読出量が増える。L2だけでは最速を選べない。')

# 22 Gap is always measured against the minimum for the same input.
def within(key,x):return sum(z[key]<=x for z in front.values())
worst=max(front.values(),key=lambda z:z['gap_pct'])
assert worst['job']=='tm_o'
held=100*(geom(1+z['holdout_gap_pct']/100 for z in front.values())-1)
task1('実測最速との差   /   全63条件',f'提案配分の実行時間は14配分中の最短より平均{pct(s_all["gap_pct"])}長い',
    '入力ごとに14配分の時間の中央値を比べた。最短との差は（選択した時間 ÷ 最短時間 − 1）× 100。',
    'ここでの最速はHLFNETのタスク配置を固定し、補助側の共有GCに8〜112 SMを8基刻みで与えた14通りの中で決めます。逐次とGCなしは最小値に含めません。平均は各入力の時間比の幾何平均です。\n'
    '同じ試行から最小を選ぶ偏りを確認するため、ラウンド番号0〜50のうち偶数の26回で最速配分を選び、奇数の25回で比較しました。未知の入力への汎化を調べる試験ではありません。')
table(42,148,[202,112,123,123,123,193],['配分の決め方','最速一致','1%以内','2%以内','5%以内','最短との差'],[
    [name,*[str(within(k,x))+'件' for x in (0,1,2,5)],pct(m['gap_pct'])]
    for name,k,m in [('56 SM固定','fixed_gap_pct',s_fixed),('提案配分','gap_pct',s_all)]],39,17,hi=(2,))
bullet(285,'平均は時間比の幾何平均。件数は累積で、提案は63条件中56条件で最短から5%以内だった。')
bullet(324,f'差が最大のOPUS-MTでは、提案の56 SMは{f(worst["selected_us"])} µs、最速の64 SMは{f(worst["best_us"])} µsだった。')
bullet(363,f'この入力は80 / 64 / 48 / 40 / 24行。どちらも推定3回で、時間差{pct(worst["gap_pct"])}を予測できなかった。')
takeaway(f'最速配分を選ぶ26回と、比較する25回を分けると、提案と実測最速の時間差は{pct(held)}だった。',
         'この結果は、同じ入力とタスク配置で調べた14配分の範囲に限られる。')

# 23 Isolate the additional gain over a simple GC policy.
adjusted=total['changed','selected']
task1('SM配分の考察   /   全63条件',f'固定56 SMからの追加短縮は{pct(s_all["saving_vs_fixed_pct"])}で、L2ヒット率はほぼ同じ',
    '同じHLFNETで、GCを導入した効果と、ブロック数に応じてSM数を変えた効果を分けた。',
    '全63条件で、GCなしから56 SM固定への変更と、56 SMから提案配分への変更を別々に集計しました。時間とDRAM読み出し量は入力ごとの比の幾何平均、L2はポイント差の算術平均です。2行の短縮率は基準が異なり単純加算はできません。\n'
    'L2競合が抑えられた可能性と、ブロックの並列性の効果は分けて解釈します。この測定からL2だけが寄与した時間は求められません。')
def effects(a,b,label):
    def variation(k):return 100*(1-geom(r[b+k]/r[a+k] for r in front.values()))
    diff=avg(r[b+'_l2_pct']-r[a+'_l2_pct'] for r in front.values())
    return [label,f'{diff:+.2f}'.replace('-','−'),pct(variation('_read_MB')),pct(variation('_us'))]
table(42,147,[322,163,206,185],['HLFNETでの変更','L2差 (pt)','DRAM読出削減率','時間短縮率'],[
    effects('hlf','fixed','GCなし → 固定56 SM'),effects('fixed','selected','固定56 SM → 提案配分')],42,17,hi=(2,))
bullet(292,'提案は53条件で56 SMを維持。64 SMに変更した10条件のうち、8条件で短縮し、2条件で延長した。')
bullet(330,f'変更した10条件では{pct(adjusted["saving_vs_fixed_pct"])}短縮した。全63条件の短縮率の95%区間は{interval("fixed")}。')
bullet(368,'再帰ガウシアンとEmbeddingBagの8,192ブロックでは、推定回数が減っても時間は延びた。')
takeaway('L2ヒット率の上昇とDRAM読み出し量の削減は、主にGCでSM数を制限した段階で見られた。',
         '配分の調整でさらに短縮したが、その差をL2の改善だけで説明することはできない。')

# 24 対象と測定
n_cases=sum(r['eligible'] for r in app_cases.values())
hlf_all=summary['hlf','all63']
assert all(app_cases[j]['eligible'] for j in app_labels)
new('総合評価   /   別試験の対象と選定条件','次に、提案したタスク配分とSM配分を組み合わせて評価する',
    'P19と同じ63条件を別に計測した。ここからはHLFNETと提案スケジューラを比較する。',
    '配分規則を決めてから同じ入力で実行順を変えて再測定しました。出力を参照版と照合し、5回の準備後、方式順を毎回変えて51回測定しました。GPU時間はCUDAイベント、L2とDRAMはNsight Computeで測定しました。入力の準備、転送、GCの作成・破棄は除きました。カウンタは別計測3回の中央値です。\n'
    'P25の例は計測後に選びました。HLFNETにGCを追加して3指標が改善した42条件から、さらに逐次実行より速い28条件を抽出しています。7例の結果を全体に一般化せず、P27で全63条件を比較します。')
table(42,136,[203,365,230,78],['処理','全63条件の内訳','P25に掲載する例','条件数'],[
 ['リンク集計・勾配計算','SNAP 2件、SuiteSparse 5件','web-BerkStan、tmt_sym','7'],
 ['NCC画像照合','合成画像1,024枚の前処理と正規化相互相関','画像1枚は128 × 128画素','1'],
 ['GPT-2 124M','llm.cで256行を分割し、カーネルと分割を変更','128 / 64 / 64 行','4'],
 ['CTranslate2','Whisper・OPUS-MT・SmolLM2 各16通り','各モデル 152 / 72 / 32 行','48'],
 ['再帰ガウシアン','Kodak画像24枚のフィルタ処理と転置','―','1'],
 ['EmbeddingBag','合成データ、512または8,192ブロック','―','2']
],30,15,align='lllr')
bullet(352,'同じ配置・SM数で、GPU時間は再測定51回、L2とDRAMは初回の別計測3回の中央値。')
bullet(382,'HLFNETへのGC追加で、L2ヒット率が上がり、DRAM読出量と実行時間が減った条件を抽出した。')
for j,cap in enumerate(['全63条件',f"3指標改善　{hlf_all['triple']}条件",f'逐次より高速　{n_cases}条件',f'P25に抜粋　{len(app_labels)}例']):
    x=42+j*225
    block(x,431,200,52,cap,[LB,LT,LT,LA][j],[N,T,T,A][j],16)
    if j<3:txt(x+200,431,25,52,'→',18,G,1,'c')
# 25 実測した個別の条件を表示する。次ページでは同じ順でGCの効果を比較。
new(f'総合評価   /   HLFNETでGCが有効だった{n_cases}条件から{len(app_labels)}例を抜粋',
    'アプリケーション別のSpeedup（逐次実行基準）','',
    'Speedup ＝ 逐次実行のGPU時間 ÷ 各方式のGPU時間。各条件51回の中央値を使いました。逐次実行とHLFNETはGCなし、提案スケジューラは先頭3例で64 SM、後の4例で56 SMを共有します。\n'
    'HLFNETにGCを追加してL2ヒット率が上がり、DRAM読み出し量と時間が減り、逐次よりも速い条件を測定後に抽出しました。全63条件のうち該当するのは28条件です。各処理の例であり、全条件の平均ではありません。\n'
    '画像照合は128×128画素の合成画像を使います。GPT-2はllm.cのSoftmax版4と交差エントロピー、CT2はCTranslate2の確率変換と採点だけを測定しました。CT2の3モデルは共通の分割Lを抜粋しました。')
pages[-1]['preview']='gc_application_times.png'
from revised import jobs,mean_reduction,reduction,save
from statistics import mean

# 既存単体と提案全体は同一の再測定から対にする。配置の比較にはGCあり同士を使う。
def scheduler_pair(job):
    h,p=cases[job,'hlf'],cases[job,'proposed']
    assert h['sm']==p['sm'] and h['serial_us']==p['serial_us']
    return dict(job=job,sm=p['sm'],serial_us=h['serial_us'],serial_speedup=1.,
                hlfnet_speedup=h['serial_us']/h['base_us'],proposed_speedup=h['serial_us']/p['test_us'],
                base_us=h['base_us'],hlf_gc_us=h['test_us'],proposed_no_gc_us=p['base_us'],test_us=p['test_us'],
                base_l2=h['base_l2'],test_l2=p['test_l2'],l2_change_pt=p['test_l2']-h['base_l2'],
                base_mb=h['base_mb'],test_mb=p['test_mb'],dram_saving_pct=reduction(h['base_mb'],p['test_mb']),
                overall_pct=reduction(h['base_us'],p['test_us']),same_sm_pct=reduction(h['test_us'],p['test_us']))
direct={j:scheduler_pair(j) for j in jobs}
save('scheduler_pairs.csv',list(direct.values()))
def paired_result(field):
    return mean_reduction((r[field],r['test_us']) for r in direct.values())
full_gain=paired_result('base_us')
same_gain=paired_result('hlf_gc_us')
l2_gain=mean(r['l2_change_pt'] for r in direct.values())
read_gain=mean_reduction((r['base_mb'],r['test_mb']) for r in direct.values())
full_wins=sum(r['overall_pct']>0 for r in direct.values())
full_triples=sum(r['overall_pct']>0 and r['l2_change_pt']>0 and r['dram_saving_pct']>0 for r in direct.values())
series=[('逐次実行',B,'serial_speedup'),('HLFNET（GCなし）',T,'hlfnet_speedup'),('提案スケジューラ（GCあり）',A,'proposed_speedup')]
def speedup_chart(values,series):
    txt(LEFT,98,155,30,'Speedup（倍）',17,N,1)
    for x,width,(caption,color,_) in zip([222,392,660],[170,268,258],series):
        box(x,105,16,16,color)
        txt(x+24,98,width-24,30,caption,17,color,1)
    app_w=832/len(app_labels)
    base_y=415
    scale=166
    for step in range(9):
        tick=step/5
        y=base_y-scale*tick
        txt(38,y-12,39,24,f'{tick:.1f}',15,N if tick==1 else G,int(tick==1),'r')
        box(86,y,832,1.5 if tick==1 else 1,B if tick==1 else L if tick else G)
    box(86,base_y-1.6*scale,1,1.6*scale,L)
    for j,(job,labels) in enumerate(app_labels.items()):
        x=86+app_w*j
        for idx,caption in enumerate(labels):
            txt(x+1,422+idx*23,app_w-2,23,caption,15 if not idx else 13,N if not idx else G,int(not idx),'c')
        for idx,(_,colour,key) in enumerate(series):
            ratio=values[job][key]
            assert 0<ratio<=1.6
            top=base_y-scale*ratio
            center=x+app_w/2+(idx-1)*37.5
            box(center-14,top,28,base_y-top,colour)
            box(center-17,top-21,34,18,PAPER)
            txt(center-18,top-23,36,21,f'{ratio:.3f}',11.5,colour,1,'c')

speedup_chart(direct,series)
# 26
new('総合評価   /   SM配分とタスク配分を組み合わせた効果','提案スケジューラとHLFNET単体を同じ入力で比べる',
    '左はHLFNET単体、右は提案スケジューラ。L2差・読出削減率・時間短縮率はHLFNET単体が基準。',
    'P25と同じ7例です。既存のHLFNETにはGCを適用せず、提案では配置と投入順を決めてGCでSMを制限します。このため、表の差にはGCと配置の両方の効果が含まれます。入力はHLFNETへのGC追加で改善した条件から選びました。全63条件はP27で示します。')
def measurement_table(values,heading,highlight,accent,saving_key='gc_saving_pct'):
    case_rows=[]
    for job,(caption,_,_) in app_labels.items():
        z=values[job]
        case_rows.append([caption,str(z['sm']),f"{z['base_l2']:.2f} → {z['test_l2']:.2f}",
                          f"{z['l2_change_pt']:+.2f}".replace("-", "−"),pct(z['dram_saving_pct']),
                          f"{z['base_us']/1000:.4f} → {z['test_us']/1000:.4f}",pct(z[saving_key])])
    table(42,140,[153,56,152,96,125,176,118],[heading,'SM','L2ヒット率 (%)','L2差 (pt)','DRAM読出減','GPU時間 (ms)','時間短縮率'],
          case_rows,34,15,hi=(highlight,),accent=accent)
measurement_table(direct,'P25の対象',3,((3,3),(3,4),(3,6)),'overall_pct')
takeaway(f"NCC画像照合ではHLFNET単体から{pct(direct['pipeline']['overall_pct'])}短縮。両方式にGCを使うと差は{pct(direct['pipeline']['same_sm_pct'])}。",
         '掲載した7例はGCの効果を確認してから選んだ。スケジューラの評価には全63条件を使う。')
# 27
new('総合評価   /   全63条件の比較',f'提案スケジューラはHLFNET単体より{pct(full_gain)}短縮',
    '各行の左の方式を基準に、右の方式に変更したときの差を示す。全4行で同じ63条件を使った。',
    '時間とDRAM読出量は入力ごとの比の幾何平均、L2はヒット率の差の算術平均です。提案は提案配置とGCの組合せです。時間は51回、カウンタは別計測3回の中央値です。同一計画の測定値を共用し、同じSM配分で比較すると、57条件では担当ストリームと投入順が一致しました。各行で比較の基準が違うため、短縮率は足し合わせられません。')
def pair_row(caption,before,after):
    pairs=[(cases[j,before[0]],cases[j,after[0]]) for j in jobs]
    x,y=before[1],after[1]
    def gain(key):return mean_reduction((a[x+key],b[y+key]) for a,b in pairs)
    dt=[a[x+'_us']-b[y+'_us'] for a,b in pairs]
    dl=mean(b[y+'_l2']-a[x+'_l2'] for a,b in pairs)
    counts=' / '.join(str(sum(test(v) for v in dt)) for test in (lambda v:v>0,lambda v:v==0,lambda v:v<0))
    return [caption,f'{dl:+.2f}'.replace('-','−'),pct(gain('_mb')),pct(gain('_us')),counts]
h0,h1,p0,p1=('hlf','base'),('hlf','test'),('proposed','base'),('proposed','test')
rows=[pair_row('HLFNET単体 → 提案＋GC',h0,p1),
      pair_row('HLFNET単体 → HLFNET＋GC',h0,h1),
      pair_row('提案配置単体 → 提案＋GC',p0,p1),
      pair_row('HLFNET＋GC → 提案＋GC',h1,p1)]
table(42,145,[277,127,143,131,198],['比較元 → 比較先','L2差 (pt)','読出削減率','時間短縮率','短縮 / 同じ / 延長'],
      rows,38,16,hi=(1,),accent=((1,1),(1,2),(1,3)))
bullet(346,'時間と読出量は入力ごとの比の幾何平均。L2差は算術平均。同じ計画には同じ測定値を使った。')
bullet(381,f'提案はHLFNET単体より{full_wins}件で速く、うち{full_triples}件ではL2ヒット率とDRAM読出量も改善した。')
takeaway(f'HLFNETにも同じSM配分を適用すると、提案との差は{pct(same_gain)}まで縮まる。',
         '次は3行目の提案配置でSM配分の効果を調べ、課題2では4行目の比較を8方式に広げる。')
# 28
new('課題 1   /   GCの効果の切り分け','NCC画像照合で読出量が65.30%減り、時間が27.62%短縮',
    '合成画像1,024枚を8群に分け、親子を連続配置した。補助4本で64 SMのGCを共有した。',
    'P26はHLFNET単体と提案全体の比較です。ここではP27の3行目に対応する提案配置のGC有無を比べます。撮像データは合成画像で、各画像は128×128画素です。矢印は中間画像を次の処理で読み直す関係を示しています。L2ヒット率上昇とDRAM読出量の減少は、再利用が増えたという仮説と整合します。キャッシュから追い出されたデータを個別に追跡したものではありません。')
for i,(cap,body) in enumerate([('横ぼかし','行方向に平滑化'),('縦ぼかし','直前の画像を再利用'),('鮮鋭化','輪郭を強調'),('NCC画像照合','正規化相互相関')]):
    x=42+227*i
    block(x,141,195,35,cap,T if i<2 else N,W,17)
    block(x,176,195,37,body,LT if i<2 else LB,I,17)
    if i<3:arrow(x+195,160)
z=cases['pipeline','proposed']
table(42,234,[223,202,213,238],['指標','GCなし','提案SM配分','変化'],[
    ['L2ヒット率',pct(z['base_l2']),pct(z['test_l2']),f(z['l2_change_pt'])+' ポイント上昇'],
    ['DRAM読出量',f(z['base_mb'])+' MB',f(z['test_mb'])+' MB',pct(z['dram_saving_pct'])+' 減少'],
    ['GPU時間',f(z['base_us'])+' µs',f(z['test_us'])+' µs',pct(z['gc_saving_pct'])+' 短縮']],43,18,hi=(3,),accent=((1,2),(2,2)))
takeaway('補助側の並列度を抑えると、DRAMから読み出す量が約872 MB減り、264.48 µs短縮した。',
         '中間画像をL2で再利用した可能性がある。L2改善が短縮時間に占める割合は未測定。')
# 29
new('課題 1   /   Webと工学系の実データ','Webグラフと工学系疎行列の7件すべてで3指標が改善した',
    '提案配置でのリンク集計と最小二乗勾配計算を評価した。7件とも補助側のGCに64 SMを割り当てた。',
    'SNAPの2件、SuiteSparseの5件です。P26の比較元のHLFNETとはタスク配置が異なる場合があります。ここでは各入力で提案配置のGCなしを基準に、同じ提案配置にGCを適用した場合の変化を示します。L2はポイント差、DRAMと時間は条件ごとの比の幾何平均で集計しています。')
def signed_pt(v):return f'{v:+.2f}'.replace('-','−')
sparse_rows=[]
for job in ['Google','BerkStan','atmosmodd','thermal2','tmt_sym','G3_circuit','parabolic_fem']:
    z=cases[job,'proposed']
    assert z['sm']==64 and z['triple']
    sparse_rows.append([('web-' if job in ('Google','BerkStan') else '')+job,signed_pt(z['l2_change_pt']),pct(z['dram_saving_pct']),
                        f(z['base_us']/1000,4),f(z['test_us']/1000,4),pct(z['gc_saving_pct'])])
table(42,137,[178,108,136,144,185,125],['データセット','L2差 (pt)','読出削減率','GCなし (ms)','提案SM配分 (ms)','時間短縮率'],
      sparse_rows,34,16,hi=(3,),accent=((5,1),(3,2),(3,5)))
takeaway('7件の平均でL2ヒット率は5.21ポイント上昇し、DRAM読出量は29.01%減り、時間は7.06%短縮。','時間と読出量はGCなしに対する比の幾何平均。時間短縮率は5.92〜7.50%だった。')
# 30
new('課題 1   /   実行時間が延びた条件','提案配置でGCを加えると、63条件中4条件で時間が延びた',
    '配置と投入順をそろえ、GPU時間を51回測定した。中央値を使い、GCなし比で延長率を求めた。',
    '4条件すべてでDRAM読出量が減った一方、時間は延びました。GPT-2とEmbeddingBagはL2ヒット率も上がりました。時間差が小さい条件もあるため、中央値の大小から個々の低速化原因や統計的な有意差は断定できません。')
slow_cases=[('wh_g','Whisper　224 / 32行'),('tl_g','SmolLM2　224 / 32行'),('llm255_1024','GPT-2　255 / 1行'),('bag8192','EmbeddingBag　8,192ブロック')]
assert {j for j,_ in slow_cases}=={j for (j,m),v in cases.items() if m=='proposed' and v['gc_saving_pct']<0}
table(42,142,[261,80,106,115,103,116,95],['処理と入力分割','SM数','L2差 (pt)','読出削減率','GCなし (µs)','提案配分 (µs)','延長率'],
      [[title,str(r['sm']),signed_pt(r['l2_change_pt']),pct(r['dram_saving_pct']),f(r['base_us']),f(r['test_us']),pct(-r['gc_saving_pct'])]
       for job,title in slow_cases for r in [cases[job,'proposed']]],39,15,hi=(1,))
label(42,351,870,'Whisperでは入力の分け方によって、GCの効果が変わった')
bullet(382,'同じ256行でも、152 / 72 / 32行では6.56%短縮し、224 / 32行では5.73 µs（4.15%）延びた。')
takeaway('GPT-2とEmbeddingBagでは、L2ヒット率が上がり、読出量が減っても時間が延びた。',
         'この2件の延長はどちらも1 µs未満。中央値の差だけでは、遅れの原因を特定できない。')
# 31
prop=[v for (_,m),v in cases.items() if m=='proposed']
mem_better=[v for v in prop if v['l2_change_pt']>0 and v['dram_saving_pct']>0]
s15=summary['proposed','all63']
ncc15,gpt15,tiny15,bag15,wide15=[cases[j,'proposed'] for j in
    ('pipeline','llm3_1024','llm255_1024','bag512','bag8192')]
def first_stage(job):
    return next(z for z in geometry if z['job']==job and z['method']=='proposed' and z['depth']=='0')
def aux_limit(job):
    stage=first_stage(job)
    r=int(stage['resident'])
    count=int(stage['aux_blocks'])
    sm=cases[job,'proposed']['sm']
    return count,r,min(count,114*r),min(count,sm*r)
assert aux_limit('pipeline')==(49152,8,912,512)
assert aux_limit('llm3_1024')==(128,2,128,112)
assert aux_limit('llm255_1024')==(1,2,1,1)
assert len(mem_better)==45 and sum(v['gc_saving_pct']>0 for v in mem_better)==43
new('課題 1   /   SM配分のまとめ','GCで補助側のSM数を制限し、63条件中59条件で時間を短縮',
    '提案配置の担当と投入順をそろえ、GCなしと比べた。常駐上限は起動設定から求めた理論値。',
    '提案配置を使った全63条件が対象です。全体の時間とDRAM読出量は比の幾何平均、L2ヒット率は差の算術平均で集計しました。GCの作成・破棄とデータ転送は含みません。L2が上がり読出量も減った45件のうち43件で時間が短縮し、残る18件でも16件で短縮しました。\n'
    '各カーネルのブロック数と1ブロック当たりのスレッド数はGCの有無で同じです。GCで変わるのは補助側の使用可能SM数です。同じ常駐上限を持つ処理の組ごとに、補助側の起動ブロック数と「使用可能SM数 × 1 SM当たりの常駐上限」の小さい方が同時常駐できる理論上限です。通常側は114 SMを使え、補助側と重なるため、実際の常駐数はこの上限を下回り得ます。\n'
    'NCCの横ぼかしは256スレッドで256画素を処理します。8群のうち補助側は6群で、各8,192ブロック、合計49,152ブロックです。1 SM当たり最大8ブロックなので、補助側の上限は114 × 8 ＝ 912個から64 × 8 ＝ 512個になります。補助側が同時に読み込む別画像のデータが減れば、横ぼかしの出力が縦ぼかしまでL2に残りやすくなります。L2とDRAMは処理全体の実測値で、追い出し回数やこの機構による短縮時間を直接測ったものではありません。\n'
    'GPT-2のSoftmaxは1行につき1ブロック、1,024スレッドです。128 / 64 / 64行では補助側128個に対し、GCの常駐枠は56 × 2 ＝ 112個です。255 / 1行では補助側が1個なので同時常駐数の上限は変わりません。行分割とストリーム数の両方が異なるため、差をブロック数だけに帰属できません。\n'
    'EmbeddingBagは同じ入力を各256スレッドで処理します。各カーネルの起動数が512個のときは1ワープが16件、8,192個では1件を担当します。GCなしのL2ヒット率も46.12%と70.57%で異なります。GCによるL2差はそれぞれ+13.26、+0.76ポイント、読出量削減率は34.46%、3.64%です。8,192個での延長は0.93 µsで、中央値の差だけで原因や有意差は判断できません。')
bullet_group(128,'NCC画像照合　横ぼかしは1ブロック256スレッド、1 SMに最大8ブロック',[
    '補助側の常駐上限は114 SM × 8 ＝ 912個から64 SM × 8 ＝ 512個に減った。',
    f"L2ヒット率は{pct(ncc15['base_l2'])}から{pct(ncc15['test_l2'])}へ上昇。DRAM読出量は{pct(ncc15['dram_saving_pct'])}減り、時間は{pct(ncc15['gc_saving_pct'])}短縮した。",
    '同時に読み込む画像が減り、縦ぼかしで中間画像を再利用しやすくなった可能性がある。'],28)
bullet_group(245,'GPT-2　Softmaxは1ブロック1,024スレッド、1 SMに最大2ブロック',[
    f"補助側が128個のとき、常駐上限を56 SM × 2 ＝ 112個に抑え、{pct(gpt15['gc_saving_pct'])}短縮した。",
    f"補助側が1個のとき、同時に動く個数は変わらず、時間は{pct(-tiny15['gc_saving_pct'])}延びた。"],28)
bullet_group(335,'EmbeddingBag　入力とブロックサイズをそろえ、起動数を変えた',[
    f"各512ブロックではL2ヒット率が{f(bag15['l2_change_pt'])}ポイント上がり、時間は{pct(bag15['gc_saving_pct'])}短縮した。",
    f"各8,192ブロックではL2ヒット率が{f(wide15['l2_change_pt'])}ポイント上がり、時間は{pct(-wide15['gc_saving_pct'])}延びた。"],28)
takeaway(f"全体でL2ヒット率は{f(s15['l2pt'])}ポイント上昇、DRAM読出量は{pct(s15['read_saving'])}減少、時間は{pct(s15['saving'])}短縮。",
         'L2上昇と読出量減少がそろった45件中43件で短縮。L2改善の寄与率は未測定。')
# 32
compared=extra_comparison()
assert min(compared[:5],key=lambda v:v['saving'])['base']=='hlf'
best_existing=compared[4]
new('課題 2   /   同じSM配分で8方式を比較',f'既存5方式で最速のHLFNETに対し、提案は{pct(best_existing["saving"])}短縮',
    '全方式に同じSM数を割り当てた。各行の方式から提案に替えた際の時間短縮率を示す。',
    'ここは全8方式を同じ実験で測った追加試験です。実行順を毎回変え、参照出力と照合した95通りを各51回測定しました。重複する計画は測定値を共有し、短縮率は中央値の比の幾何平均から算出しました。Nimble式は最大マッチングを最大5ストリームに適用したものです。HLFNETと提案配置の2方式を比べた主試験では0.37%短縮で、短縮と延長の件数も一致しました。')
labels=['親ストリーム継承','Nimble式','SCFNET','段数＋件数','HLFNET','対照　HLFNET＋共有判定','対照　依存辺優先のみ']
rows=[[name,pct(v['saving']),f"{v['wins']} / {v['same']} / {v['losses']}",pct(v['pipeline']),pct(v['gaussian'])]
      for name,v in zip(labels,compared)]
table(42,139,[216,135,180,154,191],['比較スケジューラ','全63条件','短縮 / 同一 / 延長','NCC画像照合','再帰ガウシアン'],rows,31,16,hi=(5,))
bullet(392,'同一は担当と投入順が一致した条件。重複を除く95通りの出力を照合し、それぞれ51回測定した。')
takeaway('HLFNET比で画像処理2件は短縮、57件は同じ計画、疎行列4件は延長。別測定のP27も同じ内訳。','依存辺優先のみの対照には0.01%及ばず、共有判定で速くなった条件はなかった。')
# 33
new('課題 2   /   疎行列での考察・主試験','共有量だけでは、有利な投入順を選べない',
    '対称行列4件ではAとBの共有量がBとCの共有量と等しい。提案配置は補助側のBを先に投入する。',
    'AからC、CとBからDへ依存があります。AとBの共有量が正でBとCの共有量以上ならBを先に投入します。以下はHLFNETと提案を対にした主試験での比較です。各条件で開始時刻の変化や原因まで測定していないため、投入順による差として示します。')
for i,(a,b) in enumerate([('HLFNET','A → B → C → D'),('共有判定あり','B → A → C → D')]):
    x=42+450*i
    box(x,144,426,56,LB if not i else LT)
    txt(x+15,144,153,56,a,16,N if not i else T,1)
    txt(x+165,144,244,56,b,21,I,1,'c')
bullet(207,'投入順だけを変更。A、C、Dは通常側、BはGC側。DはBとCの完了を待つ。')
table(42,249,[184,151,167,174,200],['入力','配分','HLFNET (µs)','提案配置 (µs)','配置変更の短縮率'],
      [[j,str(r['sm'])+' SM',f(r['hlf_us']),f(r['proposed_us']),pct(r['saving'])]
       for j in ['thermal2','tmt_sym','G3_circuit','parabolic_fem'] for r in [placements[j]]],31,16,hi=(2,))
takeaway('tmt_symはGCの追加で7.46%短縮したが、同じ64 SMで投入順を変えると0.17%延びた。','4件とも時間差は0.2%未満。共有量が等しいとき、補助側を先に投入する利点は確認できない。')
# 34
new('総合考察   /   NCC画像照合・主試験','NCC画像照合では、GC使用時に配置変更の効果が拡大',
    '逐次実行は1.0379 ms。HLFNET＋GCは逐次比1.461倍、提案配置＋GCは1.498倍。',
    'P25と同じ主試験です。HLFNETから提案への変更で何µs短くなったかを、GCなしとGCありで比べます。51ラウンドの対応を保って5,000回復元抽出し、短縮幅の差の95%信頼区間を求めました。追加の8方式比較とは別測定です。GC追加時にはL2が上がりましたが、64 SMで配置だけを変えるとL2は低下しました。')
ncc=[cases['pipeline',m] for m in ('hlf','proposed')]
table(42,148,[178,158,158,164,218],['配置','GCなし','共有64 SM','GC短縮率','L2ヒット率の変化'],
      [[name,f(r['base_us']/1000,4)+' ms',f(r['test_us']/1000,4)+' ms',pct(r['gc_saving_pct']),f(r['base_l2'])+' → '+pct(r['test_l2'])]
       for name,r in zip(['HLFNET','提案'],ncc)],39,17,hi=(2,))
label(42,284,820,'配置変更による短縮幅　／　HLFNETの時間 − 提案の時間')
for k,key in enumerate(['base_us','test_us']):
    y=326+k*40
    a,b=[r[key] for r in ncc]
    txt(42,y,116,28,['GCなし','64 SM'][k],17,[T,A][k],1,'r')
    box(180,y+3,(a-b)*24,22,[T,A][k])
    txt(655,y,247,28,f"{a-b:.2f} µs  （{100*(1-b/a):.2f}%）",17,A if k else T,1,'r')
delta,lo,hi=ncc_diff()
takeaway(f'配置変更の効果は、GCありで{delta:.2f} µs大きい。差の95%信頼区間は{lo:.2f}〜{hi:.2f} µs。','64 SMのまま配置を変えると、L2ヒット率は0.79ポイント下がり、時間は2.46%短縮した。')
# 35 まとめ
new('まとめ   /   2つの課題への回答','まとめ　SM配分とタスク配分による実行時間の短縮',
    '全63条件で最初のタスクの開始から最後の完了までを測った。転送とGCの作成・破棄は除く。',
    '課題1の全探索ではHLFNETの配置を固定しました。P24以降の総合評価と課題2は同じ入力での別計測です。実行時間の短縮とL2ヒット率の上昇、DRAM読み出し量の減少がそろったのは43件です。この比較だけでは選んだSM数が最適とはいえません。\n'
    '課題2では、入力ごとに同じSM数を与えて各スケジューラを比較しました。既存5方式で最速のHLFNETに対し、8方式比較では0.39%、別測定の主試験では0.37%の短縮です。主試験ではNCC画像照合で2.46%、再帰ガウシアンで19.32%短縮しました。重要度だけの効果は未測定です。\n'
    '時間とDRAM読み出し量の集計には、条件ごとの比の幾何平均を使いました。L2ヒット率の差は算術平均です。全63条件のうち48条件がCTranslate2です。')
bullet_group(129,'課題1　SM配分は、ブロック数と1 SM当たりの常駐上限から決める',[
    f'HLFNET単体より{int(s_all["faster_hlf"])}条件で速く、全体で{pct(s_all["saving_vs_hlf_pct"])}短縮した。固定56 SMからの追加短縮は{pct(s_all["saving_vs_fixed_pct"])}。',
    f'単体比でL2は平均{f(s_all["l2_pct"]-s_base["l2_pct"])}ポイント上昇し、DRAM読み出し量は{pct(s_all["dram_saving_vs_hlf_pct"])}減少した。',
    f'14配分中の最短より平均{pct(s_all["gap_pct"])}長く、63条件中{within("gap_pct",5)}条件で最短から5%以内だった。'],32)
bullet_group(274,'課題2　GC使用時は、親子を同じストリームに続けて置き、同点なら重要度で選ぶ',[
    f'SM配分をそろえた8方式の比較で、既存5方式中最速のHLFNETより全体で{pct(best_existing["saving"])}短縮した。',
    '短縮したのはNCC画像照合と再帰ガウシアンの2件。57件は同じ計画で、疎行列4件は遅くなった。',
    '提案したタスク配分の優位性は限定的で、重要度だけの効果は切り分けていない。'],34)
takeaway(f'別試験で両方を組み合わせると、GCなしのHLFNETより全体の実行時間が{pct(full_gain)}短縮した。',
         f'この試験でHLFNETにSM配分だけを適用すると{pct(hlf_all["saving"])}短縮した。')

def prior(topic,title,subtitle,notes):
    new('付録   /   先行研究   /   '+topic,title,subtitle,notes+'\n\n'+STUDY_REF+'\n'+STUDY_URL,
        device='先行研究   /   H100   /   132 SM')
    pages[-1]['source']=STUDY_URL
    txt(43,400,875,18,'出典　'+STUDY_REF,11,G)

# 36 先行研究の実験条件
prior('実験の目的と方法   /   Elvingerら（2025）','2本分のデータがL2に収まらなくなると、処理はどれだけ遅れるか',
      'AとBは別の配列を繰り返しコピーする。BがAのデータをL2から追い出すとAはDRAMから読み直す。',
      '知りたいのは、Aが次のコピーで再利用するはずのデータをBがL2から追い出すと、Aの処理にどれだけ余分な時間がかかるかです。AのデータがL2に残っていれば、DRAMから読み直す必要がありません。そこで、同じデータを繰り返し使うコピー処理を選び、別の配列を使うコピー処理Bを同時に動かします。AとBの間には依存関係がありません。\n'
      'GCでSMを分け、入力サイズを変えます。入力が各8 MBなら2本の入出力は合計32 MBで、50 MBのL2に収まります。各16 MBなら単独で32 MB、2本で64 MBとなり、同時実行したときだけ容量を超えます。\n'
      '入力サイズごとにAの仕事量をそろえ、Bを加えたときにAの所要時間が何倍になるかを測ります。この倍率を入力サイズ間で比べると、同時実行による遅れがどんな条件で大きくなるかが分かります。SMを分けてもメモリ帯域は共有されるため、時間比だけで追い出しの寄与率までは分かりません。\n'
      '論文では2個のGCに64 SMと68 SMを割り当て、それぞれ64ブロックと68ブロックを起動しました。1ブロックは1,024スレッドです。図では測定対象をAと呼びます。')
label(42,135,448,'GCでSMを分け、L2は共有する')
for j,c in enumerate([T,B]):
    x=42+j*228
    block(x,173,214,39,['タスクA　64 SM','タスクB　68 SM'][j],c,W,18)
    block(x,212,214,35,['入力A → 出力A','入力B → 出力B'][j],LT if not j else LB,c,16)
    txt(x,246,214,30,'↕',22,c,1,'c')
block(42,276,442,43,'共有L2キャッシュ　50 MB',N,W,19)
txt(42,319,442,30,'↕',22,G,1,'c')
block(42,349,442,40,'DRAM（GPUの外部メモリ）',LB,I,17)
label(517,135,401,'入力サイズを変えて2つの状況を作る')
bullet(171,'各8 MBなら合計32 MBでL2に収まる。',518,400)
bullet(199,'各16 MBなら合計64 MBで容量を超える。',518,400)
label(517,242,401,'入力ごとに、Bの有無でAの時間を比べる')
for j,caption in enumerate(['単独実行','同時実行']):
    y=284+54*j
    txt(518,y,100,38,caption,16,I,1)
    block(623,y,117,38,'タスクA',T,W,16)
    if j:
        txt(742,y,36,38,'＋',19,G,1,'c')
        block(780,y,117,38,'タスクB',B,W,16)
takeaway('Aの仕事量をそろえると、Bを加えたことでAがどれだけ遅れたかが分かる。',
         'Aの同時実行時間を単独実行時間で割り、L2容量を超えると比が大きくなるかを調べる。')

# 37 コピーの反復を展開した処理順のDAG
prior('処理の流れ   /   コピーの反復を展開したDAG',
      'AとBは独立して動く。Aが同じ入力を読み直すときに差が出る',
      '矢印は各タスク内の処理順を示す。Aは入力Xを、Bは別の入力Yを繰り返しコピーする。',
      '緑のAだけを左から右へ追ってください。入力Xから値を読み、別の出力先に書きます。次の反復では、出力先ではなく元の入力Xをもう一度読みます。単独でXがL2に残っていれば、ここで再利用できます。\n'
      '次に下段を見ます。Aの仕事は変えず、青のBを並行して動かします。BはYを別の出力先にコピーし、Aの結果を使いません。このため2本を結ぶ依存辺はありません。ただし、AがXを読み直す前に、BのアクセスでXが共有L2から追い出されることがあります。そのときAはDRAMからXを再び読み出します。\n'
      'このDAGは、各カーネルの反復を読み書きに分けた概念図です。各ノードは個別のカーネル起動ではありません。各列の位置は同期や正確な実行時刻を意味しません。比較するのは、緑のAの全反復を終えるのにかかった時間です。')
def copy_path(y,task,source,color):
    block(42,y,96,42,'タスク'+task,color,W,16)
    for k,(x,w,t) in enumerate([(156,142,f'{source}を読む'),(334,166,f'出力{task}に書く'),(536,193,f'次も同じ{source}を読む')]):
        block(x,y,w,42,t,LT if task=='A' else LB,color,16)
        if k<2:arrow(x+w+2,y+5,color)
label(42,132,875,'単独実行　AだけがL2を使う')
copy_path(169,'A','X',T)
bullet(175,'XをL2で再利用',737,181,c=T)
box(42,228,876,1,L)
label(42,237,875,'同時実行　Aに加えて、Bも同じL2を使う')
copy_path(275,'A','X',T)
copy_path(330,'B','Y',B)
box(536,317,193,3,A)
bullet(282,'L2ミスで再読込',737,181,c=A)
bullet(337,'BはAを待たない',737,181,c=B)
bullet(374,'各ノードはカーネル内部の処理を表す。横方向の位置は実行時刻や同期を示さない。')
takeaway('BがXをL2から追い出すと、AがDRAMからXを読み直すために遅れることがある。',
         '入力サイズごとに、緑のタスクAが全コピーを終えるまでの時間を上下で比べる。')

# 38–39 同じ縮尺で、入力サイズだけを変えた2条件を示す。
def capacity_case(size):
    fits=size==8
    amount=2*size
    total=2*amount
    prior('入力サイズとL2容量   /   '+('①  8 MB' if fits else '②  16 MB'),
          '入力8 MBでは、2本分のデータがL2に収まる' if fits else '入力16 MBでは、同時実行するとL2の容量を14 MB超える',
          f'各タスクは入力{size} MBと出力{size} MBを使う。1本で{amount} MB、2本で{total} MBになる。',
          ('まず入力8 MBの例です。入力だけでなく、書き込み先の出力も数えます。Aだけなら16 MBで、Bの16 MBを加えても合計32 MBです。L2の容量は50 MBなので、計算上は18 MBの余裕があります。繰り返しコピーするとき、前回使ったデータがL2に残りやすくなります。著者らは入力8 MB以下で遅れを認めませんでした。'
           if fits else
           '1本の入出力は32 MBで、単独ならL2に収まります。Bも同じ量を使うと合計64 MBとなり、容量を14 MB超えます。Aの時間は単独時の2.15倍で、増加率は（2.15 − 1）× 100 ＝ 115%です。\n'
           '図では量を比べるためAとBの順に並べました。Bだけが追い出されるわけではありません。14 MBは入出力合計とL2容量の差です。実際の追い出し量やDRAM読み出し量を表す値ではありません。'))
    # 11 pt / MB. Bars show demand, not measured cache occupancy.
    x=170
    scale=11
    boundary=x+50*scale
    txt(x,138,550,26,'共有L2の容量　50 MB',16,N,1,'c')
    box(x,169,550,2,N)
    for edge in [x,boundary]:box(edge-1,165,2,11,N)
    for j,y in enumerate([185,277]):
        txt(42,y,118,46,['単独実行','同時実行'][j],18,N,1)
        block(x,y,amount*scale,46,f'A　{amount} MB',T,W,18)
        if j:
            box(x+amount*scale,y,amount*scale,46,B)
            txt(x+amount*scale,y,min(50-amount,amount)*scale,46,f'B　{amount} MB',18,W,1,'c')
        used=amount*(j+1)
        if used<50:
            block(x+used*scale,y,(50-used)*scale,46,f'空き　{50-used} MB',LB,G,16)
        else:
            # Keep both task sizes intact and mark the excess beneath the bar.
            box(boundary,y+46,(used-50)*scale,5,A)
            block(boundary,y+51,(used-50)*scale,29,'14 MB 超過',LA,A,15)
        txt(x,y+47,535,30,[f'入力{size} MB ＋ 出力{size} MB ＝ {amount} MB',
                             f'AとBの合計　{amount} MB × 2 ＝ {total} MB'][j],15,I)
    box(boundary-1,176,2,151,N)
    bullet(369,'棒は入出力の合計サイズを示す。空き容量は50 MBから合計を引いた値。' if fits else
               'AとBはどちらも追い出され得る。14 MBは容量超過分で、実際の追い出し量は不明。')
    if fits:
        takeaway('実測　Aの実行時間は単独時の約1.00倍。入力8 MB以下では遅れが見られなかった。',
                 '合計32 MBなら18 MBの余裕があり、次のコピーでもL2に残ったデータを使える。')
    else:
        takeaway('実測　Aの実行時間は単独時の2.15倍。所要時間が115%増えた。',
                 '1本分はL2に収まる。2本を同時に動かすと、次のコピーで使うデータが残らない場合がある。')
capacity_case(8)
capacity_case(16)

# 40 データの追い出し
prior('入力16 MBの例   /   遅れが生じる仕組み','次のコピーまでにデータがL2から消えると、再読み出しが必要になる',
      'タスクAが繰り返し使うデータの一部を「X」として、競合が起きる一例を追う。',
      '左から順に、同じL2の状態を時間に沿って示します。タスクAが読み出したXがL2に残っていれば、次回の読み出しはL2にヒットします。ところが、その間にBが別のデータを持ち込むと、Xが追い出されることがあります。\n'
      'Aが再びXを必要としたときにL2ミスとなり、DRAMへの要求が発生します。他の計算で待ち時間を隠しきれないと、処理が遅れます。AとBが逆の立場になる場合もあります。\n'
      '図の区画は説明用です。原論文は単独実行時のL2ヒット率と実行時間比を報告しています。2.15倍という時間比から、待ち時間やヒット率の変化幅は計算できません。')
for j,(head,cap,desc) in enumerate([
        ('AがXを読み込む','XがL2に残る',['AがXをコピーする。','次の反復でも使える。']),
        ('Bが別のデータを読む','BのデータがXを追い出す',['Bも同じL2を使う。','Xが残らない場合がある。']),
        ('Aが再びXを要求する','Xが見つからずL2ミス',['DRAMからXを読み直す。','待つ間、処理が遅れる。'])]):
    x=42+304*j
    block(x,144,268,40,f'{j+1}　'+head,[T,B,N][j],W,BODY)
    txt(x,193,268,25,'共有L2',14,G,1,'c')
    for k in range(6):
        sym=('AXAABB','ABAABB','ABAABB')[j][k]
        block(x+3+k*44,224,42,43,sym,dict(A=T,B=B,X=A)[sym],W,17)
    if j:box(x+47,267,42,4,A)
    txt(x,277,268,30,cap,BODY,A if j else T,1,'c')
    for i,t in enumerate(desc):bullet(312+28*i,t,x,268)
    if j<2:arrow(x+270,229)
bullet(374,'各区画はデータの一部を表す。実際のキャッシュ配置や置き換え順序は示していない。')
takeaway('再読み出しの待ち時間を他の計算で隠しきれないと、並列化の効果が小さくなる。',
         '原論文の図3は単独時のL2ヒット率を示す。同時実行時の低下幅や待ち時間の増加幅は不明。')

# 41 他の入力サイズとの比較
prior('入力サイズとL2容量   /   ③  26 MB超','入力が26 MBを超えると、なぜ時間比は約1.12倍に下がるのか',
      '入力と出力の合計が1本でも52 MBを超え、比較の基準となる単独実行でもL2に収まらない。',
      '表は先行研究の本文に記載された3つの条件です。各行で、同じ入力を単独で処理した時間を1とします。入力が26 MBを超えると、分母の単独実行時にもL2からの再利用が難しくなります。2本目が加わったときに、さらに失われる再利用の機会が少ないため、追加の遅れは約12%にとどまりました。\n'
      'この表から、入力26 MB超の処理時間そのものが入力16 MBの場合より短いとは判断できません。比べているのは入力ごとの時間比です。先行研究の結果から考えたいのは、単独なら再利用できるデータを、同時実行しても残す方法です。')
table(42,137,[151,216,244,265],['1本の入力','単独時の入出力','同時実行時の入出力','対象1本の実行時間比'],
      [['8 MB以下','16 MB以下　収まる','32 MB以下　収まる','約1.00倍'],
       ['16 MB','32 MB　収まる','64 MB　収まらない','2.15倍'],
       ['26 MB超','52 MB超　収まらない','104 MB超　収まらない','約1.12倍']],rh=33,sz=16,hi=(2,),align='lllr')
label(42,275,876,'入力ごとに、単独時の時間を1とした比較')
for j,(size,ratio,caption) in enumerate([('8 MB以下',1,'約1.00倍'),('16 MB',2.15,'2.15倍'),('26 MB超',1.12,'約1.12倍')]):
    y=308+j*29
    txt(43,y,100,24,size,15,N,1)
    box(150,y+4,282,16,B)
    if ratio>1:box(432,y+4,282*(ratio-1),16,A)
    txt(161+282*ratio,y,132,24,caption,15,A if j==1 else I,1)
for x,c,t in [(630,B,'単独時'),(739,A,'同時実行による増加')]:
    box(x,284,13,13,c)
    txt(x+19,278,155,24,t,14,G)
takeaway('単独時に再利用できるデータが少ないと、同時実行で失う再利用の機会も少ない。',
         '約1.12倍は同じ入力の単独時より約12%長い。入力16 MBとの所要時間の差は不明。')

# 42 再現実験での処理順。AとBは異なる配列を使う。
new('付録   /   再現実験   /   処理順を示すDAG','逐次実行を基準に、同時実行とGCによるSM分割の効果を調べる',
    'Elvingerらの実験を参考に、別々の配列を32回ずつコピーする2本の処理をH100 PCIeで実行した。',
    '処理Aは入力Aから値を読み、出力Aに書き込みます。同じ入力と出力を使ってこのコピーを32回繰り返します。Bも別の配列で同じことをします。各処理は1つのカーネルで、スレッドごとに担当範囲の読み書きを32回繰り返します。反復ごとに全スレッドを同期させる処理はありません。\n'
    '上段ではAが32回のコピーをすべて終えた後に、Bが自身の32回のコピーを始めます。オレンジの矢印は逐次実行のために設けた待ち合わせです。BはAの出力を使いません。\n'
    '下段では2本のストリームが同じ開始イベントを待ち、AとBを並行して実行します。基準では通常ストリームを使い、GCによるSM制限はありません。GCありではAに56 SM、Bに58 SMを割り当てます。3条件すべてでAとBの起動ブロック数を各114にそろえます。全条件で入力と計算量は同じです。')
def copy_steps(x,y,task):
    colour=T if task=='A' else B
    box(x,y,418,60,colour)
    txt(x,y,418,25,f'処理{task}　読み書きを1組として32回繰り返す',BODY,W,1,'c')
    box(x+2,y+25,414,33,LT if task=='A' else LB)
    txt(x+2,y+25,191,33,f'入力{task}を読む',17,colour,1,'c')
    arrow(x+193,y+25,colour)
    txt(x+225,y+25,191,33,f'出力{task}に書く',17,colour,1,'c')
label(42,126,876,'① 逐次・GCなし　AとBが順番に全114 SMを利用できる')
copy_steps(46,158,'A')
arrow(464,172,A)
copy_steps(496,158,'B')
bullet(220,'Aが32回のコピーをすべて終えてからBを開始する。BはAの出力を使わない。')
label(42,247,876,'② 同時・GCなし（全114 SMを共有）　／　③ 同時・GCあり（Aに56 SM、Bに58 SM）')
block(46,323,134,46,'開始の合図',LB,N,16)
block(768,323,146,46,'両方が完了',LB,N,16)
box(180,345,32,2,G);box(211,309,2,74,G)
box(738,309,2,74,G);box(740,345,28,2,G)
for j,task in enumerate(['A','B']):
    y=280+72*j
    box(212,y+29,28,2,G)
    arrow(240,y+14,G)
    copy_steps(272,y,task)
    box(690,y+29,16,2,G)
    arrow(706,y+14,G)
takeaway('各入力を8〜32 MiBの9サイズに変え、最初の開始から両方の完了までを測った。',
         'P43〜44は各114ブロック、P47〜48は各112ブロック。②と③でGCの有無だけを変える。')

# 43 実行順とGCの効果を分ける。A、Bとも全条件で114ブロック。
baseline=read('../../copy_interference/baseline/summary.csv')
assert [int(r['mib']) for r in baseline]==[8,12,14,16,20,24,26,28,32]
copy_modes=[('plain_serial','① 逐次・GCなし',B),
            ('plain_parallel','② 同時・GCなし',T),
            ('gc_parallel','③ 同時・GCあり',A)]
def copy_values(r,metric):
    return [float(r[key+'_'+metric]) for key,_,_ in copy_modes]
# P43 and P44 use the matched 114-block controls, not the original 56/58-block run.
def matched114(r):
    return {k.replace('gc_grid114_parallel_', 'gc_parallel_'):v for k,v in r.items()
            if k.startswith(('mib','plain_serial_','plain_parallel_','gc_grid114_parallel_','only_gc_'))}
grid114=[matched114(r) for r in baseline]
v=next(r for r in grid114 if r['mib']=='16')
assert all(float(r['plain_parallel_total_us'])<float(r['gc_parallel_total_us']) for r in grid114)
new('付録   /   再現実験   /   3条件の実行時間','同時実行では全9サイズでGCなしの方が速かった',
    '各114ブロックで両方の完了までを計時。①と②で同時実行の効果、②と③でGCの効果を比べる。',
    '各入力サイズについて、GPU上の最初の開始から両方の完了までを51回測り、中央値を示します。GCの作成・破棄とホスト転送は含みません。AとBの起動ブロック数はどの条件でも各114です。GCを使う場合のみAを56 SM、Bを58 SMに制限します。\n'
    'GCなしの同時実行が最速だったのは各8・24・26・28・32 MiBです。各12・14・16・20 MiBでは逐次実行が最速でした。各16 MiBで①から②へ変えると668.96 µs、さらに③にすると192.64 µs延びました。\n'
    '各16 MiBでGCによる延長率は14.83%です。対応付きブートストラップ95%区間は14.67〜14.94%です。P50の右端は起動ブロック数も56と58に変更した別条件です。')
def copy_time_chart(records):
    elapsed=[copy_values(r,'total_us') for r in records]
    assert all(0<value<=3500 for row in elapsed for value in row)
    for j,(_,heading,colour) in enumerate(copy_modes):
        x=42+j*296
        block(x,132,284,33,heading,colour,W,17)
        left=x+39
        width=159
        txt(x,167,31,20,'MiB',13,G,1,'c')
        txt(x+208,167,70,20,'時間 (µs)',13,G,1,'r')
        box(x,189+3*23,284,23,LA)
        for t in (0,1750,3500):
            u=left+width*t/3500
            box(u,189,1,207,L)
            txt(u-18,167,36,20,f'{t:,}',12,G,0,'c')
        for k,(r,times) in enumerate(zip(records,elapsed)):
            y=189+k*23
            best=times[j]==min(times)
            txt(x,y,31,23,r['mib'],14,N,1,'c')
            box(left,y+5,width*times[j]/3500,13,colour)
            txt(x+202,y,76,23,f'{times[j]:,.2f}',15,T if best else N,best,'r')
    bullet(397,'各51回の中央値。緑は最短時間、オレンジは各16 MiB。GC作成・破棄と転送を除く。')
copy_time_chart(grid114)
ta,tb,tc=copy_values(v,'total_us')
takeaway(f'各16 MiBでは、同時実行で{tb-ta:,.2f} µs延び、GCによるSM分割でさらに{tc-tb:,.2f} µs延びた。',
         f"②と比べて③は{float(v['only_gc_change_pct']):.2f}%遅い。③はAに56 SM、Bに58 SMを割り当てた。起動数の変更はP50参照。")

# 44 P43と同じ3条件でL2とDRAMを比較
new('付録   /   再現実験   /   共有L2の再利用と実行時間','各16 MiBでは、GCなしでも同時実行でL2ヒット率が急落した',
    'P43と同じ3条件で、2本のコピー処理全体のL2読み出しヒット率とDRAM読み出し量を測った。',
    '各処理の入出力は各16 MiBのとき合計32 MiBです。2本では64 MiBになり、共有L2の容量50 MiBを超えます。GCなしで同時実行に切り替えた段階でDRAM読み出し量が約10.5倍になっています。\n'
    'GCによるSM分割を加えると、各16 MiBではヒット率が約0.56ポイント上がり、DRAM読み出し量が約8.52 MiB減りましたが、実行時間は14.83%延びました。これらのカウンタだけから遅れの全てをL2に帰属させることはできません。')
def copy_memory_table(records):
    block(42,131,90,26,'入力 / 本',N,W,14)
    block(132,131,363,26,'L2読み出しヒット率（%）',B,W,15)
    block(495,131,423,26,'DRAM読み出し量（MiB）',T,W,15)
    memory_metrics=['l2_read_pct','dram_read_mib']
    memory_rows=[[z for m in memory_metrics for z in copy_values(r,m)] for r in records]
    table(42,157,[90]+[121]*3+[141]*3,
          ['MiB']+[name for _,name,_ in copy_modes]*2,
          [[r['mib']]+[f'{z:,.2f}' for z in values] for r,values in zip(records,memory_rows)],
          rh=23,sz=15,hi=(4,),accent=tuple((i+1,j+1) for i,values in enumerate(memory_rows)
                                         for j in [values.index(max(values[:3])),3+values[3:].index(min(values[3:]))]))
    box(494,157,1,230,L)
    bullet(392,'Nsight Computeの別計測3回の中央値。緑は各行の最良値。DRAM行ヒット率は取得不可。')
copy_memory_table(grid114)
h1,h2,h3=copy_values(v,'l2_read_pct')
d1,d2,d3=copy_values(v,'dram_read_mib')
takeaway(f'各16 MiBの① → ②　L2ヒット率は{h1:.2f}% → {h2:.2f}%。DRAM読み出し量は{d2/d1:.2f}倍。',
         f'②から③ではL2ヒット率が{h3-h2:.2f}ポイント上がったが、実行時間は{tc-tb:,.2f} µs延びた。')

# 45 新たに計測した同時実行のみの対照実験。P43と測定回を混ぜない。
block_path='../../copy_interference/block_compare/'
copy_sizes=[int(r['mib']) for r in baseline]
diag={(int(r['mib']),r['config']):r for r in read(block_path+'summary.csv')}
reduction={int(r['mib']):r for r in read(block_path+'block_effect.csv') if r['comparison']=='gc'}
control={(int(r['mib']),int(r['blocks_each'])):r for r in read(block_path+'gc_effect.csv')}
def datum(m,c,k='total_us'):return float(diag[m,c][k])
def val(m,c,k='total_us'):return f'{datum(m,c,k):,.2f}'
def cp16(c,k='total_us'):return val(16,c,k)
assert len(diag)==63 and len(control)==18 and sorted(reduction)==copy_sizes
for m in copy_sizes:
    assert datum(m,'split114','trace_a_late_min')==datum(m,'split114','trace_a_late_max')==2
    assert datum(m,'split112','trace_a_late_max')==datum(m,'split112','trace_b_late_max')==0
    assert datum(m,'split114','a_finishes_last')==51 and datum(m,'swap114','a_finishes_last')==0
    assert datum(m,'split112','l2_read_pct')<datum(m,'split114','l2_read_pct')
    assert int(reduction[m]['faster_rounds'])==51

new('付録   /   再現実験   /   遅れの原因を調べる','L2ヒット率は上がったが、Aの最後の2ブロックが遅れた',
    '各16 MiBの同時実行を再測定した。A・Bが各114ブロックのとき、GCの有無で何が変わるか。',
    'P43〜44とは別の測定です。各タスクは1,024スレッドのブロックを起動します。このカーネルで1 SMに同時常駐できる上限は2ブロックです。上限は原因診断のために確認し、スケジューラの入力には使っていません。\n'
    '通常ストリームでは228個が同時に常駐でき、計時用カーネルでも遅れて始まったブロックはありませんでした。GCでSMを分けると、AはBの領域を利用できず、2個がA側で空きができるまで待ちます。\n'
    '2本全体でL2ヒット率が上がり、DRAM読み出しが減っても、Bの短縮は最後に完了するAの遅れを埋められません。')
label(42,128,876,'1 SMに同時に置けるのは最大2ブロック。AとBで合計228ブロックを起動')
block(42,166,164,37,'GCなし',T,W,16)
block(206,166,712,37,'全114 SMを共有　114 × 2 ＝ 228個が同時に実行可能',LB,N,16)
block(42,210,164,43,'GCあり',A,W,16)
block(206,210,356,43,'A　56 SM × 2 ＝ 112個　残り2個が待つ',LA,A,16)
block(562,210,356,43,'B　58 SM × 2 ＝ 116個　2個分が空く',LT,T,16)
label(42,263,876,'同じ114ブロックでも、AはB側の空きを使えない')
sample_cols=['l2_read_pct','dram_read_mib','a_us','b_us','total_us']
table(42,298,[119,136,168,151,151,151],
      ['各16 MiB','L2ヒット率','DRAM読出量','Aの時間','Bの時間','全体時間'],
      [[title]+[cp16(cfg,k)+unit for k,unit in zip(sample_cols,['%',' MiB',' µs',' µs',' µs'])]
       for cfg,title in [('plain114','GCなし'),('split114','GCあり')]],
      rh=30,sz=16,accent=((2,1),(2,2),(1,3),(2,4),(1,5)))
bullet(391,'緑は各列の良い値。時間は51回、L2読み出しヒット率とDRAM読み出し量は別測定3回の中央値。')
takeaway(f"GCでBは{datum(16,'plain114','b_us')-datum(16,'split114','b_us'):.2f} µs短縮したが、Aは{datum(16,'split114','a_us')-datum(16,'plain114','a_us'):.2f} µs延びた。",
         f"両方が終わるまでの時間は{cp16('plain114')} → {cp16('split114')} µs。次に、Aの待ちを減らすため起動数を変える。")

# 46 全サイズの時間と、GC固定・ブロック数固定の対照
new('付録   /   再現実験   /   全9サイズの完了時間','GCありで各112ブロックにすると、全9サイズで短縮した',
    'AとBの同時実行で両方が終わるまでの時間を測り、起動数ごとにGCの有無を比べた。',
    '全条件で入力サイズごとに同じ配列を32回コピーします。GCありのSM配分はAが56、Bが58です。各起動数でGCの有無を比べる場合は①と②または③と④、GCありのまま起動数を変える場合は②と④を比較します。\n'
    '各114ブロックから各112ブロックに変えると、Aの2個の開始待ちが解消し、GCありで全459組の試行が短縮しました。各16 MiBではAとBの終了差が201.34 µsから1.38 µsに縮まりました。全9サイズでL2読み出しヒット率は下がり、DRAM読み出し量は増えています。各スレッドの担当範囲も変わるため、短縮のすべてを開始待ちだけに帰属させることはできません。ただしGCなしでは14 MiB以上で逆に延びました。GCの作成・破棄、転送は含んでいません。')
block(42,130,86,28,'入力 / 本',N,W,14)
block(128,130,280,28,'各114ブロック（µs）',B,W,15)
block(408,130,280,28,'各112ブロック（µs）',T,W,15)
block(688,130,230,28,'GCありで起動数を変更',N,W,15)
time_cfg=['plain114','split114','plain112','split112']
table(42,158,[86,140,140,140,140,110,120],
      ['MiB','① GCなし','② GCあり','③ GCなし','④ GCあり','短縮 (µs)','②→④ 短縮率'],
      [[str(m)]+[val(m,c) for c in time_cfg]+[f(reduction[m]['saved_us']),pct(reduction[m]['saving_pct'])] for m in copy_sizes],
      rh=23,sz=15,hi=(4,),accent=tuple((i+1,1+min(range(4),key=lambda j:datum(m,time_cfg[j]))) for i,m in enumerate(copy_sizes)))
for x in [408,688]:box(x,158,1,230,L)
bullet(392,'各51回の中央値。緑は最短時間。短縮率は丸める前の値で（② − ④）÷ ② × 100とした。')
saved=[float(r['saving_pct']) for r in reduction.values()]
takeaway(f'② → ④では{min(saved):.2f}〜{max(saved):.2f}%短縮。全459組の試行で④が速かった。',
         'Aの2ブロックの待ちが解消し、各16 MiBでAとBの終了時刻の差が201.34 µsから1.38 µsに縮んだ。')

# 47 同じ112ブロックで逐次・同時・同時GCを再測定。
grid112=read('../../copy_interference/grid112/summary.csv')
assert [int(r['mib']) for r in grid112]==copy_sizes
v112=next(r for r in grid112 if r['mib']=='16')
a112,b112,c112=copy_values(v112,'total_us')
gc_delta=max(abs(float(r['only_gc_change_pct'])) for r in grid112 if int(r['mib'])>=14)
new('付録   /   再現実験   /   各112ブロックの実行時間','各112ブロックでは、同時実行の時間差が小さくなった',
    'P43と同じ3条件で、AとBを各112ブロックに統一し、逐次実行も含めてP46とは別に測定した。',
    '各処理は毎回同じ入力から出力へ32回コピーします。各1,024スレッドの112ブロックを起動し、通常ストリームは全114 SMを利用できます。③だけAに56 SM、Bに58 SMを割り当てました。GCの作成・破棄や転送は含みません。\n'
    '①はA完了後にBを実行します。②と③は共通の開始イベントから両方を並行して動かします。全9サイズでこの3条件をラウンドごとにシャッフルし、各51回の中央値で比較しました。\n'
    '8・24・26・28・32 MiBでは両方の同時実行が逐次実行より速く、12・14・16・20 MiBでは逐次実行が最速です。緑は中央値の最小値を示し、統計的な有意差を意味しません。')
copy_time_chart(grid112)
takeaway(f'各16 MiBでは① {a112:,.2f} µs、② {b112:,.2f} µs、③ {c112:,.2f} µs。②と③の差は{abs(c112-b112):.2f} µs。',
         f'14〜32 MiBの時間差は②比で最大{gc_delta:.3f}%。③は8 MiBで1.18%遅く、12 MiBで0.31%速い。')

# 48 P47の3条件に対応するメモリ指標
new('付録   /   再現実験   /   各112ブロックのL2とDRAM','各16 MiBでは、同時実行時のL2ヒット率は約0.5%',
    'P47と同じ3条件で、2本全体のL2読み出しヒット率とDRAM読み出し量を測った。',
    '各16 MiBで同時実行すると、入出力4配列で64 MiBとなり、共有L2の50 MiBを超えます。SMを分割しても同時実行時のヒット率は約0.5%で、DRAM読み出し量は約1,020 MiBです。\n'
    '各8 MiBでは②から③でL2ヒット率が1.54ポイント上がり、DRAM読み出し量は4.07 MiB減りましたが、時間は1.18%延びました。各12 MiBの時間変化率の対応付きブートストラップ95%区間は−0.86〜+0.21%です。起動数の変更による短縮とGCを加えた効果を分けて解釈します。')
copy_memory_table(grid112)
hits112=copy_values(v112,'l2_read_pct')
reads112=copy_values(v112,'dram_read_mib')
takeaway(f'各16 MiBでは①のL2ヒット率は{hits112[0]:.2f}%。②は{hits112[1]:.2f}%、③は{hits112[2]:.2f}%まで下がった。',
         f'DRAM読出量は①の{reads112[0]:,.2f} MiBから②と③で約1,020 MiBに増え、時間は逐次の約{b112/a112:.2f}倍。')

# 49 32回コピーの実測タイムライン
copy_times=[r for r in read('../../copy_interference/timing.csv') if r['reps']=='32']
row=next(r for r in read('../../copy_interference/summary.csv') if r['reps']=='32' and r['mib']=='16')
new('付録   /   再現実験   /   GC配分を固定   /   各16 MiB','GC配分を固定すると、Aの時間は単独時の2.80倍に延びた',
    'P43とは別の試験。単独・逐次・同時の全条件でGCを使い、Aは56 SM、Bは58 SMに制限した。',
    '前半は単独実行と同時実行でのAの時間を比較しています。後半はAとBを両方完了するまでの時間を逐次実行と同時実行で比較したものです。\\n'
    '棒は各条件で全体時間が中央値に最も近い試行です。最初の開始時刻を0として描きました。右端は全体の51回の中央値で、各タスクの中央値の合計とは異なります。延長率の95%区間は41.60〜42.04%でした。')
label(42,133,875,f"① Aだけの所要時間　単独 {f(row['A_total_us'])} µs  →  Bと同時 {f(row['parallel_a_us'])} µs")
label(42,176,875,'② 2本が終わるまでの時間　緑はA、青はB。棒の長さは各タスクの実行時間を示す。')
scale=547/max(float(row[m+'_total_us']) for m in ['serial','parallel'])
for j,(mode,caption) in enumerate([('serial','逐次　A → B'),('parallel','同時　AとB')]):
    sample=min((r for r in copy_times if r['mib']=='16' and r['mode']==mode),
               key=lambda r:abs(float(r['total_us'])-float(row[mode+'_total_us'])))
    base=min(float(sample['start_'+k+'_us']) for k in 'ab')
    y=221+61*j
    txt(42,y,132,35,caption,17,N,1)
    for i,k in enumerate('ab'):
        x=180+(float(sample['start_'+k+'_us'])-base)*scale
        body=['入力Aを32回コピー','入力Bを32回コピー']
        block(x,y+41*i*j,float(sample[k+'_us'])*scale,35,body[i],[T,B][i],W,15)
    txt(735,y,183,35,f(row[mode+'_total_us'])+' µs',21,T if j==0 else N,1,'r')
bullet(373,'棒は全体時間が中央値に最も近い試行。右の数値は両方の完了までの時間の中央値（51回）。')

takeaway('各16 MiBでは2本を重ねて実行しても、個々のコピー処理の遅れを補えなかった。',
         '対象1本の時間比は先行研究で2.15倍、今回は2.80倍。使用したSM数や実装は異なる。')

# 50 追加の対照条件
new('付録   /   再現実験   /   6条件の実測値','同じ114ブロックで同時実行すると、GCなしが全9サイズで速い',
    '全体の時間は51回の中央値（µs）。GCはAに56 SM、Bに58 SMを割り当てた。橙は各16 MiB。',
    '各列は上段がストリームの種類と実行順、下段がAとBの起動ブロック数です。GCなしは通常ストリームで全114 SMを利用できます。GCありは全列で同じSM配分を使います。P43の3条件は左から1、2、4番目の時間列です。右端は起動ブロック数も変えた条件です。\n'
    'GCそのものの影響は、GCなし同時とGCあり同時をどちらも各114ブロックにそろえて比べます。各16 MiBでは1,298.94 µsから1,491.58 µsへ14.83%延びました。9サイズすべてでGCありの方が遅く、この実験でGCの優位性は確認できませんでした。\n'
    '各114ブロックのGCあり同時実行は、GCなし逐次に対し8・24・26・28・32 MiBで短縮しました。これらの条件ではGCなしで同時実行すると、さらに短縮します。')
cols=['plain_serial','plain_parallel','gc_grid114_serial','gc_grid114_parallel','gc_serial','gc_parallel']
for i,cap in enumerate(['入力 / 本','GCなし・逐次','GCなし・同時','GCあり・逐次','GCあり・同時','GCあり・逐次','GCあり・同時']):
    block(42 if i==0 else 138+(i-1)*130,130,96 if i==0 else 130,27,cap,[N,B,T,B,A,B,A][i],W,14)
table(42,157,[96]+[130]*6,['ブロック数']+['各114']*4+['56 / 58']*2,
      [[r['mib']+' MiB']+[f"{float(r[c+'_total_us']):,.2f}" for c in cols] for r in baseline],
      rh=23,sz=14,hi=(4,),accent=tuple((i+1,1+min(range(6),key=lambda j: float(r[cols[j]+'_total_us']))) for i,r in enumerate(baseline)))
bullet(392,'P43は左から1・2・4番目の時間列。右端の条件では起動ブロック数もAが56、Bが58に変わる。')
takeaway('各16 MiBでGCを加えると、同時実行時間は1,298.94 → 1,491.58 µs（14.83%延長）。',
         '各114ブロックでGCあり同時がGCなし逐次より速かった5サイズでも、GCなし同時が最速。')

# 51–53 付録。ブロック別の時刻は通常の診断、ヒット率は再利用の対照実験。
reuse_rows=read('../../copy_interference/reuse/summary.csv')
assert [int(r['mib']) for r in reuse_rows]==copy_sizes
reuse16=next(r for r in reuse_rows if r['mib']=='16')
def reuse_value(key):
    return float(reuse16[key])
late_input=int(reuse16['late_input_kib'])
extra_reads=reuse_value('fresh114_dram_read_mib')-reuse_value('repeat114_dram_read_mib')
new('付録   /   再現実験   /   1　再利用の仮説','なぜ112ブロックにするとL2ヒット率が下がるのか',
    '各16 MiBの同時実行でAを56 SM、Bを58 SMに固定し、各114から各112ブロックに変えた。',
    'P45〜46の実験で、各114ブロックのときにAで遅れて始まる2個を調べました。各16 MiBではブロックID 112と113が担当する入力は合計280 KiBです。両方の配列を合わせても560 KiBです。\n'
    '他の全ブロックが終了してから、この2個の最後が終わるまでの時間を計時用カーネルで測りました。2個は他の処理が終わる前に開始する場合もあります。ここで示すのは最後にこの2個の一部または両方だけが残った時間です。\n'
    'ブロック数を減らしても、一定間隔で次の配列要素を処理するため、全体のコピー量は同じです。各スレッドが担当する位置と範囲は変わります。')
label(42,130,876,'各114ブロック　Aの同時常駐上限は56 SM × 2個 ＝ 112個')
for i,(head,desc) in enumerate([('Aの112個とBが実行中','Aの残り2個は空きを待つ'),
                                ('Aの残り2個が開始','他のブロックが順次終了'),
                                ('最後はAの一部だけ','L2を競う相手が減る')]):
    x=42+304*i
    block(x,170,268,36,head,B if i<2 else A,W,BODY)
    block(x,206,268,36,desc,LB if i<2 else LA,N if i<2 else A,BODY)
    if i<2:arrow(x+270,190)
bullet(251,f"他のブロックがすべて終わった後も、Aの処理が{reuse_value('late_only_us_original_trace'):.2f} µs続いた。")
bullet(282,f'最後の2個は入力{late_input} KiB、出力{late_input} KiB。共有L2は50 MiB。時間は計時用カーネル11回の中央値。')
label(42,317,876,'各112ブロック　同じ量のデータを全ブロックで分担')
block(42,353,420,45,'Aの112個が同時に常駐できる',T,W,18)
arrow(464,359)
block(498,353,420,45,'後から2個だけが始まる区間がなくなる',LT,T,18)
takeaway('仮説　各114ブロックでは、最後の2個が同じ入力をL2から繰り返し読めた。',
         'この仮説を確かめるため、各114ブロックのまま、最後の2個が読むアドレスだけを変えた。')

# 52 操作した変数と観測値を区別する。
new('付録   /   再現実験   /   2　再利用の切り分け','最後の2個の再利用を止めると、L2ヒット率が下がった',
    '各16 MiB。①と②はAの最後の2個の読出先だけ変え、コピー回数、出力先、SM数をそろえた。',
    '診断用カーネルで、各114ブロックのAのID 112と113を対象にしました。②では最初の31回は互いに重ならない領域を読み、32回目に元の配列を読みます。①と②は同じ回数だけ読み書きし、最終出力が一致することを確認しました。③では各112ブロックに全要素を再配分しました。\n'
    'L2はAとBを合わせた読み出しセクタのヒット率です。最後の2個だけのヒット率は直接測定していません。P45〜46の通常計測と今回の診断はカーネルと計測回が異なるため、診断内で比較します。')
label(42,130,876,'Aの最後の2個が読む入力領域　同じ記号は同じアドレスを示す')
for j,(name,items,colour) in enumerate([('① 同じ入力を読む',['X','X','X','…','X'],B),
                                        ('② 毎回別の入力を読む',['Y1','Y2','Y3','…','X'],A)]):
    y=166+41*j
    block(42,y,232,34,name,colour,W,16)
    for i,item in enumerate(items):
        x=292+126*i
        block(x,y,101,34,item,LB if item=='X' else LA if i!=3 else W,B if item=='X' else A,17)
        if i<4:txt(x+101,y,25,34,'→',17,G,1,'c')
reuse_cases=[('① 各114個　同じ入力','repeat114'),('② 各114個　最後の2個だけ別の入力','fresh114'),
             ('③ 各112個　全体を再配分','repeat112')]
table(42,257,[430,225,221],['条件（A・Bとも32回コピー）','L2読み出しヒット率','DRAM読み出し量'],
      [[name,f"{reuse_value(cfg+'_hit_pct'):.3f}%",f"{reuse_value(cfg+'_dram_read_mib'):,.2f} MiB"] for name,cfg in reuse_cases],
      rh=32,sz=16,accent=((1,1),(1,2)))
bullet(390,'Nsight Computeで2本全体を測定した5回の中央値。P45〜46とは別の診断用カーネルを使用。')
takeaway(f"① → ②でL2ヒット率は{reuse_value('repeat_minus_fresh_pt'):.3f}ポイント低下し、DRAM読み出しは{extra_reads:.2f} MiB増えた。",
         f'最後の2個が初回以降に読む量は{late_input} KiB × 31回 ＝ {late_input*31/1024:.2f} MiB。実測した増加量とほぼ一致した。')

# 53 入力サイズにより説明できる範囲が異なる。
new('付録   /   再現実験   /   3　全9サイズの結果','最後の2個の再利用だけでは説明できない場合もある',
    '①と②で最後の2個の再利用の影響を、①と③で各114から各112ブロックに変えた影響を比較する。',
    '各列の値はAとBの全体の読み出しヒット率です。差は丸め前の値から求めています。①と②ではグリッド寸法を固定しています。①と③ではスレッドごとの担当範囲も変わるため、2つの差を足し合わせて寄与率を求めることはできません。\n'
    '各12 MiBでは、4配列の合計48 MiBはL2容量の50 MiBに近い値です。残りの差がどの要因で生じるかはこの試験では判断できません。各16 MiBでは通常測定の完了時間とブロックの記録から、最後の2個の開始待ちを解消したことが短縮の主因と考えられます。')
block(42,132,86,27,'入力 / 本',N,W,14)
block(128,132,464,27,'L2読み出しヒット率（%）',B,W,15)
block(592,132,326,27,'①からの低下幅（ポイント）',T,W,15)
reuse_keys=['repeat114_hit_pct','fresh114_hit_pct','repeat112_hit_pct','repeat_minus_fresh_pt','repeat_minus_112_pt']
table(42,159,[86,140,180,144,163,163],['MiB','① 114個・通常','② 114個・別の入力','③ 112個・通常','① − ②','① − ③'],
      [[r['mib']]+[f(r[k],3) for k in reuse_keys] for r in reuse_rows],
      rh=23,sz=15,hi=(2,),accent=tuple((i+1,1+max(range(3),key=lambda j:float(r[reuse_keys[j]]))) for i,r in enumerate(reuse_rows)))
box(592,159,1,230,L)
bullet(391,'各12 MiBでの低下幅は、最後の2個の読出先の変更で0.615ポイント、起動数の変更で3.619ポイント。')
takeaway('各16 MiBでは、最後の2個がL2を再利用しても、完了を待つ分だけ全体が遅れた。',
         f"P45〜46で各112個にすると、L2ヒット率は{cp16('split114','l2_read_pct')}%から{cp16('split112','l2_read_pct')}%に低下。時間は{pct(reduction[16]['saving_pct'])}短縮した。")

# 54–74 Matched remeasurement, separate from the selected inputs of the first trial.
assert len(pages)==METHOD_INDEX-1 and list(app_labels)==paired.jobs
paired_rows=paired.collect(paired.directory)
paired_values={(r['method'],r['job']):r for r in paired_rows}
paired_totals=paired.summarize(paired_rows)
method_notes={
    'parent':'根を順に振り分け、子は最小IDの親のストリームを継ぐ。',
    'nimble':'推移簡約と最大マッチングで処理列を作り、最大5本のストリームに割り当てる。',
    'scf':'始点からの段数が少ない順に選び、最も早く使える列に配置する。',
    'rank':'残り段数と子の数で優先順位を決め、担当件数が最少の列に置く。',
    'hlf':'各タスクを1単位、通信コストを0としたHEFTとPEFTは、7例すべてでHLFNETと同じ計画になった。',
    'cpop':'各タスクを1単位とし、クリティカルパス上のタスクを同じ列にまとめる。',
    'rr':'依存順を守り、タスクID順にストリームを巡回して割り当てる。',
    'hlf_shared':'HLFNETの担当を保ち、入力の共有量に応じて最初の2タスクの投入順を決める。',
    'edge':'直前の段で親がいる列を優先し、共有量による順序変更は行わない。',
    'proposed':'親子を連続配置し、共有入力を登録した処理では最初の2タスクの順序も決める。'}
common_notes=('P25の7例を選び直さず、別の試験で逐次、各配置のGCなし、同じ配置に提案SM配分を適用した場合を測定しました。'
    '全方式で最初の3例は64 SM、後の4例は56 SMを選びました。同じ入力・担当・投入順・SM数の実行計画は1回だけ測定対象とし、結果を共用しました。'
    'GPU時間は5回の準備後に順序を変えて51回測った中央値で、GC作成・破棄、入力転送は含みません。メモリ指標はNsight Computeの別計測3回の中央値です。'
    '同一試験内の分子と分母から計算したため、本編の測定値とは差があります。')
new('付録   /   タスク配置別の追加実験   /   一覧','P25の7例で、各手法にGCを加えるとどれだけ速くなるか',
    '各手法の担当と投入順を保ち、GCなしと比べた。ページ欄の左が逐次比のグラフ、右が実測値の表。',
    common_notes+'\n各タスクを1単位、通信コストを0としたHEFTとPEFTは、HLFNETと全入力で同じ計画になりました。3方式の結果をまとめて示します。P32の全63条件の試験とは入力数も比較の基準も異なります。時間と読出量は比の幾何平均、L2差は算術平均です。')
def index_row(idx,key,title):
    z=paired_totals[key]
    return [f'{METHOD_INDEX+1+2*idx} / {METHOD_INDEX+2+2*idx}',title,signed_pt(z['l2_change_pt']),pct(z['dram_saving_pct']),
            pct(z['gc_saving_pct']),f"{z['faster']} / 7",f"{z['triple']} / 7"]
index_rows=[index_row(i,m,title) for i,(m,title) in enumerate(paired.methods.items())]
table(42,129,[93,226,104,125,119,87,122],['ページ','タスク配置','L2差 (pt)','読出削減率','時間短縮率','短縮数','3指標改善'],
      index_rows,26,15,align='clrrrrr',
      accent=tuple((i+1,col) for col in (2,3,4) for i,row in enumerate(index_rows)
                   if row[col]==max((r[col] for r in index_rows),key=lambda x:float(x.rstrip('%').replace('−','-')))))
takeaway('HEFTとPEFTは単位コストでHLFNETと同じ配置・投入順になり、測定値を共用した。',
         '本編とは別に測定した。時間と読出量は比の幾何平均、L2差は算術平均。負の短縮率は延長。')
def method_pair(m,title):
    values={j:paired_values[m,j] for j in app_labels}
    number=len(pages)+1
    notes=method_notes[m]+'\n'+common_notes
    qualifier='   /   1タスク＝1単位' if m in ('hlf','cpop') else ''
    new('付録   /   タスク配置別の追加実験   /   P25と同じ7例'+qualifier,
        title+'のSpeedup（逐次実行基準）','',notes+'\n棒の高さは逐次の時間を各方式の時間で割った値です。1倍を超えると逐次実行より高速です。')
    speedup_chart(values,[('逐次実行',B,'serial_speedup'),('手法単体（GCなし）',T,'base_speedup'),('手法＋GC（提案SM配分）',A,'test_speedup')])
    new(f'付録   /   タスク配置別の追加実験   /   P{number}と同じ7例',
        title+'にGCを加えた効果',
        '左は手法単体、右は提案SM配分を加えた結果。短縮率と読出削減率は単体比で、負なら増加。',
        notes+'\nオレンジ色の行はこの7例で時間短縮率が最大の入力です。3指標改善はL2上昇、読出量減少、時間短縮がそろった件数です。')
    best=1+max(range(7),key=lambda i:values[paired.jobs[i]]['gc_saving_pct'])
    max_cells=tuple((1+max(range(7),key=lambda i:values[paired.jobs[i]][k]),c)
                    for k,c in [('l2_change_pt',3),('dram_saving_pct',4),('gc_saving_pct',6)])
    measurement_table(values,'アプリケーション',best,max_cells)
    r=paired_totals[m]
    ncc=values['pipeline']['gc_saving_pct']
    delta='短縮' if ncc>=0 else '延長'
    rule=method_notes[m] if m!='hlf' else '1タスク1単位、通信コスト0のHEFTとPEFTは、全7例でHLFNETと同じ計画になった。'
    takeaway(f"7例中{r['faster']}例で時間短縮、{r['triple']}例で3指標が改善。NCC画像照合は{abs(ncc):.2f}%{delta}。",rule)
for method,caption in paired.methods.items():method_pair(method,caption)

assert len(pages)==TOTAL
assert all(name in pages[target-1]['title'] for name,target in contents)
assert all(not p['section'].startswith('付録') for p in pages[:35])
assert all(p['section'].startswith('付録') for p in pages[35:])
assert all('再現実験' in p['section'] for p in pages[41:METHOD_INDEX-1])

def source_link(page,text):
    if text.startswith('出典　'):return page.get('source')
    return page.get('refs',{}).get(text)

def render_pptx():
    prs=Presentation()
    prs.slide_width=Pt(WID);prs.slide_height=Pt(HEI)
    prs.core_properties.title=pages[0]['title']
    prs.core_properties.author='GCスケジューリング研究'
    for index,p in enumerate(pages):
        slide=prs.slides.add_slide(prs.slide_layouts[6])
        slide.notes_slide.notes_text_frame.text=p['notes']
        for kind,x,y,w,h,*args in p['shapes']:
            bounds=[Pt(v) for v in (x,y,w,h)]
            if kind=='rect':
                sh=slide.shapes.add_shape(MSO_SHAPE.RECTANGLE,*bounds)
                sh.fill.solid();sh.fill.fore_color.rgb=RGBColor.from_string(args[0])
                sh.line.fill.background()
                style=sh._element.find('{http://schemas.openxmlformats.org/presentationml/2006/main}style')
                if style is not None:sh._element.remove(style)
            else:
                t,sz,c,b,a=args
                sh=slide.shapes.add_textbox(*bounds);sh.name=t[:42]
                tf=sh.text_frame
                tf.margin_top=tf.margin_bottom=tf.margin_left=tf.margin_right=0
                tf.auto_size=MSO_AUTO_SIZE.NONE;tf.word_wrap=False
                tf.vertical_anchor=MSO_ANCHOR.MIDDLE
                para=tf.paragraphs[0]
                para.alignment={'c':PP_ALIGN.CENTER,'r':PP_ALIGN.RIGHT,'l':PP_ALIGN.LEFT}[a]
                para.space_before=para.space_after=Pt(0)
                para.line_spacing=1.0
                run=para.add_run();run.text=t
                ft=run.font;ft.name='Yu Gothic';ft.size=Pt(sz);ft.bold=bool(b);ft.color.rgb=RGBColor.from_string(c)
                if url:=source_link(p,t):
                    run.hyperlink.address=url
                props=run._r.get_or_add_rPr();props.set('lang','ja-JP')
                ea=OxmlElement('a:ea');ea.set('typeface','Yu Gothic');props.append(ea)
    if len(pages)==TOTAL:
        for shape in prs.slides[1].shapes:
            if shape.has_text_frame and shape.text:
                for y,name,target in toc_rows:
                    if shape.top==Pt(y):
                        shape.click_action.target_slide=prs.slides[target-1]
        targets={row[0]:i for i,row in enumerate(index_rows)}
        for shape in prs.slides[METHOD_INDEX-1].shapes:
            if shape.has_text_frame and shape.text in targets:
                shape.click_action.target_slide=prs.slides[METHOD_INDEX+2*targets[shape.text]]
    prs.save(OUT.with_suffix('.pptx'))
    deck=Presentation(OUT.with_suffix('.pptx'))
    assert len(deck.slides)==len(pages)
    for s,p in zip(deck.slides,pages):
        assert [sh.text for sh in s.shapes if sh.has_text_frame and sh.text]==[z[5] for z in p['shapes'] if z[0]=='text']
        assert s.notes_slide.notes_text_frame.text==p['notes']

def render_pdf():
    src=['#set page(width:960pt,height:540pt,margin:0pt)','#set text(font:"Noto Sans CJK JP",lang:"ja",top-edge:0.85em,bottom-edge:0.15em)','#set document(title:'+json.dumps(pages[0]['title'],ensure_ascii=False)+')']
    for i,page in enumerate(pages):
        if i:src.append('#pagebreak()')
        for kind,x,y,w,h,*args in page['shapes']:
            if kind=='rect':
                item=f'rect(width:{w}pt,height:{h}pt,fill:rgb("#{args[0]}"),stroke:none)'
            else:
                t,sz,c,b,a=args
                weight='bold' if b else 'regular'
                align={'l':'left','r':'right','c':'center'}[a]
                item=f'block(width:{w}pt,height:{h}pt,clip:false,align({align}+horizon,text(size:{sz}pt,weight:"{weight}",fill:rgb("#{c}"),{json.dumps(t,ensure_ascii=False)})))'
                if url:=source_link(page,t):
                    item=f'link({json.dumps(url)},{item})'
            src.append(f'#place(top+left,dx:{x}pt,dy:{y}pt,{item})')
    pdf=typst.compile(('\n'.join(src)).encode())
    doc=pymupdf.open(stream=pdf,filetype='pdf')
    assert len(doc)==len(pages)
    doc.set_toc([[1,p['title'],i+1] for i,p in enumerate(pages)])
    if len(pages)==TOTAL:
        toc=doc[1]
        for y,name,target in toc_rows:
            toc.insert_link({'kind':pymupdf.LINK_GOTO,'page':target-1,'to':pymupdf.Point(0,0),
                             'from':pymupdf.Rect(LEFT,y,LEFT+CONTENT,y+63)})
        # Jump from the page-number cells directly to each chart or table.
        overview=doc[METHOD_INDEX-1]
        for n in range(len(paired.methods)):
            y=129+26*(1+n)
            for k in (0,1):
                left,right=(42,89) if k==0 else (89,135)
                overview.insert_link(dict(kind=pymupdf.LINK_GOTO,
                    page=METHOD_INDEX+n*2+k,to=pymupdf.Point(0,0),**{'from':pymupdf.Rect(left,y,right,y+26)}))
    OUT.with_suffix('.pdf').write_bytes(doc.tobytes(garbage=4,deflate=True))
    if len(pages)==TOTAL:
        controls=pymupdf.open()
        controls.insert_pdf(doc,from_page=5,to_page=9)
        controls.set_toc([[1,p['title'],i+1] for i,p in enumerate(pages[5:10])])
        OUT.with_name('gc_sm_experiments.pdf').write_bytes(controls.tobytes(garbage=4,deflate=True))
        overview_pdf=pymupdf.open()
        overview_pdf.insert_pdf(doc,from_page=5,to_page=13)
        overview_pdf.set_toc([[1,p['title'],i+1] for i,p in enumerate(pages[5:14])])
        OUT.with_name('gc_sm_overview.pdf').write_bytes(overview_pdf.tobytes(garbage=4,deflate=True))
        study=pymupdf.open()
        study.insert_pdf(doc,from_page=5,to_page=22)
        study.set_toc([[1,p['title'],i+1] for i,p in enumerate(pages[5:23])])
        OUT.with_name('gc_sm_frontier.pdf').write_bytes(study.tobytes(garbage=4,deflate=True))
        appendix=pymupdf.open()
        appendix.insert_pdf(doc,from_page=METHOD_INDEX-1)
        appendix.set_toc([[1,p['title'],i+1] for i,p in enumerate(pages[METHOD_INDEX-1:])])
        OUT.with_name('gc_method_cases.pdf').write_bytes(appendix.tobytes(garbage=4,deflate=True))
    return doc

def viewer(doc):
    from PIL import Image
    contact=Image.new('RGB',(4*492,((len(doc)+3)//4)*282),'#ccd7e6')
    slides=[]
    for i,p in enumerate(doc):
        thumb=p.get_pixmap(matrix=pymupdf.Matrix(.5,.5))
        contact.paste(Image.frombytes('RGB',(thumb.width,thumb.height),thumb.samples),(i%4*492+6,i//4*282+6))
        pix=p.get_pixmap(matrix=pymupdf.Matrix(2,2))
        png=pix.tobytes('png')
        if 'preview' in pages[i]:
            OUT.with_name(pages[i]['preview']).write_bytes(png)
        url=base64.b64encode(png).decode()
        links=''
        if i==1:
            links=''.join(f'<a href="#{target}" aria-label="{name}" style="left:{LEFT/WID:.3%};width:{CONTENT/WID:.3%};top:{y/HEI:.3%};height:{63/HEI:.3%}"></a>'
                          for y,name,target in toc_rows)
        slides.append('<section'+(' hidden' if i else '')+'><img alt="'+html.escape(pages[i]['title'])+'" src="data:image/png;base64,'+url+'">'+links+'</section>')
    contact.save('/tmp/gc_deck_contact.png')
    OUT.with_suffix('.html').write_text('''<!doctype html><html lang="ja"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>'''+html.escape(pages[0]['title'])+'''</title>
<style>
body{margin:0;background:#00183e;color:white;font-family:system-ui,sans-serif}
main{display:grid;height:calc(100dvh - 56px);place-items:center}
section a{position:absolute}section a:is(:focus-visible,:hover){outline:2px solid #416597;background:#4165970d}
section{position:relative;width:min(100vw,calc((100dvh - 56px) * 16 / 9))}img{width:100%;display:block}
nav{display:flex;align-items:center;justify-content:center;gap:22px;height:56px}
button{background:#174179;border:0;padding:8px 15px;color:white;font:inherit;cursor:pointer;border-radius:6px}
button:disabled{opacity:.45}button:hover{background:#c40029}
@media(max-width:540px){nav{gap:6px}button{padding:7px;font-size:14px}}
@media print{main{display:block;height:auto}nav{display:none}section[hidden],section{display:block;width:100%;break-after:page}@page{size:landscape;margin:0}}
</style><main>'''+''.join(slides)+'''</main>
<nav><button id="toc">目次</button><button id="prev">← 前へ</button><output aria-live="polite"></output><button id="next">次へ →</button><button id="full">全画面</button></nav>
<script>
const slides=Array.from(document.querySelectorAll("section")), q=s=>document.querySelector(s);
let idx=0;
function show(i){
 idx=Math.max(0,Math.min(slides.length-1,i));
 slides.forEach((s,j)=>s.hidden=j!==idx);
 q("output").textContent=(idx+1)+" / "+slides.length;
 q("#prev").disabled=idx===0;q("#next").disabled=idx===slides.length-1;
 location.hash=String(idx+1);
}
function fromHash(){show((parseInt(location.hash.slice(1))||1)-1)}
onhashchange=fromHash;fromHash();
q("#prev").onclick=()=>show(idx-1);q("#next").onclick=()=>show(idx+1);
q("#full").onclick=()=>document.fullscreenElement?document.exitFullscreen():document.documentElement.requestFullscreen();
q("#toc").onclick=()=>show(1);
q("main").onclick=e=>{if(!e.target.closest("a"))show(idx+(e.clientX<innerWidth*.3?-1:1))};
onkeydown=e=>{
 if(["ArrowRight","PageDown"," "].includes(e.key)){e.preventDefault();show(idx+1)}
 if(["ArrowLeft","PageUp"].includes(e.key)){e.preventDefault();show(idx-1)}
 if(e.key==="Home")show(0);if(e.key==="End")show(slides.length-1);
};
</script></html>''')
if __name__=='__main__':
    render_pptx()
    viewer(render_pdf())
    print('Rendered',len(pages),'slides.')
