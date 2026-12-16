"""Standalone presentation. Run from experiments/gc_two_stage/summary.
The original slide sets stay intact. Reuse their charts and speaker notes.
"""
from copy import deepcopy
from pathlib import Path
import re, sys, base64
import pymupdf
from PIL import Image
from pptx import Presentation
from slides import (pages, new, txt, box, block, table, bullet, takeaway, arrow,
                    N, I, G, RED, PAPER, B, A, T, LA, LB, LT, W, L, BODY, f, pct)
import slides as d
from rounds_bars import comparison_data
main=deepcopy(pages)
pages.clear()
out=Path('../../../paper/gc_research_draft')
d.OUT=out
# Positions refer to the original content sequence, before chapter breaks.
chapter_info=[('background_overview','背景'),('background_summary','関連研究'),('proposal_overview','提案手法'),(17,'評価'),(30,'まとめ')]
themis='https://www.cs.sjtu.edu.cn/~leng-jw/resources/Files/wzhao_ipdps19.pdf'
nimble='https://proceedings.neurips.cc/paper_files/paper/2020/file/5f0ad4db43d8723d18169b2e4817a160-Supplemental.pdf'
# Numbered sources are linked both at the point of use and in the bibliography.
docs='https://docs.nvidia.com/cuda/'
refs=[
('Elvinger et al.','SoCC 2025, §4.3, Fig. 3','Understanding GPU Resource Interference One Level Deeper',d.STUDY_URL),
('Mascareñas González et al.','WCET 2023, §4.2','Exploring iGPU Memory Interference Response to L2 Cache Locking',
 'https://drops.dagstuhl.de/entities/document/10.4230/OASIcs.WCET.2023.3'),
('Tripathy et al.','ACM TACO, 2021','PAVER: Locality Graph-based Thread Block Scheduling for GPUs',d.paver_url),
('Huzaifa et al.','ACM TACO, 2020, §4.3','Inter-kernel Reuse-aware Thread Block Scheduling',d.reuse_url.split('#')[0]+'#page=7'),
('Liang et al.','IEEE TPDS, 2015, §§2–3','Efficient GPU Spatial-Temporal Multitasking',d.liang_url),
('Zhao et al.','IPDPS 2019, §§V–VII','Themis: Predicting and Reining in Application-level Slowdown on Spatial Multitasking GPUs',themis),
('Zhang et al.','JPDC, 2025, 105158','SPSRR: An Effective Streaming Multiprocessor Partitioning Based on On-chip Storage Resource Requirement of Kernels',
 'https://doi.org/10.1016/j.jpdc.2025.105158'),
('Rogers et al.','MICRO 2012','Cache-Conscious Wavefront Scheduling','https://engineering.purdue.edu/tgrogers/publication/rogers-micro-2012/'),
('Adam et al.','Communications of the ACM, 1974','A Comparison of List Schedules for Parallel Processing Systems','https://doi.org/10.1145/361604.361619'),
('Kwon et al.','NeurIPS 2020, §4.2, Appendix A','Nimble: Lightweight and Parallel GPU Task Scheduling for Deep Learning',nimble),
('Di Dio Lavore et al.','Computing Frontiers, 2025','Multi-GPU Greedy Scheduling Through a Polyglot Runtime','https://doi.org/10.1145/3719276.3725199'),
('NVIDIA','CUDA Programming Guide, §4.7','Green Contexts',docs+'cuda-programming-guide/04-special-topics/green-contexts.html'),
('NVIDIA','CUDA Driver API','Green Contexts — SM resource partitioning',docs+'cuda-driver-api/cuda_driver_api/group__CUDA__GREEN__CONTEXTS.html'),
('NVIDIA','CUDA Runtime API','Occupancy — cudaOccupancyMaxActiveBlocksPerMultiprocessor',docs+'cuda-runtime-api/cuda_runtime_api/group__CUDART__OCCUPANCY.html'),
('Demouth','NVIDIA Technical Blog, 2014','CUDA Pro Tip: Minimize the Tail Effect',d.demouth),
('NVIDIA','Nsight Compute','Profiling Guide',d.occupancy_url),
('NVIDIA','CUDA Programming Guide, §1.2.2.1','Programming Model — Thread Blocks and Grids',
 docs+'cuda-programming-guide/01-introduction/programming-model.html#thread-blocks-and-grids'),
('NVIDIA','PTX ISA, §9.7.10.1','Cache Operators — ld.cg and st.cg',docs+'parallel-thread-execution/index.html#cache-operators'),
('NVIDIA','Hopper Tuning Guide, §1.4.1.1','Hopper Tuning Guide — Occupancy',docs+'hopper-tuning-guide/index.html#occupancy'),
('Zhong et al.','ACM TOPLAS, 2009','Program Locality Analysis Using Reuse Distance',
 'https://www.cs.rochester.edu/~cding/Documents/Publications/toplasDPLA.pdf#page=2')]
def center(x,y,w,h,t,c=N,b=True,size=18):
    txt(x,y,w,h,t,size,c,b,'c')

def add(section,title,lead,notes,hardware=False):
    new(section,title,lead,notes,device='H100 PCIe   /   114 SM' if hardware else '')

def amend(p,changes):
    def update(t):
        for a,b in changes.items(): t=t.replace(a,b)
        return t
    for k in ('title','section','notes'):p[k]=update(p[k])
    p['shapes']=[(*z[:5],update(z[5]),*z[6:]) if z[0]=='text' else z for z in p['shapes']]

def reuse(n,section=None,changes=None,source=main):
    p=deepcopy(source[n-1])
    p.pop('preview',None)
    if changes:amend(p,changes)
    pages.append(p)
    if section:p['section']=section
    for i,z in enumerate(p['shapes']):
        if z[0]=='text' and z[2]==510:
            if z[1]==866:p['shapes'][i]=(*z[:5],str(len(pages)),*z[6:])
            elif z[1]==42 and section:p['shapes'][i]=(*z[:5],section,*z[6:])
    return p

def source(name,url):
    pages[-1].setdefault('refs',{})[name]=url

def cite(*ids):
    """Print a short source line and keep individual links in the notes, PDF and PowerPoint."""
    x=42
    for idx in ids:
        author,journal,title,url=refs[idx-1]
        tag=f'[{idx}] {author}  {journal}'
        if len(ids)>2:tag=f'[{idx}] {author}  '+journal.split(',')[0]
        w=d.font(False).getlength(tag)*.125+18
        assert x+w<=950,(len(pages),tag,x+w)
        txt(x,477,w,22,tag,12,G)
        source(tag,url)
        x+=w
        pages[-1]['notes']+=f'\n[{idx}] {author}  {title}. {journal}\n{url}'
    pages[-1]['sources']=ids

def line(y,*lines,bold=False):
    for i,t in enumerate(lines):
        if i==0:bullet(y,t,c=N if bold else I,b=bold)
        else:
            txt(64,y+i*27,854,27,t,18,N if bold else I,bold)
            assert pages[-1]['shapes'][-1][6]==18,(len(pages),t)

def end(y,*lines):
    box(42,y-10,876,1,L)
    line(y,*lines,bold=True)

def paper_table(y,widths,columns,rows,rh=35,sz=16,align=None,hi=(),accent=(),x=42,accent_color=T):
    """A ruled table with labels and units kept on the axes, no card backgrounds."""
    assert x + sum(widths) <= 918
    align=align or 'l'+'r'*(len(columns)-1)
    box(x,y,sum(widths),1.5,N)
    v=y
    for j,row in enumerate([columns,*rows]):
        assert len(row)==len(columns)==len(widths)
        u=x
        height=rh[j] if isinstance(rh,tuple) else rh
        for k,(value,w) in enumerate(zip(row,widths)):
            c=N if not j else accent_color if (j,k) in accent else A if j in hi else I
            lines=value if isinstance(value,tuple) else (value,)
            line_h=height/len(lines)
            for i,part in enumerate(lines):
                txt(u+6,v+i*line_h,w-12,line_h,part,sz,c,j==0 or j in hi or (j,k) in accent,align[k])
            u+=w
        v+=height
        box(x,v-1,sum(widths),1,N if j in (0,len(rows)) else L)

def study(y,author,a,b,third=None):
    txt(42,y,876,27,author,18,N,1)
    line(y+29,a,b,*([third] if third else []))

def background_overview():
    add('背景','背景',None,
        'ここでは1本のカーネルを1タスクとして表します。図は、各タスクのブロックが複数のSMで実行され、'
        'それらのSMが同じL2キャッシュを利用する様子を示します。SMの分担は説明用の一例です。'
        'タスクごとにSMを固定したり、L2を分割したりすることを仮定していません。'
        'L2に残っていないデータを再び使う際にはDRAMへのアクセスが必要になり、その待ち時間を隠せない場合に処理が遅れます。'
        '\n［1］'+refs[0][-1]+'\n［16］'+refs[15][-1])
    line(94,'生成AIの発展に伴い、GPUには大規模な学習や推論を高速に処理することが求められている。')
    line(134,'GPUは多数の演算器を備えており、複数のカーネルを同時実行することで、',
         '計算資源の利用効率を高められる。')
    line(201,'一方、複数のカーネルが共有するL2キャッシュで競合すると、再利用するデータが追い出され、',
         'DRAMからの再読み出しによって実行時間が増加する。')

    gpu_diagram('overview')

# Keep the same branches and one shared cache throughout the background.
# The full-size geometry on P4 is preserved, including its original text.
task_ink={'A':'315884','B':'086A60'}
task_fill={'A':'DCE8F5','B':'D9EFE9'}

def gpu_diagram(focus,blocks=None):
    full=focus=='overview'
    numbered=focus in ('compute','cache')
    memory=focus in ('cache','copy')
    ink='3D5066'
    def outline(x,y,w,h,fill,edge=ink):
        box(x,y,w,h,edge)
        box(x+1.2,y+1.2,w-2.4,h-2.4,fill)
    x0,width=(125,710) if full else (42,420)
    top,hw,step=(271,170,116) if full else (87,103,68)
    sy,sw,sh=(323,96,34) if full else (132,58,30)
    ly,lh=(374,38) if full else (175,31)
    dy,dh=(450,35) if full else (235,30)
    branch=sy-(13 if full else 10)
    arrow_h,arrow_size,cap_y,cap_h=(38,24,415,28) if full else (29,22,206,28)
    if blocks:
        top,sy,sh,ly,lh,dy,dh=204,241,44,293,23,337,23
        branch=sy-6
        arrow_h,arrow_size,cap_y,cap_h=22,18,316,21
    for j,mid in enumerate((289,671) if full else (139,365)):
        task='AB'[j]
        desc={'overview':f'カーネル {task}','compute':'行列加算','cache':'行列加算',
              'copy':'コピー','limit':'行列加算'}[focus]
        emph=focus=='compute' or (focus=='limit' and j==1)
        color=task_ink[task] if emph else N
        center(mid-hw,top,2*hw,28,f'タスク {task}（{desc}）',color,True,17)
        stem=top+(30 if full else 27)
        box(mid-.65,stem,1.3,branch-stem+1,ink)
        box(mid-step,branch,step*2,1.3,ink)
        for k,dx in enumerate((-step,0,step)):
            x=mid+dx
            box(x-.65,branch,1.3,sy-branch,ink)
            outline(x-sw//2,sy,sw,sh,task_fill[task] if emph else W)
            label=f'SM {j*3+k+1}' if numbered else 'SM'
            if blocks:
                center(x-sw//2,sy,sw,22,label,N,True,15)
                order=f'{task}{k+1}'+(f'→{task}{k+4}' if blocks==6 else '')
                center(x-sw//2,sy+21,sw,22,order,color,True,14)
            else:
                center(x-sw//2,sy,sw,sh,label,color if emph else I,True,16 if full else 15)
            box(x-.65,sy+sh,1.3,ly-sy-sh,ink)
    outline(x0,ly,width,lh,LA if memory else 'DFE5EB',A if memory else ink)
    name='共有 L2 キャッシュ'+('（50 MiB）' if focus in ('copy','limit') else '')
    center(x0,ly,width,lh,name,A if memory else N,True,18 if full else 17)
    c=A if memory else ink
    center(x0+width//2-18,ly+lh-1,36,arrow_h,'↑',c,True,arrow_size)
    txt(x0+width//2+23,cap_y,323 if full else 187,cap_h,'L2ミス時に再読み出し',15,c)
    outline(x0,dy,width,dh,W,A if memory else ink)
    center(x0,dy,width,dh,'DRAM',A if memory else N,True,17)
    if focus in ('copy','limit'):
        txt(x0+3,206,181,28,'模式図（実機は114 SM）',14,G)
    if not full:
        box(480,94,1,266 if blocks else 169,L)

def agenda(active,chapters):
    _,name=chapter_info[active]
    add('単一GPU向け静的スケジューリング   /   第'+str(active+1)+'章',
        '目次' if active==0 else f'目次｜第{active+1}章　{name}',None,name)
    for j,(y,label,target) in enumerate(chapters):
        here=j==active
        if here:
            box(42,y,876,63,N)
            box(42,y,6,63,RED)
        elif j and j-1!=active:
            box(42,y-6,876,1,L)
        txt(59,y,60,63,f'{j+1:02}',21,W if here else G,1,'c')
        txt(146,y,665,63,label,22,W if here else I,1)
        txt(816,y,76,63,f'P{target}',19,W if here else G,here,'r')

reuse(1)

# The introductory slide poses the two research questions before the examples.
add('研究概要','はじめに',None,
    '生成AIの学習や推論では、独立したタスクを同時に動かすことでGPUの演算資源を活用できます。'
    'ただし、前のタスクが書いたデータを次のタスクが使うまでにL2から追い出されると、DRAMから読み直す必要があります。'
    '本研究の目的は、依存関係を守りながら、単一GPUで最初のタスクを開始してからすべてのタスクが完了するまでの時間を短縮することです。'
    '課題は、並列性を保ちながらL2の競合を抑えるSM配分と、出力を早く再利用できるストリーム割当てを明らかにすることです。'
    'どちらも実行時間の事前計測を使わずに決めることを目指します。')
for y,heading in [(104,'背景'),(228,'目的'),(350,'課題')]:
    txt(42,y,93,27,heading,18,N,1)
for y in (208,330):
    box(42,y,876,1,L)
def intro_point(y,*lines,number=None):
    if number:
        txt(135,y,27,27,number,18,N,1,'c')
    else:
        box(140,y+10.5,6,6,RED)
    for i,t in enumerate(lines):
        txt(166,y+27*i,752,27,t,18,I)
        assert pages[-1]['shapes'][-1][6]==18,t
intro_point(104,'生成AIの学習や推論では、複数のタスクを同時に実行してGPUの演算資源を活用する。',
            'ただし、共有L2キャッシュの競合で後続タスクが使うデータが追い出されると、',
            '外部メモリ（DRAM）からの読み直しで処理が遅れることがある。')
intro_point(228,'単一GPUで、依存関係を持つタスク全体の実行時間を短縮する。',
            'タスクの配置と演算資源の配分を実行前に決め、L2キャッシュのヒット率を高めて',
            'DRAMからの読み直しを減らす。')
intro_point(350,'Green Context（GC）で補助タスクが使える演算単位（SM）の数を制限するとき、',
            '並列性を保ちながらL2の競合を抑えられるSM配分を明らかにする。',number='①')
intro_point(418,'GCの下で、依存関係と重要度をストリーム割当てにどう反映すれば、',
            '先行タスクの出力を後続タスクが早く再利用できるかを明らかにする。',number='②')

# The overview remains on slide 4. The examples follow the same order:
# dependency graph, SM sharing, memory traffic, observed trade-off.
def bg_node(x,y,w,h,label,fill=W):
    box(x,y,w,h,'40566D')
    box(x+1.2,y+1.2,w-2.4,h-2.4,fill)
    center(x,y,w,h,label,N,True,17)

def bg_close(statement,*items):
    """Cite the specific result below the evidence, above the single conclusion."""
    start=445-20*len(items)
    for j,(num,detail) in enumerate(items):
        author,venue,title,url=refs[num-1]
        if num==5 and not detail.startswith('Fig. 1'):url=url.split('#')[0]+'#page=2'
        tag=f'[{num}]  {author}, {title}, {detail}'
        txt(42,start+j*20,876,19,tag,12,G,False,'r')
        source(tag,url)
        pages[-1]['notes']+=f'\n[{num}] {author}. {title}. {venue}\n{url}'
    box(42,454,876,1.1,'718599')
    center(40,458,880,40,statement,A,True,19)
    pages[-1]['sources']=tuple(k for k,_ in items)

def block_intro():
    add('背景   /   タスクとSM','背景｜GPUはタスクの計算をブロック単位でSMに割り当てる',None,
        'ここからは3行3列の行列加算を例に、ブロックとSMの対応を説明します。この研究ではカーネルの実行1回を1タスクとします。'
        'この例のタスクAは、3行3列の行列XとYの同じ位置にある数を足し、行列Aに書き込みます。'
        '例えば1行目は1＋2、2＋3、3＋4という3個の足し算です。1個の足し算を1スレッドが担当します。'
        'この3スレッドをまとめたものがブロックA1です。2行目をA2、3行目をA3が担当します。'
        'ここではプログラム側が1行を1ブロックに対応させ、3ブロックを起動します。'
        'SMはStreaming Multiprocessorの略です。ブロックの割当て先はGPUが決めます。'
        'この図のSM番号や1行に1ブロックという分け方は一例です。SMの資源に余裕があれば複数のブロックを同時に置けます。'
        '次のページでは同じ分け方をした独立なタスクBを追加します。')
    definitions=[
        ('タスク','行列 X と Y の同じ位置の数を足して行列 A を求める処理全体を、タスク A とする。'),
        ('スレッド','計算を分担する実行単位。この例では9個の足し算を9つのスレッドが1個ずつ担当する。'),
        ('ブロック','スレッドの集まり。ここでは1行分の3スレッドをまとめ、3行を A1～A3 で分担する。'),
        ('SM','GPU内の演算装置。1つのブロックに属するスレッドは、すべて同じSMで動く［17］。')]
    for j,(term,definition) in enumerate(definitions):
        y=83+26*j
        box(42,y+10,6,6,RED)
        txt(61,y,94,26,term,18,N,True)
        txt(160,y,758,26,definition,18,I)
        assert pages[-1]['shapes'][-1][6]==18,definition

    # Matrix rows are aligned with the block names. Expand the first block below
    # the matrix, then trace the same block to its position in the GPU.
    first=MX
    second=MY
    result=mat_sum(first,second)
    blue=task_ink['A']
    pale=task_fill['A']
    stroke='536882'
    def frame(x,y,w,h,fill,edge):
        box(x,y,w,h,edge)
        box(x+1,y+1,w-2,h-2,fill)
    for x,caption,matrix in zip([42,170,298],('入力 X','入力 Y','出力 A'),(first,second,result)):
        center(x,196,94,24,caption,N,True,16)
        box(x+2,224,90,27,pale)
        for edge,foot in [(x,x),(x+92.5,x+86)]:
            box(edge,222,1.5,85,N)
            for y in (222,305.5):
                box(foot,y,8,1.5,N)
        for j,row in enumerate(matrix):
            for i,value in enumerate(row):
                center(x+5+28*i,224+27*j,28,27,str(value),N if not j else I,j==0,17)
    for x,t in [(136,'＋'),(264,'＝')]:
        center(x,222,34,85,t,N,True,20)
    center(400,196,78,24,'ブロック',N,True,16)
    for j in range(3):
        y=224+j*27
        box(393,y+13,19,1,blue if not j else L)
        block(412,y+1,55,25,f'A{j+1}',blue if not j else LB,W if not j else blue,16)
    frame(42,322,425,98,W,blue)
    block(42,322,425,30,'ブロック A1 が担当する1行目の計算',blue,W,16)
    for i,(a,b,v) in enumerate(zip(first[0],second[0],result[0])):
        x=43+i*141
        if i:
            box(x,358,1,55,L)
        center(x,355,141,27,f'スレッド {i+1}',I,False,16)
        center(x,383,141,29,f'{a} ＋ {b} ＝ {v}',N,True,18)

    # Use exactly the same six SM positions as the following comparison.
    box(482,201,1,219,L)
    center(498,196,420,24,'6基のSMへの割当て例',N,True,17)
    for j,mid in enumerate((595,821)):
        left=mid-97
        if j==0:
            center(left,227,194,25,'3行を3基で並列に計算',blue,True,16)
        else:
            center(left,227,194,25,'残りの3基は空き',G,True,16)
        for k,dx in enumerate((-68,0,68)):
            x=mid+dx
            frame(x-29,261,58,59,W if not j else 'EFF2F6',stroke if not j else '9CABB9')
            center(x-29,262,58,26,f'SM {3*j+k+1}',N if not j else G,True,15)
            if not j:
                block(x-24,289,48,26,f'A{k+1}',blue if not k else pale,W if not k else blue,16)
            else:
                center(x-29,289,58,26,'空き',G,False,15)
            box(x-.6,320,1.2,14,stroke)
    bg_node(498,334,420,30,'共有 L2 キャッシュ','DFE5EB')
    center(690,363,36,27,'↕',stroke,True,19)
    bg_node(498,390,420,30,'DRAM')
    txt(42,425,423,19,'1基のSMで複数のブロックを同時に実行できる場合もある。',12,G)
    bg_close('3ブロックのタスク A が同時に使えるSMは最大3基。空いた3基で別のタスクを実行できる。',
             (17,'§1.2.2.1, Figs. 3–4'))


def sm_schedule(count):
    # The graph stays fixed. Each kernel launches its own grid of blocks.
    # SM numbers denote one possible hardware schedule, never a stream pinning.
    assert count in (3,6)
    txt(42,84,420,23,'① タスクグラフ　A と B は互いに独立',17,N,1)
    txt(500,84,418,23,f'② 各タスクを{count}ブロックに分ける',17,N,1)
    bg_node(42,123,67,33,'開始')
    bg_node(357,123,105,33,'両方完了')
    for j,op in enumerate('AB'):
        y=110+32*j
        c,fill=task_ink[op],task_fill[op]
        center(109,y,42,29,'↗' if not j else '↘',G,True,22)
        block(151,y,164,29,('A ＝ X ＋ Y','B ＝ U ＋ V')[j],fill,c,17)
        center(315,y,42,29,'↘' if not j else '↗',G,True,22)
        txt(500,y,77,29,'タスク '+op,16,c,1)
        center(577,y,36,29,'→',G,True,19)
        for i in range(count):
            block(617+i*51,y,46,29,f'{op}{i+1}',fill,c,16)
    box(42,177,876,1,L)
    txt(42,181,420,24,'③ 同時実行時のブロック配置の例',17,N,1)
    txt(500,181,418,24,'④ 逐次実行と同時実行の時間を比べる',17,N,1)
    gpu_diagram('compute',count)
    for concurrent,y in enumerate((206,287)):
        txt(500,y,142,22,'同時実行' if concurrent else '逐次実行',16,N,1)
        for t in range(2):
            center(644+138*t,y,136,22,f'{t} ～ {t+1} ms',G,False,15)
        for j in range(2):
            v=y+23+j*25
            center(500,v,132,24,'SM 1 ～ 3' if not j else 'SM 4 ～ 6',I,True,16)
            for t in range(2):
                u=644+138*t
                if count==3 and ((not concurrent and j) or (concurrent and t)):
                    if not concurrent:
                        block(u,v,136,24,'空き','E7EBF0',G,15)
                    elif not j:
                        center(u,v,136,49,'完了',T,True,16)
                    continue
                op='AB'[j if concurrent else t]
                first=1+3*(t if concurrent else j)
                block(u,v,136,24,f'{op}{first} ～ {op}{first+2}',task_fill[op],task_ink[op],16)
    box(500,282,418,1,L)

add('背景   /   タスクとSM','背景｜各3ブロックなら、空いているSMで別のタスクを実行できる',None,
    '①開始と両方完了は時間を測る境界で、計算タスクは行列加算AとBの2本です。AからBにもBからAにも依存辺がありません。'
    '②独立なタスクは別のストリームに投入できます。行列の各領域を処理するブロックにA1～A3、B1～B3と名前を付けます。'
    '③実行可能なブロックをGPUがSMに振り分けます。例えばA1はSM 1、B1はSM 4で動きます。'
    'ストリームがSM番号を指定するわけではありません。④説明のため、全6基の各SMが一度に1ブロックを1 msで処理すると仮定します。'
    '実機での常駐上限や測定結果ではありません。')
sm_schedule(3)
line(365,'A と同じく3ブロックで動く B を追加する。A と B は独立なので別のストリームに投入する［10］。')
line(394,'ここでは各SMが一度に1ブロックを1 msで処理すると仮定する。SM 4～6で B を実行できる。')
bg_close('A と B を同時に実行すると、両方が終わるまでの時間が2 msから1 msに縮まる。',
         (10,'NeurIPS 2020, Appendix A'))
add('背景   /   タスクとSM','背景｜各6ブロックなら、A だけで全SMを使い切る',None,
    '①タスクグラフは同じです。②各タスクのブロック数だけを3から6に増やします。1基で一度に1ブロックを1 msで処理する仮定も同じです。'
    '③同時実行の図では各SMの中の矢印がブロックの実行順を表します。A1とA4にデータ依存はありません。'
    '④逐次実行ではAが6基すべてを使ってからBに交代します。同時実行では各タスクが3基ずつ使い、同じSMが2ブロックを順に処理します。'
    '図は模式例です。Liangらはメモリ帯域が飽和してSMを増やしても性能が伸びにくい例を示しています。')
sm_schedule(6)
line(365,'各タスクを3ブロックから6ブロックに増やす。逐次実行では A と B が全6基を1 msずつ使う。')
line(394,'同時実行では各SMが2ブロックを順に処理する。SM 1では A1 の次に A4 が動き、計2 msかかる。')
bg_close('計算だけならどちらも2 msだが、実機ではメモリからのデータ待ちも実行時間に影響する［5］。',
         (5,'TPDS 2015, §2, Fig. 1'))


# Matrix values for the supplementary thread and block example.
MX=((1,2,3),(4,5,6),(7,8,9))
MY=((2,3,4),(3,2,1),(1,1,1))
def mat_sum(x,y):
    return tuple(tuple(a+b for a,b in zip(u,v)) for u,v in zip(x,y))

# Common teaching model for the background slides. All quantities below
# are illustrative, independent of the H100 measurements in the other sections.
def task_a_matrix():
    # Each horizontal region is represented by four elements from the input.
    top,step=166,27
    ink,fill=task_ink['A'],task_fill['A']
    def brackets(x,w):
        for xx in (x,x+w-1.6):
            box(xx,top,1.6,4*step-2,ink)
            for yy in (top,top+4*step-3.6):
                box(x if xx==x else x+w-8,yy,8,1.6,ink)

    box(42,139,876,1,L)
    center(91,140,200,26,'入力行列 X（32 MiB）',N,True,16)
    center(340,140,278,26,'タスク A　各要素を2倍する',N,True,17)
    center(678,140,218,26,'出力行列 2X',N,True,16)
    for k in range(4):
        y=top+k*step
        bg,fg=(ink,W) if k==0 else (fill,ink)
        center(43,y,46,25,f'X{k+1}',ink,True,17)
        for x,w in [(93,196),(340,278),(680,214)]:
            box(x,y,w,25,bg)
        for c in range(4):
            v=1+k+c
            center(95+c*48,y,48,25,str(v),fg,k==0,17)
            center(683+c*52,y,52,25,str(2*v),fg,k==0,17)
        center(292,y,46,25,'→',ink,True,21)
        center(340,y,159,25,f'ブロック A{k+1}',fg,True,16)
        box(499,y+4,1,17,'A1B3C4')
        center(500,y,118,25,f'SM {k+1}',fg,True,16)
        center(620,y,56,25,'→',ink,True,21)
    brackets(91,200)
    brackets(678,218)
    box(42,279,876,1,L)


def matrix_task_graph():
    """Two independent kernels, with common start and completion markers."""
    box(42,246,876,1,L)
    center(146,252,196,25,'入力行列（各32 MiB）',N,True,16)
    center(366,252,226,25,'独立した2つのタスク',N,True,16)
    center(626,252,158,25,'出力行列',N,True,16)

    def matrix(x,y,label,data,ink):
        center(x+4,y,58,72,label,ink,True,20)
        u=x+67
        for side in (0,1):
            box(u+side*74,y+8,1.5,56,ink)
            for h in (8,62.5):
                box(u+side*69,y+h,6.5,1.5,ink)
        for i,row in enumerate(data):
            for j,value in enumerate(row):
                center(u+6+j*32,y+10+i*26,32,26,str(value),I,False,18)

    # The control edges fork and join only at the timing boundaries.
    first,last=319,407
    middle=(first+last)/2
    for x in (128,802):
        box(x,first-.8,1.6,last-first+1.6,G)
    box(106,middle-.8,23,1.6,G)
    center(801,middle-15,32,30,'→',G,True,22)
    bg_node(42,middle-22,65,44,'開始')
    bg_node(835,middle-29,83,58,'両方完了')
    for y,task,name,factor,values in [
            (first-36,'A','X',2,((1,2),(2,3))),
            (last-36,'B','Y',3,((2,1),(3,4)))]:
        ink,fill=task_ink[task],task_fill[task]
        result=tuple(tuple(factor*v for v in row) for row in values)
        center(126,y+21,34,30,'→',G,True,22)
        matrix(164,y,name,values,ink)
        center(310,y+21,53,30,'→',ink,True,24)
        box(366,y,226,72,ink)
        box(367.4,y+1.4,223.2,69.2,fill)
        center(366,y+6,226,28,f'タスク {task}',ink,True,19)
        center(366,y+35,226,29,f'{name} の各要素を{factor}倍する',ink,True,17)
        center(594,y+21,40,30,'→',ink,True,24)
        matrix(635,y,f'{factor}{name}',result,ink)
        box(784,y+35.2,19,1.6,G)
    box(42,453,876,1,L)
    center(42,461,876,35,'タスク A は X を、タスク B は Y を繰り返し読む。図では各行列から 4 要素を抜粋した。',G,False,16)


def comparison_intro():
    add('背景   /   複数タスクの実行方法',
        '背景｜複数タスクの実行方法とL2キャッシュの競合',None,
        '前の図では複数のSMが同じL2を共有していました。複数のタスクを並行して動かすと、'
        '計算の並列性と、再利用したい入力をL2に残せるかどうかが同時に変わります。'
        'タスクグラフの上側は行列Xを入力として各要素を2倍し、別の出力領域に書くタスクAです。'
        '下側は別の行列Yを入力として各要素を3倍し、さらに別の出力領域に書くタスクBです。'
        '入力はそれぞれ32 MiBです。図には各行列の一部分だけを抜粋しています。'
        '再利用の様子を見るため、各タスクは元の入力を繰り返し参照します。出力を次の入力に戻すことはありません。'
        '開始と両方完了は比較の範囲を示します。AとBの間には依存関係がなく、実行順も同時実行もこの図では指定しません。'
        '次のページでタスクAのブロックと入力の対応を示し、同じ2つの演算について逐次実行、同時実行、GCによるSM制限を比較します。')
    statements=[
        ('複数のタスクを同時に実行すると、より多くの SM を利用できる一方、',
         '同時に参照するデータ量が増加する。'),
        ('同時に参照するデータ量が L2 キャッシュ容量を超えると、',
         '再利用するデータが追い出され、DRAM からの再読み出しが発生する。'),
        ('そこで、独立した 2 つの行列演算を例に、',
         '逐次実行、同時実行、Green Context（GC）による SM 制限を行った場合の違いを示す。')]
    for j,lines in enumerate(statements):
        line(82+54*j,*lines)
    matrix_task_graph()


def task_a_memory():
    # Two stages of the same cold read. Only SMs running task A are shown.
    ink,fill=task_ink['A'],task_fill['A']
    idle='E4E8EE'
    box(479.5,288,1,168,L)
    for stage,(title,direction,colour) in enumerate([
            ('① SM が読み出しを要求し、L2 ミスが発生','↓',A),
            ('② DRAM から SM へ転送し、L2 にも保持','↑',ink)]):
        left=42+454*stage
        center(left,282,422,29,title,N,True,17)
        txt(left,312,84,20,'SM',16,N,1)
        txt(left,332,84,23,'ブロック',16,N,1)
        txt(left,375,84,29,'共有 L2',16,N,1)
        txt(left,426,84,29,'DRAM',16,N,1)
        for k in range(4):
            x=left+86+85*k
            bg,fg=(ink,W) if k==0 else (fill,ink)
            box(x,312,81,43,ink)
            block(x+1,313,79,20,f'SM {k+1}',PAPER,ink,15)
            block(x+1,333,79,21,f'A{k+1}',bg,fg,16)
            for y in (355,405):
                center(x,y,81,20,direction,colour,True,18)
            label=f'X{k+1}'
            if stage==0:
                block(x,376,81,28,'空き',idle,G,16)
            else:
                block(x,376,81,28,label,bg,fg,16)
            block(x,426,81,29,label,bg,fg,16)


def task_input_map():
    add('背景   /   タスク A の処理とデータの流れ   /   模式例',
        '背景｜タスク A の行列計算とデータの流れ',None,
        'タスクAとBは独立した行列演算です。ここではタスクAを例に、行列の分割と処理の担当を示します。'
        '上図の各行は8 MiBの領域から4要素を抜粋しています。濃い青の行では、SM 1で動くブロックA1が'
        'X1の各要素を2倍し、1、2、3、4から2、4、6、8を得ます。タスクBは同様に別の行列Yを3倍します。'
        '同じ入力を繰り返し読み、結果は別の場所に書き込みます。下図では同じ番号の領域とブロックを縦に追います。'
        '左図の下向きの矢印は初回の読み出し要求です。X1がL2にないため、DRAMへの要求が発生します。'
        '右図の上向きの矢印は、要求したデータがDRAMから共有L2を経て各SMへ届く流れです。DRAMには元の入力が残ります。左右は同じ初回読み出しの2段階です。使用していないSM 5～8と残りのL2容量は省略しています。'
        '図は入力のみの模式例で、出力、L1などは省略します。L2内の並びは実際の配置を表しません。'
        '8 SM、1 SMあたり1ブロック、共有L2は50 MiBと仮定します。SMの番号は割当ての一例です。'
        +'\n[17] '+refs[16][3]+'\n[16] '+refs[15][3])
    line(82,'タスク A は行列 X を2倍し、タスク B は別の行列 Y を3倍する。各行列は32 MiBとする。')
    line(109,'各行列を8 MiBずつ4領域に分割し、各ブロックが担当領域を繰り返し読み込む。')
    task_a_matrix()
    task_a_memory()
    box(42,464,876,1,L)
    center(42,471,876,25,'模式例　8 SM・1 SMに1ブロック　｜　上図は各領域から4要素を抜粋　｜　下図は入力のみを表示',G,False,15)


def gc_model_settings():
    # Only the GC example needs the explicit per-SM residency assumption.
    rows=[
        (('項目',),'設定'),
        (('GPUのSM数',),'8基'),
        (('1 SMあたりの','同時常駐可能ブロック数'),'1ブロック'),
        (('各タスクのブロック数',),'4ブロック'),
        (('1ブロックが担当する入力',),'8 MiB'),
        (('L2キャッシュ容量',),'50 MiB'),
    ]
    y=183
    box(609,y,309,1,N)
    for j,(label,value) in enumerate(rows):
        h=48 if j==2 else 27
        if j==2:box(609,y+1,309,h-1,LA)
        for i,part in enumerate(label):
            txt(614,y+i*h/len(label),211,h/len(label),part,16,N if not j else I,not j)
        center(826,y,92,h,value,A if j==2 else N,j in (0,2),16)
        y+=h
        box(609,y,309,1,N if j in (0,5) else L)
    center(608,371,310,25,'B の同時常駐数　4 → 2 ブロック',N,True,16)
    center(608,397,310,30,'第1 Wave　32 ＋ 16 ＝ 48 MiB',task_ink['B'],True,17)


def reuse_model(mode):
    serial, concurrent, limited = mode==0, mode==1, mode==2
    titles=['逐次実行における計算資源の未利用',
            '同時実行によるL2キャッシュ競合',
            'GCによるL2キャッシュ競合の緩和']
    bullets=[
        ('独立したタスク A と B は、それぞれ行列 X と Y を繰り返し読む。各タスクを4ブロックに分ける。',
         'A の実行中は X の32 MiBがL2に収まり、次の参照ではDRAMから読み直さずに済む。',
         '1 SM に1ブロックずつ割り当てると、A の実行中は8基のうち4基のSMが空く。'),
        ('A と B を同時に実行すると、B の4ブロックが空いていたSMを使える。',
         'X と Y は合計64 MiBで、共有L2の容量を14 MiB上回る。図では Y が X の一部を追い出す。',
         '追い出された X を再び参照するとL2ミスが発生し、DRAMから読み直す。'),
        ('Green Context（GC）で B が使えるSMを2基に制限する。A のSM数は制限しない。',
         'B1・B2 が動く間、B3・B4 は開始を待つ。最初に参照する範囲は X の32 MiBと Y の16 MiB。',
         'A は B3・B4 が残りの Y を読み込む前に、L2 に残った X を再利用できる。')]
    common=('8 SM、1 SMあたり同時に1ブロック、共有L2は50 MiBと仮定した模式例です。実測値や実機のSM指定単位ではありません。'
            'AとBはデータを共有しない独立したタスクです。入力だけに着目し、出力や他のトラフィックは省略します。'
            '行列XとYはそれぞれ32 MiBです。A1～A4はX1～X4、B1～B4はY1～Y4を担当し、各ブロックが8 MiBの担当範囲を繰り返し読みます。'
            'DRAM欄の「空き」は、実行中のブロックが参照しない区画を示します。待機中のブロックの入力もDRAMに保持されています。'
            '上の時間図は投入順と重なりだけを示し、実行時間の予測ではありません。下図は最初に起動したブロック群が入力をひと通り読んだ後の一例です。'
            'キャッシュ内の各区画は多数のラインをまとめた領域で、実際の物理配置を表すものではありません。')
    notes=[
        'Aの初回アクセスではDRAMから読み込みます。その後に同じXを読むと、他の干渉がない仮定ではL2にヒットします。これが時間的局所性です。Bの実行時も同じ考え方です。次は空いているSMにBを置きます。',
        'X1からX4の後にY1からY4を読む単純なLRUの例です。X1の8 MiBとX2の6 MiBが失われ、X2の2 MiBとX3、X4およびYの全体が残ります。'
        '14 MiBは容量差です。実際のDRAM再読出量は、どのラインを再利用するか、アクセス順や置換動作に左右されます。図はX1を再度読むときのミスを示します。',
        'Bの先頭2ブロックの実行中を示しています。Aが使えるSMの集合とBのGCは重なり得ます。SMの番号とB1、B2が先に動く順序は一例です。'
        '理想化した第1 Waveでは32＋16＝48 MiBです。第2 WaveではB3、B4も同じ残り16 MiBを読みます。GCはL2を分割せず、タスクの総入力も変えません。'
        '読み出す順序が変わらない場合や、再参照前に別のデータが入る場合には、ヒット率の改善は保証されません。']
    add('背景   /   '+['逐次実行','同時実行','GCによるSM制限'][mode]+'   /   模式例',
        '背景｜'+titles[mode],None,common+'\n'+notes[mode]+'\n[17] '+refs[16][3]+'\n[12] '+refs[11][3])
    for j,text in enumerate(bullets[mode]):line(84+27*j,text)

    # Time and residency share the same geometry on all three pages.
    blue,green=task_ink['A'],task_ink['B']
    pale,light=task_fill['A'],task_fill['B']
    idle='E4E8EE'
    left=132
    box(42,172,876,1,L)
    for j,(name,col) in enumerate([('A',blue),('B',green)]):
        y=184+j*27
        txt(42,y,89,25,'タスク '+name,16,col,1)
        box(left,y,450,25,'EDEFF3')
        shift=225 if serial and j else 0
        if j and limited:
            block(left,y,224,25,'B1・B2　 Wave 1',col,W,15)
            block(left+226,y,224,25,'B3・B4　 Wave 2',light,col,15)
        else:
            block(left+shift,y,224,25,name+'1 ～ '+name+'4',col,W,16)
    txt(left,237,215,21,'時間 →　（実行順の模式図）' if not limited else '時間 →',13,G)
    txt(42,264,83,42,'GPU',17,N,1)
    active_b=(0,4,2)[mode]
    for i in range(8):
        x=left+i*56.25
        used=i<4+active_b
        col=blue if i<4 else green if used else G
        fill=pale if i<4 else light if used else idle
        block(x,261,54.5,23,f'SM {i+1}',fill,col,14)
        block(x,285,54.5,25,(('A' if i<4 else 'B')+str(i%4+1)) if used else '空き',
              col if used else idle,W if used else G,16)
    if limited:
        box(left+225,257,111,2,green)
        center(left+224,236,112,21,'GC　2 SM',green,True,14)
        center(left+75,236,149,21,'B3・B4 は待機',G,True,14)
    center(left,309,450,28,('↑　X1 の再参照　L2ヒット','↓　X1 の再参照　L2ミス','↑　X1 の再参照　L2ヒット')[mode],
           A if concurrent else blue,True,16)
    txt(42,332,89,23,'共有 L2',16,N,1)
    txt(42,354,89,21,'50 MiB',15,G)
    # 9 drawing units per MiB. In the overflowing case 18 MiB of X remain.
    x_mib=18 if concurrent else 32
    y_mib=active_b*8
    assert x_mib+y_mib<=50
    xpos=left
    for name,mib,fill,col in [('X',x_mib,pale,blue),('Y',y_mib,light,green),('空き',50-x_mib-y_mib,idle,G)]:
        if not mib:continue
        w=mib*9
        box(xpos,338,w-1,35,fill)
        if mib>2:
            label='X の一部' if name=='X' and concurrent else name
            center(xpos,338,w-1,35,f'{label}　{mib} MiB',col,True,16)
        xpos+=w
    assert xpos==left+450
    center(left,374,450,26,('↑　初回に X を読出し','↑　追い出された X1 を再読出し','↑　初回に X と Y1・Y2 を読出し')[mode],
           A if concurrent else G,True,15)
    txt(42,397,89,19,'DRAM',16,N,1)
    txt(42,415,89,17,'参照範囲',13,G)
    for i in range(8):
        used=i<4+active_b
        col=blue if i<4 else green if used else G
        fill=pale if i<4 else light if used else idle
        if concurrent and i==0:col,fill=W,A
        label=('X' if i<4 else 'Y')+str(i%4+1) if used else '空き'
        block(left+i*56.25,399,54.5,30,label,fill,col,16)

    box(596,184,1,244,L)
    if limited:
        gc_model_settings()
    else:
        if serial:
            entries=[('タスク','A','B'),('入力行列','X','Y'),('入力サイズ','32 MiB','32 MiB'),
                     ('ブロック数','4','4'),('1ブロック分','8 MiB','8 MiB')]
            caption='A の実行中　4 / 8 SMを使用'
        else:
            entries=[('実行方法','逐次','同時'),('使用SM数','4','8'),('同時に扱う入力','32 MiB','64 MiB'),
                     ('L2容量','50 MiB','50 MiB'),('容量超過','なし','14 MiB')]
            caption='X の14 MiB分がL2に収まらない'
        for j,row in enumerate(entries):
            y=187+37*j
            for k,(x,w) in enumerate([(609,130),(739,86),(826,92)]):
                color=(blue if k==1 else green) if serial and k else N
                if not serial and j and k==2:color=A
                txt(x,y,w,36,row[k],16,color,not j or k==2,'c' if k else 'l')
            box(609,y+36,309,1,N if j in (0,4) else L)
        center(608,383,310,37,caption,blue if serial else A,True,17)
    center(42,431,876,22,'模式例　8 SM・1 SMに1ブロック　｜　入力のみを考慮・1ブロックあたり8 MiB　｜　'+
           ('A の実行中','同時実行中の一例','第1 Waveの例')[mode],G,False,14)
    bg_close(['逐次実行では入力をL2から再利用できる一方、半数のSMが空いている。',
              '全 SM を使っても、再活用する場合L2 ミスによるメモリ待ちが増えると処理が遅くなる場合がある。',
              'GCで同時に読み込む範囲を抑えると、再利用するデータをL2に残せる場合がある。'][mode])


def reuse_order():
    import csv
    result=Path('../../../results/gc_two_stage/reuse_order/summary.csv')
    with result.open() as f:
        data={int(row['input_MiB']):{k:float(v) for k,v in row.items()} for row in csv.DictReader(f)}
    assert set(data)=={16,32}
    details=[]
    for size in (32,16):
        d0=data[size]
        details.append(f"入力各{size} MiBの中央値の差（ABC − ACB）は{d0['saved_us']:.2f} µs。"
                       f"ペア単位のブートストラップ95%信頼区間は{d0['ci95_low_us']:.2f}～{d0['ci95_high_us']:.2f} µs。"
                       f"ACBが速かったのは{int(d0['ACB_wins'])}組です。")
    add('背景   /   依存タスクの実行順序   /   H100 PCIe 実測',
        '背景｜タスクの実行順序とL2でのデータ再利用',None,
        'SM数をそろえても、データを書いてから次に読むまでに別の処理が入ると、L2での再利用機会が変わります。'
        'AはXを2倍し、Bは別の入力Yを3倍します。CはAの出力の各要素に1を加えます。AとBは入力を2回ずつ走査し、'
        '同じ出力を上書きします。Cは1回走査します。入力と各出力はそれぞれ同じ大きさのFP32行列です。'
        '上段は前の例と同じ各32 MiB、下段は各16 MiBの追加対照です。実機はH100 PCIe（114 SM、L2 50 MiB）です。'
        '全タスクに同じ8 SMのGCを使用し、各4ブロック、1ブロック1024スレッドで、動的共有メモリ128 KiBを確保し'
        '同時常駐上限を1ブロック／SMとしました。グローバルメモリの読み書きには.cgを使用します。'
        '両順序を各30回準備実行し、200組で各組の先行条件を無作為に均等化しました。各試行直前に別領域128 MiBを上書きします。'
        'CUDAイベントでA開始前から最終カーネル終了後までを計測しました。出力はCPU計算と照合済みです。'
        '時間は3タスクの合計、カウンタはC単体の値です。Nsight Computeでキャッシュ消去なしの別測定を各6回行いました。'
        'L2は読出し検索セクタのヒット率です。DRAMはCの実行中の読み出し量です。'
        +' '.join(details)+
        '32 MiBではAの入力と出力の合計が64 MiBとなり、L2容量を超えます。実際にCのヒット率は両順序とも1%未満でした。'
        '16 MiBではAの入出力は計32 MiBです。Cを先に実行したとき、ヒット率の上昇とDRAM読み出し量の減少を観測しました。'
        '時間短縮のすべてがL2によるとは断定できません。SM配分自体の優劣を示す実験でもありません。'
        +'\nデータ　results/gc_two_stage/reuse_order/summary.csv\n実験　experiments/gc_two_stage/reuse_order/run.sh')
    line(84,'GC で同時に動くブロックを減らしても、次に使うまでにデータが L2 から追い出されることがある。')
    box(42,115,876,1,L)
    ink=task_ink['A']
    shades={'A':(ink,W),'B':(task_fill['B'],task_ink['B']),'C':(task_fill['A'],ink)}
    txt(42,148,145,32,'タスクグラフ',16,N,1)
    bg_node(191,146,64,36,'開始')
    box(255,163,22,1.5,G)
    box(276,142,1.5,44,G)
    for y in (142,185):
        center(275,y-14,32,28,'→',G,True,21)
    block(307,125,199,34,'A　X の各要素を2倍',*shades['A'],16)
    center(506,125,51,34,'→',ink,True,23)
    block(557,125,218,34,'C　A の各出力値に1を加算',*shades['C'],16)
    block(307,168,199,34,'B　Y の各要素を3倍',*shades['B'],16)
    box(506,184,290,1.5,G)
    box(775,141.5,21,1.5,G)
    box(795,142,1.5,44,G)
    center(794,150,32,28,'→',G,True,21)
    bg_node(827,146,91,36,'全体完了')
    box(42,212,876,1,N)
    center(42,213,88,39,'各入力',N,True,16)
    center(139,213,163,39,'投入順　→',N,True,16)
    center(315,213,315,22,'全体の実行時間（µs）　短いほど速い',N,True,15)
    for x,w,h1,h2 in [(631,96,'時間差','① − ②'),(729,86,'C の L2','読出ヒット率'),(818,100,'C の DRAM','読出量（MiB）')]:
        center(x,213,w,20,h1,N,True,15)
        center(x,233,w,20,h2,N,True,14)
    x0,scale=322,235/4500
    for v in range(0,4501,1500):
        x=x0+v*scale
        center(x-25,234,50,18,f'{v:,}',G,False,13)
        box(x,253,1,140,G if not v else L)
    box(42,253,876,1,N)
    for j,size in enumerate((32,16)):
        y=254+70*j
        row=data[size]
        center(42,y,88,68,f'{size} MiB',N,True,17)
        center(631,y,96,68,f"{row['saved_us']:.2f} µs",ink if j else I,True,16)
        for k,order in enumerate(('ABC','ACB')):
            v=y+35*k
            center(135,v,26,34,'①' if not k else '②',N,True,16)
            for index,task in enumerate(order):
                block(165+index*46,v+5,43,24,task,*shades[task],16)
            value=row[order+'_us']
            assert 0<value<4500
            box(x0,v+10,value*scale,14,ink if k else '85919C')
            txt(x0+value*scale+5,v,76,34,f'{value:,.2f}',15,ink if k else I,True)
            center(729,v,86,34,f"{row[order+'_C_l2_read_pct']:.2f}%",I,False,16)
            center(818,v,100,34,f"{row[order+'_C_dram_read_MiB']:.2f}",I,False,16)
        box(42,y+69,876,1,N if j else L)
    for y,size,reason in [
        (396,32,'A の入出力は計 64 MiB で L2 容量（50 MiB）を超え、A の直後でも C はほぼ全量を DRAM から読んだ。'),
        (422,16,'A の入出力は計 32 MiB で L2 に収まる。A の直後に C を実行すると、L2 に残った出力を再利用できた。'),
    ]:
        center(42,y,88,26,f'{size} MiB',N,True,16)
        txt(139,y,779,26,reason,16,I,False)
    bg_close('L2 での再利用を促すには、SM 配分に加えて、依存タスクの実行順序も考慮する必要がある。')


def background_summary():
    add('関連研究   /   第2章の要旨','関連研究',None,
        '背景で見たように、SM配分は同時に動くブロック数に、タスクの実行順序は出力を再利用するまでの間隔に影響します。'
        'SM配分については、Liangらの事前計測に基づく配分と、Zhaoらの実行中の予測に基づく調整を取り上げます。'
        'タスク配置については、Kwonらがストリーム間の同期を、Di Dio Lavoreらが複数GPU間のデータ転送をどう減らしたかに注目します。')
    txt(42,89,876,27,'単一GPUで依存タスク全体の実行時間を短縮するには、次の二点が必要である。',18,N,True)
    line(120,'計算の並列性を維持しながら、L2キャッシュの競合を抑えるようにSMを配分する。')
    line(149,'データの再利用を促すように、タスクの実行順序を決める。')
    box(42,186,876,1,L)
    box(42,324,876,1,L)
    txt(42,196,108,27,'SM配分',18,N,True)
    txt(42,334,108,27,'タスク配置',18,N,True)
    for y,method,effect in [
        (196,'Liangら［5］は、計算時間とメモリ帯域使用量を事前に計測した。',
             'その結果を基にカーネルごとのSM配分を決め、GPUの処理性能を向上させた。'),
        (261,'Zhaoら［6］は、実行中の資源競合による性能低下を予測した。',
             '予測に応じてSM配分を動的に調整し、性能低下を抑えた。'),
        (334,'Kwonら［10］は、依存関係に基づいてタスクを同じストリームに配置した。',
             '並列性を維持しながら、ストリーム間の同期回数を最小化した。'),
        (399,'Di Dio Lavoreら［11］は、複数GPU環境でデータの所在と各GPUの負荷を考慮した。',
             '子タスクに親のストリームを引き継がせ、GPU間のデータ転送の削減を図った。'),
    ]:
        bullet(y,method,x=154,w=764)
        txt(176,y+27,742,27,effect,18,I)
        assert pages[-1]['shapes'][-1][6]==18,effect
    box(42,461,876,1,L)
    links={5:d.liang_url.split('#')[0],
           6:'https://www.cs.sjtu.edu.cn/~leng-jw/pubs/wzhao19ipdps.html',
           10:nimble,11:refs[10][-1]}
    for (idx,url),x,w in zip(links.items(),(42,232,417,628),(185,180,206,290)):
        author,venue,title,_=refs[idx-1]
        tag=f'[{idx}] {author}  {venue.split(",")[0]}'
        txt(x,477,w,22,tag,12,G)
        source(tag,url)
        pages[-1]['notes']+=f'\n[{idx}] {author}  {title}. {venue}\n{url}'
    pages[-1]['sources']=tuple(links)


def wave_model():
    add('背景   /   SM制限とWave数   /   模式例','背景｜SM制限による並列性の低下',None,
        'タスクAの図を省き、タスクBの4ブロックの実行に注目します。1 SMあたり1ブロックが常駐し、各ブロックの処理時間を同じとする説明用の例です。'
        '使用できるSM数をS、1 SMあたりの常駐可能数をrとすると、総ブロック数Bに対する推定Wave数はBをS×rで割って切り上げます。'
        '実機では空きができたSMから順次、次のブロックが実行されます。Waveごとに同期するわけではありません。'
        '1 Waveで担当する入力の大きさは32、16、8 MiBと減ります。いずれもBの入力は合計32 MiBで、実行時間やDRAM読出量を予測する式ではありません。'
        '小さなSM配分ではBの完了を待つ後続タスクも遅れる可能性があります。次に、SMを分けた後の競合を先行研究がどう測ったかを見ます。'
        +'\n[14] '+refs[13][3]+'\n[15] '+refs[14][3]+'\n[16] '+refs[15][3])
    line(84,'タスク B の4ブロックを、同時に常駐できる数ずつ処理する。この1回分を1 Waveとする。')
    line(111,'4 SMなら全ブロックを同時に実行できる。2 SMでは、B3・B4 は B1・B2 の完了を待つ。')
    line(138,'そのため、L2ヒット率が上がっても、Wave数が増えると B の完了が遅れる場合がある。')
    box(42,172,876,1,L)
    x0=170
    for k in range(4):
        center(x0+k*103,181,101,24,'Wave '+str(k+1),N,True,16)
    txt(42,181,124,24,'B のSM数',16,N,1)
    for j,(sm,y) in enumerate([(4,211),(2,319),(1,380)]):
        n=4//sm
        center(42,y,64,sm*24,f'{sm} SM',N,True,17)
        for r in range(sm):
            center(106,y+r*24,61,23,f'SM {r+5}',I,False,15)
            for w in range(n):
                block(x0+103*w,y+24*r,101,22,'B'+str(w*sm+r+1),T,W,15)
        if j<2:box(42,y+sm*24+5,540,1,L)
        end_x=x0+103*n-2
        box(end_x,y,2,sm*24,A)
        if n<4:txt(end_x+9,y,65,sm*24,'完了',15,A,1)
        else:txt(end_x-33,y+24,46,22,'完了',15,A,1)
    center(x0,406,410,24,'時間 →　（各ブロックの処理時間は一定）',G,False,14)
    box(596,184,1,244,L)
    center(609,183,309,29,'同時常駐数と推定Wave数',N,True,17)
    for j,row in enumerate([('B のSM数','4 SM','2 SM','1 SM'),('常駐上限','4個','2個','1個'),
                            ('入力／Wave','32','16','8'),('Wave数','1','2','4')]):
        y=224+37*j
        txt(609,y,113,36,row[0],16,N,1)
        for k in range(3):
            center(722+k*65,y,65,36,row[k+1],A if j==3 else I,j in (0,3),16)
        box(609,y+36,309,1,N if j in (0,3) else L)
    center(609,378,309,25,'入力の単位は MiB',G,False,14)
    center(609,405,309,26,'4ブロック ÷ 同時常駐上限（切上げ）',N,True,16)
    center(42,431,876,22,'模式例　1 SMに1ブロック　｜　行列 Y は32 MiB　｜　1ブロックあたり8 MiB',G,False,14)
    bg_close('GPUの高速化には、計算の並列性とL2キャッシュ競合の両方を考慮したSM配分が必要である。')


def sm_memory():
    add('背景   /   L2読出ヒット率とDRAM転送量','背景｜L2ヒット率が上がると、DRAMからの再読出しが減る',None,
        '行列の要素とメモリの転送単位を区別するため、このページはFP32の3行24列の行列を例に使います。'
        '先頭は32バイト境界にそろい、各行は96バイトです。8要素で1セクタ、1行3セクタ、3行で9セクタになります。'
        '各セクタを1回ずつ要求し、ミスしたセクタをDRAMから32バイトずつ補充する簡略モデルです。'
        'L2読出ヒット率は読出しのヒットセクタ数をヒットとミスの合計で割った値です。'
        'ミスしたデータの量とDRAMの実転送量は要求の統合などにより必ずしも一致しません。'
        'この例はXの再読出しだけを集計し、Yや出力へのアクセスは対象外です。'
        '\n[16] '+refs[15][3])
    center(42,94,876,30,'行列 X（FP32・3行 × 24列）　　　1マス ＝ 1セクタ ＝ 32バイト',I,True,18)
    for j,hits in enumerate((3,8)):
        x=42+450*j
        block(x,144,426,42,f'L2読出ヒット率　 {hits} / 9 ＝ {hits/9:.1%}',LB,N,21)
        for c in range(3):
            center(x+63+c*115,195,112,25,f'{c*8+1}～{8*(c+1)}列',G,False,15)
        for r in range(3):
            center(x,222+r*47,56,44,f'{r+1}行',N,False,17)
            for c in range(3):
                hit=(3*r+c<hits)
                block(x+63+c*115,222+r*47,112,44,'L2' if hit else 'DRAM',LT if hit else LA,T if hit else A,20)
        center(x,367,426,35,f'↓　L2ミス {9-hits}個 × 32バイト',A,True,18)
        bar=312*(9-hits)/6
        box(x+15,410,bar,29,A)
        txt(x+bar+23,406,89,36,f'{(9-hits)*32} B',21,A,1)
    box(479,145,1,295,L)
    box(42,451,876,1,L)
    center(42,454,876,42,'DRAM読出量（模式例）　　 192 B　→　32 B　　 160 B 削減',N,True,21)


def gpu_high_hit():
    """One row per warp. The nine sector lookups match the preceding matrix."""
    add('背景   /   GPU内部の読出し経路   /   行列加算の模式図',
        '背景｜GPU内部のデータ経路　L2読出ヒット率 88.9%',None,
        '直前の右図をGPUの中で追います。実測値ではなく、高いL2読出ヒット率を説明する例です。'
        '行列加算 A ＝ X ＋ Y のうち、入力Xを再び読み出す1回分だけを数えます。Yはレジスタにあると仮定し、Yの読出しとAの書込みは集計から除きます。'
        'Xは32バイト境界にそろった行優先のFP32行列で、3行24列です。1行は96バイトなので、連続8要素が32バイトの1セクタ、1行が3セクタです。'
        '3ブロックが3基のSMで1行ずつ処理する配置例です。各ブロックでは1 Warpの24レーンが有効で、各レーンが1要素を処理します。'
        '行列加算の読出しはld.global.cgでL1をバイパスする設定です。SMのロード／ストアユニット（LSU）がメモリ要求を発行し、共有L2を参照します。'
        '図の矢印はデータが戻る向きです。第1行と第2行は全セクタがヒットし、第3行の17～24列だけがミスします。'
        '8セクタ分の256バイトはL2に残っています。足りない32バイトだけをDRAMからメモリコントローラ経由で補うと仮定しています。'
        '実機の転送量は要求の統合などで変わり得ます。L2の配置図は論理的な参照結果で、物理バンクの配置やSMごとの専用領域を示しません。'
        '各SM内の式は有効レーンのうち1レーンの例です。第3行ではXの24列目を9、Yの24列目を1としています。'
        'ミスしたデータの到着まで依存する加算は待ちます。待ち時間が全体時間に及ぼす影響は、他のWarpでどこまで待ちを隠せるかで変わります。'
        '\n[16] '+refs[15][3]+'\n[18] '+refs[17][3]+
        '\nNVIDIA, NVIDIA Hopper Architecture In-Depth, Fig. 3. https://developer.nvidia.com/blog/nvidia-hopper-architecture-in-depth/')
    def outline(x,y,w,h,edge,fill=W):
        box(x,y,w,h,edge)
        box(x+1.3,y+1.3,w-2.6,h-2.6,fill)
    outline(43,93,874,328,N,W)
    block(43,93,874,34,'GPUチップ（模式図）　　A ＝ X ＋ Y　　｜　　入力 X の9セクタ中8セクタがヒット',N,W,18)
    center(53,131,335,29,'共有 L2 キャッシュ',N,True,18)
    for c in range(3):
        center(111+c*92,160,89,24,f'{8*c+1}～{8*(c+1)}列',G,False,15)
    center(438,133,463,27,'SM内の処理　　1 Warp で1行を担当',N,True,18)
    for x,w,tag in [(439,84,'割当て'),(529,100,'ロード'),(636,140,'レジスタ'),(783,117,'FP32 加算')]:
        center(x,160,w,24,tag,G,False,15)
    # An aligned load returns three sectors to each SM. Orange follows the
    # single sector that must be filled from device memory.
    for r,(col,u,v) in enumerate([(1,1,2),(1,4,3),(24,9,1)]):
        y=189+r*63
        center(49,y,59,56,f'{r+1}行',N,True,16)
        for c in range(3):
            miss=r==2 and c==2
            x=111+c*92
            box(x,y,89,56,LA if miss else LT)
            center(x,y+2,89,29,'ミス' if miss else 'ヒット',A if miss else T,True,17)
            center(x,y+29,89,24,'32 B',A if miss else T,False,15)
        center(387,y+1,49,55,'→',G,True,28)
        outline(438,y,463,56,B,LB)
        block(438,y,86,56,'SM '+str(r+1),B,W,18)
        center(524,y+2,95,27,'LSU',N,True,16)
        center(524,y+27,95,26,'X の'+str(col)+'列目',G,False,14)
        center(614,y,30,56,'→',N,True,20)
        center(644,y+1,112,54,f'X={u}  Y={v}',N,True,17)
        center(754,y,30,56,'→',N,True,20)
        center(784,y,116,56,f'{u}＋{v}＝{u+v}',N,True,18)
    block(112,381,193,30,'メモリコントローラ',LA,A,16)
    box(305,395,34,2,A)
    box(338,382,2,15,A)
    center(326,368,26,22,'▲',A,True,13)
    center(434,378,471,34,'各SMの1レーンを抜粋　｜　Y はレジスタに保持',G,False,15)
    box(208,413,2,37,A)
    center(196,403,26,22,'▲',A,True,13)
    block(42,450,341,41,'DRAM（HBM）　　32 B を補充',LA,A,18)
    center(427,427,236,24,'L2ヒット分',T,True,16)
    center(666,427,251,24,'L2ミス分',A,True,16)
    block(427,454,235,36,'8 × 32 B ＝ 256 B',LT,T,18)
    block(669,454,249,36,'1 × 32 B ＝ 32 B',LA,A,18)


def sm_cutaway():
    add('背景   /   SM 1 の内部   /   行列加算の模式図',
        '背景｜SM 1 の内部　L2から受け取った1行目を加算する',None,
        'ひとつ前のGPU構成図の最上段、SM 1を拡大した図です。入力Xの第1行は24要素すべてがL2に残っている例です。'
        '行列の先頭は32バイト境界にそろい、1行目の連続する24要素の読出しは3セクタです。Xだけを見ると3セクタともヒットし、DRAMから補充する必要がありません。'
        '1 Warpは32レーンで、ここでは先頭24レーンが有効です。行列の列番号を1から数えます。'
        'Warpスケジューラは実行可能なWarpの命令を発行します。ロード命令により、ロード／ストアユニット（LSU）を通して入力Xを読み出します。'
        '実験で使用したld.global.cgはL1をバイパスしてL2を参照するよう指定します。図は論理的なデータフローで、物理配線、レジスタ番号や命令ごとのサイクル数を示すものではありません。'
        'Yはすでにレジスタにあると仮定します。Xの値が使用可能になると依存するFP32加算を発行でき、その結果は各レーンのレジスタに格納されます。'
        '表示した値は先頭3列だけです。3個の演算器しかないという意味ではありません。計算結果Aのグローバルメモリへの書戻しは省略しました。'
        '\n実装　experiments/gc_two_stage/matrix_add/common.cuh の add_elements'
        +'\n[16] '+refs[15][3]+'\n[18] '+refs[17][3])
    # Selected warp and its active mask. The data path below shows lanes 0–2.
    box(245,96,673,389,N)
    box(246.5,97.5,670,386,W)
    block(245,96,673,37,'SM 1　｜　ブロック A1　｜　行列の1行目（24要素・模式図）',N,W,19)
    block(260,148,166,60,'Warpスケジューラ',LB,N,16)
    center(426,145,58,65,'→',N,True,23)
    for i in range(32):
        color=task_ink['A'] if i<3 else B if i<24 else L
        box(484+13*i,148,11,26,color)
    center(478,177,319,27,'有効 24 レーン',B,True,16)
    center(796,177,108,27,'無効 8',G,False,15)
    box(259,221,644,1,L)
    # Values travel from L2 to operand registers via the load/store unit.
    center(42,105,175,32,'共有 L2',N,True,20)
    center(42,141,175,38,'X の1行目',N,True,18)
    box(42,187,175,201,T)
    box(43.5,188.5,172,198,W)
    for i in range(3):
        y=196+i*64
        block(50,y,159,56,f'{i*8+1}～{i*8+8}列　ヒット',LT,T,16)
    center(217,285,44,54,'→',T,True,28)
    box(261,256,100,114,LT)
    center(261,268,100,32,'LSU',T,True,20)
    center(261,309,100,31,'ロード',I,True,16)
    center(261,337,100,24,'96 B',T,True,16)
    center(361,285,46,55,'→',T,True,25)
    for x,w,tag in [(413,158,'入力レジスタ'),(623,113,'FP32演算器'),(791,109,'出力レジスタ')]:
        center(x-4,232,w+8,33,tag,N,True,16)
    for lane,(vx,vy) in enumerate(zip(MX[0],MY[0])):
        y=273+53*lane
        block(408,y,77,40,'X = '+str(vx),LT,T,18)
        block(489,y,77,40,'Y = '+str(vy),LB,N,18)
        center(566,y,56,40,'→',G,True,23)
        block(622,y,114,40,f'{vx} ＋ {vy}',B,W,19)
        center(736,y,53,40,'→',G,True,23)
        block(789,y,110,40,f'A = {vx+vy}',task_fill['A'],N,19)
    center(401,436,499,32,'先頭3レーン　　［1, 2, 3］＋［2, 3, 4］＝［3, 5, 7］',G,True,16)
    center(257,379,110,28,'L1を迂回',G,False,15)
    center(42,393,175,34,'3 / 3 ヒット',T,True,18)
    block(42,437,175,48,'DRAM読出し 0 B',LB,G,17)


def copy_bytes():
    add('背景   /   入出力の大きさ','背景｜2本のコピー処理が使う入出力とL2容量の比較',None,
        'コピーの各タスクは互いに異なる入力と出力を使います。ここで数えるのはカーネルが実際に参照する配列の範囲です。'
        '実験用に確保した最大サイズのバッファや、計測前のキャッシュ初期化用領域は含めません。'
        '1 MiBは1,048,576バイトです。16 MiBの入力は4,194,304要素の32ビット整数です。'
        '1タスクで16 MiBを32回読み出すとプログラム上の読出量は512 MiBになります。'
        '同じ配列を繰り返し使うので入力領域は16 MiBのままです。L2でヒットすればその要求はDRAMから読み直さずに済みます。'
        '図は入出力の合計とL2の公称容量を比べています。各配列の実際のL2占有量を表す図ではありません。'
        '\n実装　experiments/copy_interference/copy.cu の copy_pass、baseline.cu の plain',True)
    for j,op in enumerate('AB'):
        x=42+j*450
        col=task_ink[op]
        block(x,96,426,35,f'タスク {op}　　114 ブロック',col,W,18)
        block(x,153,138,46,('入力 X','入力 Y')[j],task_fill[op],col,20)
        center(x+138,132,150,36,'32回コピー',col,True,17)
        center(x+138,162,150,37,'→',col,True,26)
        block(x+288,153,138,46,'出力 '+op,task_fill[op],col,20)
        center(x,204,426,30,'入力と出力は同じサイズ',G,False,16)
    box(42,246,876,1,L)
    left=197
    scale=9
    mark=left+50*scale
    txt(42,259,151,31,'各入力',18,N,1)
    txt(left,259,280,31,'A・B の入出力合計',18,N,1)
    center(mark-72,259,144,31,'L2容量 50 MiB',A,True,16)
    for j,size in enumerate((8,12,16)):
        y=303+j*54
        txt(42,y,145,38,f'{size} MiB',19,I,1)
        w=size*2*scale
        for k,(name,col) in enumerate((('A',B),('B',T))):
            x=left+k*w
            box(x,y,w-1,38,col)
            center(x,y,mark-x-4 if size==16 and k else w-1,38,f'{name}　{2*size} MiB',W,True,17)
        txt(775,y,143,38,f'計 {4*size} MiB',19,A if size==16 else N,True,'r')
    box(mark-1,295,2,163,A)
    center(42,461,876,32,'H100 PCIe　｜　GCなし　｜　入出力配列のサイズ（L2占有量は未計測）',G,False,16)

def occupancy():
    add('背景   /   WarpとOccupancy','背景｜行列加算の理論Occupancyは64 Warpで100%',None,
        '本編の模式図では説明のため1 SMに1ブロックを置きました。ここからはH100 PCIeの行列加算Bを単独で実行する場合を考えます。'
        'Warpは32スレッドからなる実行単位です。ブロック内のスレッドは同一SMの複数のWarpに分かれます。'
        'Theoretical Occupancyはカーネルの起動設定とハードウェア資源から求めた1 SMあたりの常駐可能Warp数を、ハードウェアの最大Warp数で割った値です。'
        'cudaOccupancyMaxActiveBlocksPerMultiprocessorの返す上限は、ブロック内のスレッド数、レジスタ消費量、共有メモリ等の制約を反映します。このカーネルでは8ブロックです。'
        'Achieved Occupancyは実行中のアクティブWarp数に基づく指標です。メモリ待ちのWarpも常駐しているので、Occupancyは演算器の稼働率とは異なります。'
        '今回のトレースはブロックの開始と終了を記録しており、実測Occupancyは取得していません。'
        '\n実装　experiments/gc_two_stage/matrix_add/boundary.cu'
        +'\n[14] '+refs[13][3]+'\n[16] '+refs[15][3],True)
    pages[-1]['notes']+='\n[19] '+refs[18][3]
    # Nest 32 threads in a warp, then eight warps in a block.
    for j,(label,result) in enumerate([('1 Warp','32 スレッド'),('1 ブロック','8 Warp'),('1 SM の常駐上限','8 ブロック')]):
        y=108+j*94
        txt(42,y,176,49,label,20,N,1)
        txt(730,y,188,49,result,20,N,1,'r')
        if j==0:
            for k in range(32):box(224+k*15,y,12,48,B)
        else:
            for k in range(8):
                block(224+k*60,y,56,48,('W' if j==1 else 'B')+str(k+1),task_fill['A' if j==1 else 'B'],B if j==1 else T,18)
        if j<2:
            center(224,y+50,476,40,('↓　8 Warp ＝ 256 スレッド','↓　8 ブロック × 8 Warp')[j],G,False,17)
    box(42,370,876,1,L)
    for j,(label,value) in enumerate([('常駐可能なWarp数','64 Warp'),('H100の上限','64 Warp'),('理論Occupancy','100%')]):
        x=42+j*311
        center(x,392,254,30,label,N,True,19)
        block(x,428,254,47,value,LT if j==2 else LB,T if j==2 else N,23)
        if j<2:center(x+254,428,57,47,'÷' if not j else '＝',N,True,25)


def block_rounds():
    add('背景   /   SM数とWave数','背景｜512ブロックのグリッドは64 SMで1 Wave、8 SMで8 Wave',None,
        '同じカーネルで使用可能なSM数だけを変えます。タスクBの1回のカーネル起動で512ブロックを実行します。'
        'cudaOccupancyMaxActiveBlocksPerMultiprocessorで確認した単独常駐上限は1 SMあたり8ブロックです。'
        '本研究では端数を含む最終Waveを1つと数えます。Nsight Computeのlaunch__waves_per_multiprocessorは端数を含むため、本研究の整数の推定Wave数と区別しています。推定Wave数は総ブロック数を同時常駐上限で割って切り上げた値です。実機では空きが生じたSMから順次次のブロックが始まるため、一斉に交代するとは限りません。'
        '左右とも1区画は64ブロックで、横方向はWave番号です。Wave間の同期は無く、各Waveの時間は表していません。各ブロックは自分の担当範囲で32回の加算を繰り返します。'
        '入力は2,048×2,048要素のFP32行列2枚です。各周で全ブロックを合わせて入力を32 MiB読み、16 MiB書きます。'
        'プログラム上の入力読出しは各入力要素につき32回で合計1,024 MiBです。L2とDRAMの取引回数や時間はこの式からは求まりません。'
        '\n実装　experiments/gc_two_stage/matrix_add/{common.cuh,boundary.cu}'
        +'\n[14] '+refs[13][3],True)
    pages[-1]['notes']+='\n[15] '+refs[14][3]+'\n[16] '+refs[15][3]
    center(42,91,876,38,'行列加算 B の単独実行　　512 ブロック　｜　最大 8 ブロック / SM　｜　理論Occupancy 100%',N,True,18)
    for j,(sm,cap) in enumerate([(64,512),(8,64)]):
        x=42+450*j
        block(x,149,426,40,f'{sm} SM　×　8 ブロック ＝ 最大{cap}ブロック',LB,N,19)
        # Each tile represents one group of 64 blocks. Same count in both panels.
        for k in range(8):
            u=x+55+(k if j else 0)*45
            y=337 if j else 337-19*k
            box(u,y,42,17,T if j else B)
        box(x+50,358,367,1.4,G)
        box(x+50,200,1.4,159,G)
        for k in range(8):
            center(x+53+k*45,361,45,24,str(k+1),G,False,14)
        for k,val in [(0,64),(7,512)]:
            txt(x,336-19*k,43,20,str(val),14,G,0,'r')
        center(x,387,426,25,'Wave 番号 →',G,False,15)
        center(x,419,426,38,f'512 ÷ {cap} ＝ {1 if not j else 8} Wave',N,True,22)
    box(479,145,1,311,L)
    center(42,462,876,29,'縦軸　同時常駐ブロック数（理論上限）　　1区画 ＝ 64 ブロック',I,False,16)


def block_memory():
    add('背景   /   行列加算の担当範囲と実測','背景｜SM配分と実行初期のメモリフットプリントの関係',None,
        '独立なAとBを同時に実行し、BのSM上限だけを変えます。AとBはそれぞれ別の入力2枚と出力1枚を使います。'
        '各行列は2,048×2,048要素のFP32です。実験用バッファには余裕を持たせていますが、実際に使う6枚の範囲は計96 MiBです。'
        '1タスク512ブロック、1ブロック256スレッド、1スレッド32要素で、各ブロックの担当範囲は互いに重なりません。'
        '1ブロックは1周で入力2枚の計64 KiBを読み、出力32 KiBを書きます。同じ担当範囲を32周します。'
        '最初のBブロックが終了する前に開始したBブロック数は、各試行で512からlateを引いた値です。'
        'これは開始の集中度を見る指標であり、全実行中の最大常駐数や同一時刻のメモリ要求数ではありません。'
        'Bだけなら64 SMでも512個を置ける計算ですが、実際には通常側Aも同じSMを使えます。'
        '開始したブロック数に96 KiBを掛けた値は担当範囲の合計にすぎず、L2の実占有量ではありません。'
        'Nsight Computeの読出しヒット率は両タスクの合計です。時間、トレース、メモリ指標は別試行です。'
        '\n実装　experiments/gc_two_stage/matrix_add/{common.cuh,boundary.cu}'
        '\n実測　results/gc_two_stage/matrix_add/boundary/{trace,counters,summary}.csv',True)
    center(42,88,876,34,'行列加算 B　　FP32・2,048 × 2,048 要素　　｜　　A と同時実行',N,True,18)
    for j,(tag,value) in enumerate([('入力 U','16 MiB'),('入力 V','16 MiB'),('出力 B','16 MiB')]):
        x=42+j*153
        center(x,135,113,28,tag,G,False,16)
        block(x,165,113,42,value,LT if j<2 else LB,T if j<2 else N,19)
        if j<2:center(x+113,165,40,42,'＋',N,True,21)
    center(461,166,52,42,'→',G,True,24)
    center(518,135,400,28,'1ブロックの担当領域',G,False,16)
    block(518,165,400,42,'48 MiB ÷ 512 ＝ 96 KiB',LB,N,19)
    txt(42,234,111,30,'B の設定',17,N,1)
    center(144,234,188,30,'開始ブロック数',N,True,17)
    center(332,234,395,30,'担当領域の合計（MiB）',N,True,17)
    center(730,234,188,30,'L2読出ヒット率',N,True,17)
    box(42,272,876,1,N)
    for i,(name,z) in enumerate([('GCなし',d.free),('64 SM',d.limit64),('8 SM',d.narrow)]):
        y=286+i*54
        n=int(z['b_blocks'])-z['late']
        width=301*n/512
        txt(42,y,111,36,name,18,I,1)
        center(144,y,188,36,f'{n:g}',N,True,19)
        box(332,y+5,width,26,B)
        txt(340+width,y,75,36,f'{n*96/1024:.2f}',18,N,1)
        center(730,y,188,36,pct(z['read_l2_pct']),T,True,19)
    box(42,444,876,1,L)
    center(42,451,876,40,'集計範囲　B の最初のブロック完了前に開始した分（24試行の中央値）　｜　L2は A・B 全体',G,False,15)


def copy_evidence():
    series=[]
    for mib in (8,12,16):
        record=next(r for r in d.grid114 if int(r['mib'])==mib)
        for mode,label in [('plain_serial','逐次'),('plain_parallel','同時')]:
            series.append([f'{mib} MiB　{label}',*[f(float(record[mode+'_'+key])) for key in ('total_us','l2_read_pct','dram_read_mib')]])
    def ratio(size,metric):
        row=next(r for r in d.grid114 if int(r['mib'])==size)
        return float(row['plain_parallel_'+metric])/float(row['plain_serial_'+metric])
    t8,t16=[ratio(m,'total_us') for m in (8,16)]
    t12=ratio(12,'total_us')
    dram=ratio(16,'dram_read_mib')
    add('背景   /   逐次実行と同時実行   /   コピー処理の実測','背景｜合計48 MiBでも同時実行で所要時間が1.42倍に延びた',None,
        'H100 PCIeのL2容量は50 MiBです。GCを使わず、A、Bそれぞれに114ブロックを起動しました。'
        '全114 SMを使用可能ですが、すべてのSMが常時稼働したとは仮定していません。'
        '9サイズのうち、合計がL2容量をまたぐ3例を示します。各12 MiBについては遅延の原因を特定できていません。実行時間は51回、Nsight Computeのカウンタは別測定3回の中央値です。'
        'ヒット率は読み出しセクタのみです。容量は配列の大きさであり、実際に追い出されたデータ量や遅れの寄与率は測っていません。'
        '\n実験記録　results/copy_interference/baseline/summary.csv、timing.csv、counters.csv',True)
    pages[-1]['notes']+=(
        f'各8 MiBでは同時実行で{pct(100*(1-t8))}短縮しました。各12 MiBでは入力と出力の合計が48 MiBでも時間は{f(t12)}倍に延びています。'
        f'各16 MiBでは同時実行でDRAM読出量は{f(dram)}倍、時間は{f(t16)}倍です。')
    for j in range(2):
        x=42+j*450
        txt(x,110,105,44,('逐次実行','同時実行')[j],18,N,1)
        for k,op in enumerate('AB'):
            block(x+113+(0 if j else k*151),97+k*37,149,33,'コピー '+op,task_ink[op],W,17)
        center(x+113,169,299,24,('A 完了後に B を開始','A・B の実行区間が重なる')[j],G,False,15)
    paper_table(215,[146,343,185,202],['各入力と実行順','2本の合計時間','L2読出ヒット率','DRAM読出量'],series,31,16)
    center(42,460,876,34,'GCなし・各32回コピー　｜　9サイズ中3例　｜　中央値　時間 51試行、メモリ指標 3試行',G,False,15)

# 5 — matrix experiment inspired by Liang et al. Keep the study and our data separate.
def matrix_scaling():
    import csv
    root=Path('../../../results/gc_two_stage/sm_scaling')
    with (root/'curve.csv').open() as f:
        curve={(r['kernel'],int(r['sm'])):float(r['speed_pct']) for r in csv.DictReader(f)}
    with (root/'summary.csv').open() as f:
        info={r['kernel']:r for r in csv.DictReader(f)}
    ops=[('scale2','定数倍　2X'),('scale3','定数倍　3Y'),('add','行列加算　X + Y'),('product','行列積　X Yᵀ')]
    sizes=range(8,113,8)
    cut={k:int(info[k]['first_95']) for k,_ in ops}
    assert all(int(info[k]['best_sm'])==112 and cut[k]==min(s for s in sizes if curve[k,s]>=95) for k,_ in ops)
    add('関連研究   /   SM配分   /   Liangら［5］と本研究の予備実験','関連研究｜SM配分と計算の並列性',None,
        'LiangらはGTX 480でSM数に対する各カーネルの速度とメモリ帯域を調べ、事前計測を基にSM配分を決めました。'
        '以下は本研究のH100 PCIeでの予備実験です。原論文の数値やSTM全体の追試ではありません。'
        '背景と同じ2Xと3Yに、XとYの要素ごとの加算と、XにYの転置を掛ける行列積を加えました。'
        'XとYは各2048行4096列のFP32行列です。行列積の出力は2048行2048列です。'
        '背景の4ブロックでは同時に使えるSMが最大4基なので、全演算を16384ブロック、各256スレッドで実行しました。'
        '定数倍と加算では各スレッドが2要素、行列積では1要素を担当します。行列積は16×16のタイルを使ったFP32実装です。'
        'H100の114 SMのうちGCで8～112 SMを8基刻みで指定し、他のタスクを同時実行せず1ストリームで計測しました。'
        '同じ入力を2回処理する時間をCUDAイベントで測定し、各条件100回の中央値を求めました。'
        '各演算の最短時間を各配分の中央値で割って相対速度を求めました。棒の色は95%を初めて超える配分を示します。'
        '95%は傾向を比較するために設定した目安です。提案アルゴリズムのSM配分には使いません。'
        '2Xと3Yでは10回ずつの集計でいずれも88～96 SMの範囲にあり、係数の違いによる差とは判断できません。'
        'いずれの演算も112 SMで最速です。特に行列積は測定範囲の上限まで速度が伸びており、ここで飽和したとはいえません。'
        '\n計測コード　experiments/gc_two_stage/sm_scaling/measure.cu\n実測結果　results/gc_two_stage/sm_scaling/curve.csv')
    line(89,'Liangら［5］は、カーネルに割り当てるSM数を変え、実行時間とメモリ帯域を測定した。')
    line(121,'メモリ帯域が飽和すると、SMを増やしても性能が伸びないことが分かった。')
    box(42,158,876,1,L)
    line(166,'H100で行列演算を一つずつ実行し、GCでSM数を8基から112基まで8基刻みで変えた。')
    txt(42,197,530,25,'相対速度（%）　各演算の最速を100%とする',16,I,True)
    box(573,204,15,12,'274F73')
    txt(597,197,320,25,'相対速度が95%以上となる最小のSM数',15,I)
    for i,(k,title) in enumerate(ops):
        x=79+i*213
        center(x,222,196,26,title,N,True,17)
        for tick in (0,50,100):
            y=341-tick*.85
            box(x,y,196,1,G if tick==0 else L)
            if not i:txt(40,y-10,34,20,str(tick),14,G,False,'r')
        for j,sm in enumerate(sizes):
            h=.85*curve[k,sm]
            box(x+2+14*j,341-h,10,h,'274F73' if sm==cut[k] else 'A2AFB8')
            if sm in (8,32,56,80,112):
                center(x+7+14*j-15,342,30,21,str(sm),G,False,13)
        center(x,363,196,26,f'{cut[k]} SM',N,True,18)
    line(390,f"全演算で112 SMが最速だった。最速の95%に達したのは、加算が{cut['add']} SM、行列積が{cut['product']} SMだった。")
    bg_close('最高速度の95%に達するために必要なSM数は、カーネルによって異なる。',(5,'Fig. 1（本研究の実測は入力各32 MiB、各16,384ブロック、100回の中央値）'))

matrix_scaling()

# P15 and P16 share the same 114-block copy runs. Timing covers A alone on P15.
# Both slides use the combined profiling range for A and B.
copy_runs={int(row['mib']):row for row in d.baseline}
def copy_stat(mib,mode,key):
    return float(copy_runs[mib][mode+'_'+key])

def related_bar(x,y,width,value,limit,fill='274F73',digits=2):
    length=width*value/limit
    assert 0<length<=width
    box(x,y+7,length,15,fill)
    txt(x+length+7,y,88,29,f'{value:,.{digits}f}',16,I,True)

def related_competition():
    add('関連研究   /   SM配分   /   Zhaoら［6］と本研究の検証実験','関連研究｜SM配分と資源競合',None,
        'Zhaoらは式4で、同時実行時の単独時に対する時間比を、SM数を減らした影響と同じSM数で同時実行した影響に分けました。'
        'Themisでは性能カウンタと学習済みモデルから遅れを予測し、要求性能に応じてSM配分を調整します。'
        'ここでは遅れの分け方を検証しました。Themis自体の再実装や予測精度の追試は行っていません。'
        'H100 PCIeで各16 MiBの独立した入力を別の出力に32回コピーします。各114ブロック、1ブロック1024スレッドで固定しました。'
        '①は通常ストリームで逐次実行します。②と③はGCでAに56 SM、Bに58 SMを割り当てます。'
        '①と②ではGCの有無も変わります。②と③はSM割当てを固定し、実行の重なりを変えました。'
        '実行時間の棒はAの開始から完了までのCUDAイベント時間の中央値です。L2読出ミス率とDRAM読出量はAとBを合わせた範囲でNsight Computeを使って各3回測定し、中央値を示しています。L2読出ミス率は100%からL2読出ヒット率を引いた値です。'
        'Bの同時実行による時間の増加にはL2容量とメモリ帯域など複数の競合が含まれ得ます。'
        '\nresults/copy_interference/baseline/summary.csv　plain_serial、gc_grid114_serial、gc_grid114_parallel')
    import csv
    with Path('../../../results/copy_interference/p15/summary.csv').open() as stream:
        diag={row['config']:row for row in csv.DictReader(stream)}
    trace=diag['gc_serial']
    assert int(trace['late_min'])==int(trace['late_max'])==2
    assert int(diag['gc_serial_112']['late_max'])==0
    tail=float(trace['tail_only_us'])
    pages[-1]['notes']+=(
        '\n追加診断では、1 SMに常駐できるのは通常版・計時版ともに最大2ブロックと確認しました。'
        '②では全11試行で2ブロックが先行ブロックの終了後に開始しました。'
        f"最初の開始から最後の開始までの中央値は{float(trace['last_start_us']):.2f} µsです。"
        f"先行112個のうち最後の1個が終了してからAが完了するまでの中央値は{tail:.3f} µsです。"
        'この時間は開始待ちそのものではなく、末尾の2個だけが動いていた時間です。'
        'Aの総コピー量を変えず、Aだけ112ブロックに変更すると、全11試行で遅れて開始するブロックがなくなりました。'
        f"別途、時刻記録を外した51試行では、Aの実行時間は{float(trace['a_us']):.2f} µsから"
        f"{float(diag['gc_serial_112']['a_us']):.2f} µsに短縮しました。"
        '各ブロックの担当量も変わるため、棒グラフの時間差すべてをこの末尾の時間で説明することはできません。'
        '②と③はいずれも2ブロックが遅れて開始しています。P7のL2とDRAMはAとBの合計範囲で、'
        '同時実行時の追加遅延に占めるキャッシュミスの寄与率を示すものではありません。'
        '\n追加診断　experiments/copy_interference/p15.cu、results/copy_interference/p15/summary.csv')
    line(85,'Zhaoら［6］は、SM数の減少と共有資源の競合が実行時間に与える影響を分けて調べた。')
    line(113,'同じSM数でも、同時に動かす相手によって処理の遅れが変わることが分かった。')
    box(42,145,876,1,L)
    line(149,'H100で独立したコピー処理 A と B を実行し、A の開始から完了までの時間を比べた。')
    center(42,176,876,22,'各16 MiBを114ブロックで32回コピー　｜　実行時間は51回、L2・DRAMは各3回の中央値',G,False,15)
    modes=('plain_serial','gc_grid114_serial','gc_grid114_parallel')
    times=[copy_stat(16,mode,'a_us') for mode in modes]
    misses=[100-copy_stat(16,mode,'l2_read_pct') for mode in modes]
    reads=[copy_stat(16,mode,'dram_read_mib') for mode in modes]
    for x,w,title in [(42,146,'実行方法'),(188,159,'A 実行中のSM配分'),(347,187,'A の実行時間（µs）'),
                      (534,178,'A＋B のL2ミス率'),(712,206,'A＋B のDRAM読出量（MiB）')]:
        center(x,199,w,23,title,N,True,15)
    for y in (198,223,312):
        box(42,y,876,1,N)
    for j,label in enumerate(('① 逐次・GCなし','② 逐次・GCあり','③ 同時・GCあり')):
        y=225+29*j
        txt(48,y,137,27,label,16,I,True)
        if not j:
            block(191,y+1,154,25,'A  114 SM','274F73',W,15)
        else:
            block(191,y+1,75,25,'A  56','274F73',W,15)
            block(268,y+1,77,25,'空き  58' if j==1 else 'B  58','DFE6EB' if j==1 else 'BECBD5',I,15)
        for x,w,maximum,value,unit in ((361,98,1500,times[j],''),(548,91,100,misses[j],'%'),
                                       (725,111,1024,reads[j],'')):
            length=w*value/maximum
            box(x,y+6,length,15,'274F73' if j==2 else '8796A2')
            txt(x+length+5,y,76,27,f'{value:,.2f}{unit}',16,I,True)
    for x in (361,548,725):
        box(x,224,1,88,G)
    ratio=reads[2]/reads[1]
    line(315,'①→②　56 SMでは1基に2ブロックずつ、計112個しか常駐できず、残る2個が開始を待った。',
         f'先行112個の完了後も約{tail:.0f} µsかかった（別測定）。A の実行時間は{times[1]/times[0]:.2f}倍に延びた。')
    line(370,'②→③　同時に使う入出力が32 MiBから64 MiBに増え、共有L2の容量（50 MiB）を超えた。',
         f'L2ミス率は{misses[2]-misses[1]:.2f}ポイント上がり、DRAM読出量は{ratio:.2f}倍、A の実行時間は{times[2]/times[1]:.2f}倍になった。')
    bg_close('SM配分を決めるには、計算の並列性と同時実行による資源競合の両方を考慮する必要がある。',
             (6,'Eq. 4, Fig. 2（グラフは本研究の実測）'))
related_competition()

# 7
def related_l2():
    add('関連研究   /   SM配分   /   Elvingerら［1］と本研究の検証実験','関連研究｜L2キャッシュ競合が並列化の効果に与える影響',None,
        'Elvingerらの図3ではH100を64 SMと68 SMのGCに分け、独立したコピーを反復しました。'
        '各入力16 MBでは2本の入出力の合計が64 MBになり、片方の実行時間は単独時の2.15倍でした。'
        '原論文の図3のL2ヒット率は単独時の値です。表は本研究のH100 PCIeで計測した値です。'
        '前頁の②③と同じ各114ブロックの実験から各8 MiBと16 MiBを抜粋しました。'
        '2本の入力と出力の合計はそれぞれ32 MiBと64 MiBです。実際にL2に常駐する容量とは限りません。'
        '各16 MiBでは、逐次実行中に繰り返し参照するのは1処理分の入力16 MiBと出力16 MiBです。'
        '同時実行ではAとBの入出力が合わせて64 MiBとなり、50 MiBの共有L2にはすべてを保持できません。'
        '各処理は同じ入力を32回読みます。次の参照までに入力が追い出されると、その部分はDRAMから読み直します。'
        '入力の延べ読み出し量は16 MiB×2処理×32回＝1,024 MiBです。同時実行のDRAM読出量は約1,013 MiBで、'
        '毎回ほぼ全量をDRAMから読む場合に近い値です。14 MiBの容量超過は、実際の追い出し量や再読出量を示す値ではありません。'
        '今回は2本を合わせた範囲を示します。L2読み出しセクタのヒット率とDRAM読み出し量はNsight Computeで別測定した3回の中央値です。'
        '全体時間は最初の開始から両方の完了までの51回の中央値です。追加の遅延がすべてL2ミスに起因するとは断定しません。'
        '\nresults/copy_interference/baseline/summary.csv　gc_grid114_serial、gc_grid114_parallel')
    line(85,'Elvingerら［1］は、H100のSMをGCで64基と68基に分け、二つのコピー処理を同時実行した。')
    line(113,'入出力の合計がL2容量を超えると、片方の実行時間が単独時の最大2.15倍に延びた。')
    box(42,145,876,1,L)
    line(149,'前ページの②と③で入力サイズを変え、A と B が両方終わるまでの時間とL2ヒット率を測った。')
    center(42,176,876,22,'H100 PCIe　｜　A は56 SM、B は58 SM　｜　共有L2は50 MiB　｜　各114ブロックで32回コピー',G,False,15)
    box(42,198,876,1,N)
    for x,w,t in [(42,100,'各入力'),(142,96,'実行方法'),(238,171,'L2読出ヒット率'),(409,183,'DRAM読出量（MiB）'),(592,326,'全体の実行時間（µs）')]:
        center(x,199,w,26,t,N,True,16)
    box(42,226,876,1,N)
    for i,size in enumerate((8,16)):
        y=227+56*i
        center(42,y,100,56,f'{size} MiB',N,True,16)
        for j,mode in enumerate(('gc_grid114_serial','gc_grid114_parallel')):
            v=y+28*j
            center(142,v,96,28,'② 逐次' if not j else '③ 同時',I,False,16)
            center(238,v,171,28,f"{copy_stat(size,mode,'l2_read_pct'):.2f}%",I,False,16)
            center(409,v,183,28,f"{copy_stat(size,mode,'dram_read_mib'):,.2f}",I,False,16)
            related_bar(599,v,223,copy_stat(size,mode,'total_us'),1500,'274F73' if j else '8796A2')
        box(42,y+55,876,1,N if i else L)
    box(599,227,1,111,G)
    hit,dram=[ [copy_stat(16,'gc_grid114_'+m,k) for m in ('serial','parallel')] for k in ('l2_read_pct','dram_read_mib')]
    change={s:100*(copy_stat(s,'gc_grid114_parallel','total_us')/copy_stat(s,'gc_grid114_serial','total_us')-1)
            for s in (8,16)}
    line(341,f'入出力の合計が32 MiBの場合、同時実行によって全体の実行時間が{-change[8]:.2f}%短縮した。')
    line(368,f'入出力の合計が64 MiBの場合、L2容量を超え、L2ヒット率が{hit[0]-hit[1]:.2f}ポイント低下した。')
    line(396,f'このとき、DRAM読出量は逐次実行の{dram[1]/dram[0]:.2f}倍に増え、全体の実行時間は{change[16]:.2f}%増加した。')
    bg_close('並列化によって高速化するには、SMの配分に加え、同時に参照するデータ量を考慮する必要がある。',(1,'§4.3, Fig. 3（表とグラフは本研究の実測）'))
related_l2()

# 8
def related_sm_question():
    add('関連研究   /   課題1   /   SM配分','関連研究｜SM配分における課題',None,
        '前の3ページから、SMの追加による効果は処理ごとに異なり、SMを分離してもL2の競合が残ると分かります。'
        'ここでは、SMを制限する側にもコストがあることを、2本の独立した行列加算の同時実行で確かめます。'
        'コピーの例と違い、Aは通常ストリームで全SMを利用でき、BだけをGCで制限します。'
        '各行列は2048行2048列のFP32、各512ブロック、各256スレッドです。加算を32回繰り返します。'
        '実行時間は52回、L2の読み出しセクタのヒット率は別測定6回の中央値です。'
        'Bの同時常駐上限は1 SMあたり8ブロックです。64 SMなら512ブロック分、8 SMなら64ブロック分です。'
        'Aも同じSMを使用できるため、実際に常駐する個数はこの上限以下です。'
        '事前計測は評価に用いるだけで、配分決定時に実行時間やヒット率を入力しません。'
        '\nresults/gc_two_stage/matrix_add/boundary/summary.csv')
    line(89,'Liangら［5］はSM数と速度の関係を、Elvingerら［1］はSM分割後のL2競合を調べた。')
    line(121,'SMを増やす効果は処理ごとに異なり、SMを分けるだけではL2競合を防げない。')
    box(42,158,876,1,L)
    line(166,'そこで、SM数を制限してL2の競合を抑えつつ、並列性をどこまで保てるかを調べた。')
    line(197,'H100で二つの行列加算を同時に実行し、B が使えるSM数だけを変えた。')
    center(42,228,876,23,'A は通常ストリーム　｜　各行列 2,048 × 2,048 要素　｜　各512ブロックで32回加算',G,False,15)
    box(42,255,876,1,N)
    for x,w,t in [(42,133,'B のSM上限'),(175,188,'B の常駐上限'),(363,170,'L2読出ヒット率'),(533,385,'全体の実行時間（ms）')]:
        center(x,257,w,30,t,N,True,16)
    box(42,288,876,1,N)
    for j,(lab,rec) in enumerate([('制限なし',d.free),('64 SM',d.limit64),('8 SM',d.narrow)]):
        y=290+27*j
        center(42,y,133,27,lab,N,True,16)
        center(175,y,188,27,f"{min(int(rec['b_capacity']),512)} ブロック",I,False,16)
        center(363,y,170,27,f"{rec['read_l2_pct']:.2f}%",I,False,16)
        related_bar(546,y,294,rec['total_us']/1000,3,'274F73' if j==1 else '8796A2',3)
    box(546,289,1,83,G)
    box(42,373,876,1,N)
    line(377,f"制限なしから64 SMにすると、全体時間が{-d.change_pct(d.free,d.limit64):.2f}%短縮した。",
         f"8 SMではL2ヒット率がさらに上がったが、全体時間は64 SMの{d.narrow['total_us']/d.limit64['total_us']:.2f}倍に延びた。")
    bg_close('課題1は、事前計測なしで並列性を保ち、L2競合を抑えるSM配分を決めることである。')
    for x,num in [(42,5),(482,1)]:
        author,venue,title,url=refs[num-1]
        tag=f'[{num}]  {author}  {venue}'
        txt(x,431,425,19,tag,12,G)
        source(tag,url)
        pages[-1]['notes']+=f'\n[{num}] {author}. {title}. {venue}\n{url}'
    pages[-1]['sources']=(5,1)
related_sm_question()

# 9
add('関連研究   /   研究目的と2つの課題','研究目的｜SM配分とタスク配置で依存タスク全体を高速化する',None,
    '各論文で確認された効果と本研究で検証する仮説を区別します。GCはL2を直接制御せず、依存辺は実際の共有データ量を保証しません。'
    'このため測定の最終基準はGPU上での全タスクの完了時間です。')
line(84,'同時に参照するデータ量がL2キャッシュ容量を超えると、',
     'キャッシュ競合によって処理が遅くなる［1］。')
line(138,'また、ブロックの実行順序を変更することで、データの再利用を促進できる［4］。')
line(165,'そこで、SM配分とタスク配置によってL2ヒット率を高め、',
     'DRAMからの再読み出しを削減することで、依存タスク全体の実行時間を短縮する。',bold=True)
txt(42,228,876,27,'課題1　並列性を維持しながらL2競合を抑えるSM配分を決定する',18,N,True)
line(255,'SM数を制限すると同時に参照するデータ量を抑えられる一方、過度な制限は並列性の低下を招く。')
line(282,'そこで、並列性を維持しながらL2競合を緩和できるSM配分手法を明らかにする。')
txt(42,318,876,27,'課題2　GCによるSM配分の下でデータの再利用を促すタスク配置を決定する',18,N,True)
line(345,'依存タスク間に別の処理が入ると、再利用するデータがL2から追い出される可能性がある。')
line(372,'そこで、依存関係と重要度に基づき、並列性とデータ再利用を両立する',
     'ストリーム割当て手法を明らかにする。')
end(443,'両者を実行前に決定し、L2ヒット率、DRAM読出量、',
    '依存タスク全体の実行時間から有効性を評価する。')

def proposal_overview():
    add('提案手法   /   静的スケジューリング','提案手法',None,
        '課題番号は評価の順序を表します。SM数を決めるには、補助ストリームで実行するタスクのブロック数が必要です。'
        'このため、先に各タスクをストリームに割り当て（課題2）、次にSM配分を決めます（課題1）。'
        '親子の依存関係をデータ共有の近似として用います。GCで制限するのは補助側が使用できるSM数です。'
        '推定Wave数はブロックの開始待ちの目安であり、実行時間やL2ヒット率を直接予測するものではありません。')
    line(87,'本研究の目的は、単一GPUにおける依存タスク全体の実行時間を短縮することである。')
    line(115,'そのための課題は大きく二つである。')
    line(143,'課題1　計算の並列性を維持しながら、L2キャッシュの競合を抑えるSM配分を決定する。')
    line(171,'課題2　依存タスク間でデータを再利用しやすいように、各タスクをストリームに割り当てる。')
    line(208,'これらの課題に対し、タスクのストリームへの割り当てと、',
         'GCによるSM配分を組み合わせた静的スケジューリング手法を提案する。',bold=True)
    line(266,'具体的には、以下の二つの処理を順に行う。')
    txt(42,298,876,27,'① タスクのストリームへの割り当て（課題2）',18,N,True)
    line(325,'依存関係と重要度に基づき、各タスクをどのストリームにどの順序で割り当てるかを決める。')
    txt(42,357,876,27,'② SM配分（課題1）',18,N,True)
    line(384,'各カーネルのブロック数と1 SMあたりの同時常駐可能ブロック数からWave数を見積もり、',
         '並列性の低下を抑えながら、GCで補助ストリームの使用SM数を制限する。')
    end(458,'事前プロファイリングなしで両者を実行前に決定し、L2ヒット率の向上と実行時間の短縮を図る。')

# 10. Static placement, matching stage::Structure and dag::schedule.
def placement_requirements(reuse_page):
    add('提案手法   /   課題2   /   タスクのストリームへの割り当て',
        '提案手法｜課題2｜タスクのストリームへの割り当て',None,
        f'P{reuse_page}で親の出力を早く読み直す効果が見られたことから、依存辺をデータ共有の手掛かりにします。'
        '入力はタスクIDと親子関係を持つDAG、出力はタスクごとのストリーム番号と投入順です。'
        '始点からの深さは、親がなければ0、それ以外は親の深さの最大値に1を加えます。同じ深さにあるタスクの最大数を5以下に制限した値がストリーム数です。'
        '重要度は終端までの最長経路上のタスク数です。全タスクを等しい重みで扱い、事前に実行時間を測りません。'
        '例えば親AからBとCに分岐し、B→D→Eと続いてCは終端の場合、Bの重要度は3、Cは1です。'
        '直前の段でAを置いたストリームにはBを優先して置き、Cは空いている別のストリームに置けます。'
        '直前の段が空きなら、その前の段に親がいても優先しません。親が複数いる場合は、そのいずれかが直前の段にあれば優先します。'
        '同じ段で新たに配置したタスクの子は次の段から候補になります。段は計画上の区切りで、実行時に段ごとの一括同期は入れません。'
        '別ストリームの親の完了はCUDAイベントで待ちます。Webグラフと疎行列では、入力共有量に応じて先頭の独立な2タスクの投入順だけを調整する追加規則があります。'
        '\n実装　gc_l2_study/edge/scheduler.hpp、experiments/gc_two_stage/policy.hpp')
    line(87,f'P{reuse_page}の結果を踏まえ、親の出力を子が早く再利用できるように、依存関係を基に配置を決める。')
    def step(y,num,title,first,second):
        txt(42,y,876,27,f'{num}　{title}',18,N,True)
        line(y+28,first,second)
    step(123,'①','DAGからストリーム数と各タスクの重要度を求める',
         '始点からの深さが同じタスクを数え、最も多い層のタスク数をストリーム数とする（上限5本）。',
         '終端の重要度は1とし、親の重要度は「子の重要度の最大値＋1」とする。')
    step(208,'②','配置を1段ずつ決める。各段で、タスクとストリームの組を列挙する',
         '親がないか、すべての親が前の段までに配置された未割り当てのタスクを候補とする。',
         '1段につき各ストリームに1タスクまで置ける。各候補と空きストリームの全組み合わせを求める。')
    step(293,'③','親子の連続性、重要度、IDの順に比較し、1組を選ぶ',
         '同じストリームの直前の段に親がいる組を優先する。同条件なら重要度の高いタスクを選ぶ。',
         '重要度も同じならタスクIDが小さい方を、同じタスクならストリーム番号が小さい方を選ぶ。')
    step(378,'④','選んだ組を確定し、全タスクを配置するまで繰り返す',
         '選んだ組を順に記録し、そのタスクまたはストリームを含む組を除いて③を繰り返す。',
         '組がなくなったら次の段に進み、②で候補を更新する。全タスクの割り当てが終わったら終了する。')
    box(42,468,876,1,L)
    center(42,470,876,32,'各タスクの割り当て先と投入順を実行前に決め、補助側のタスクをSM配分の計算に使う。',A,True,18)

pages.append(placement_requirements)

# 12. Four representative policies from the full comparison in the evaluation.
add('提案手法   /   課題2   /   既存手法との比較','提案手法｜課題2｜既存手法との比較',None,
    'ここでは単一GPUの2ストリームに同じ行列演算のDAGを配置します。全方式とも実行時間の事前計測は行いません。表の前提条件は本研究の比較実装におけるものです。HLFNETは全タスクを1枠とみなし、通信時間を0とします。親ストリーム継承は複数GPU向けの原手法から継承規則を取り出し、始点を順に別のストリームに置きます。Nimble式で各タスクが組める相手は親と子が各1件までです。選ばれなかった依存辺でも親の完了を待ちます。提案手法では、同じ段のタスクは別々のストリームに割り当てます。例えば、最初の段ではAをS0に、BをS1に置きます。次の段では同じストリームを再び使えます。A→D、B→C、D→E、C→Eの4辺について、同じストリームで親の直後に子がある辺を数えます。'
    '本研究の実装ではHLFNETは重要度の高い順に最早の空き枠へ割り当てます。親ストリーム継承では最小IDの親を選びます。'
    'Nimble式は最大マッチングで親子を組みます。提案手法の同点時はタスクID、ストリーム番号の小さい順に選びます。'
    'Eは両方の親の完了を待ちます。直前に置ける親は一方だけで、上限は3辺です。CとDの重要度が等しいため、'
    'この例だけで重要度の効果は判定できません。全5方式との比較は評価章に示します。'
    '実装　experiments/gc_two_stage/policy.hpp、nimble.hpp、gc_l2_study/edge/scheduler.hpp')
line(86,'HLFNETは重要度を優先するが、親の直後に子を置くことを配置の基準に含めない［9］。')
line(114,'Nimbleはストリーム間の同期を減らすために親子を組み、終端までの段数は使わない［10］。')
for y,first,second in [(153,'A','D'),(202,'B','C')]:
    block(48,y,60,30,first,'DFE6EB',I,17)
    center(108,y,44,30,'→',I,False,21)
    block(152,y,60,30,second,'DFE6EB',I,17)
    center(212,y,56,30,'↘' if y==153 else '↗',I,False,22)
block(268,177,60,30,'E','DFE6EB',I,17)
box(360,150,1,85,L)
txt(384,149,531,27,'行列加算 A ＝ X ＋ Y と B ＝ U ＋ V を別々に実行する。',17,I)
txt(384,178,531,27,'D ＝ 2A、C ＝ 2B を求め、最後に E ＝ D ＋ C を計算する。',17,I)
txt(384,207,531,27,'単一GPUの2ストリーム（S0、S1）を使い、IDは A～E の順とする。',16,G)
def placement_table():
    methods=[
        ('HLFNET','全タスクを同じ長さと仮定','優先する','考慮しない','ACE','BD'),
        ('親ストリーム継承','親の割り当てが確定済み','使わない','最小IDの親と同じ','AD','BCE'),
        ('Nimble式','組める親と子は各1件まで','使わない','最大マッチング','AD','BCE'),
        ('提案手法',('同じ段のタスクは、別々の','ストリームに割り当てる'),'連続性が同じ時','親の直後を優先','ADE','BC')]
    edges={'AD','BC','CE','DE'}
    rows=[]
    for label,assumption,priority,rule,s0,s1 in methods:
        pairs={s[i:i+2] for s in (s0,s1) for i in range(len(s)-1)}
        rows.append([label,assumption,priority,rule,' → '.join(s0),' → '.join(s1),f'{len(edges & pairs)} / {len(edges)}'])
    paper_table(243,[136,213,122,145,91,91,78],
                ['配置方式','前提条件（本比較）','重要度','親子の連続性','S0の順序','S1の順序','連続辺数'],
                rows,(26,26,26,26,41),15,'llllccc',hi=(4,))
placement_table()
line(393,'C と D のIDを入れ替えると、4方式とも同じストリームで親子が連続する辺は3本になった。')
box(42,429,876,1,L)
center(42,435,876,35,'提案手法は親子の連続性と重要度を組み合わせる。この例では補助側に B と C を置く。',A,True,18)
cite(9,10,11)

# 13. The same two matrix additions, with the stream assignment held fixed.
add('提案手法   /   課題1   /   SM配分の着眼点','提案手法｜課題1｜SM配分で考慮すること',None,
    'P12の行列加算AとBだけを使います。Aは通常のS0、BはGCを適用するS1に置き、GCなしでも同じ2本で実行します。'
    '各行列は2,048×2,048要素で、各512ブロック、1ブロック256スレッドです。入力を読み、同じ出力に和を書く操作を32回繰り返します。'
    'Bの常駐上限は起動数とSM上限×8の小さい方です。Aとの競合により実際の常駐数はこれを下回る場合があります。'
    '全体時間は52回の中央値で、AとBの読出ヒット率とDRAM読出量は別測定6回の中央値です。'
    '64 SMから8 SMで、Aは1.338 msから1.081 msに短縮し、Bは1.581 msから2.965 msに延びました。'
    'Bを単独で56 SMに固定した別測定では、448ブロックから449ブロックに変えると、最初と最後の開始時刻の差は0.64 µsから999.70 µsに増えました。'
    'Wave数は処理を何回に分けるかの目安です。キャッシュからの追い出し回数と時間への寄与は直接測っていません。'
    '\nresults/gc_two_stage/matrix_add/boundary/summary.csv',True)
line(86,'P12の行列加算 A と B を別々のストリームに置き、補助側 B のSM上限だけを変えた。')
line(114,'L2の競合を抑えるためにSM数を絞ったとき、並列性の低下が全体の時間にどう影響するかを調べた。')
center(42,148,876,24,'各行列 2,048 × 2,048 要素　｜　各512ブロックで32回加算　｜　1 SMに最大8ブロックが常駐',G,False,15)
paper_table(179,[123,165,170,164,254],['B のSM上限','B の常駐上限','L2読出ヒット率','DRAM読出量','全体の実行時間'],[
    [label,f"{int(min(z['b_blocks'],z['b_capacity']))} 個",pct(z['read_l2_pct']),f"{z['read_MB']:,.2f}",f(z['total_us']/1000,3)]
    for label,z in [('GCなし',d.free),('64 SM',d.limit64),('56 SM',d.limit56),('8 SM',d.narrow)]],31,16)
line(345,f"GCなしから64 SMに制限すると、DRAM読出量は{pct(-d.change_pct(d.free,d.limit64,'read_MB'))}減り、全体の時間は{pct(-d.change_pct(d.free,d.limit64))}短縮した。")
line(375,f"64 SMから8 SMに絞ると、L2読出ヒット率は{d.narrow['read_l2_pct']-d.limit64['read_l2_pct']:.2f}ポイント上がったが、全体時間は{d.narrow['total_us']/d.limit64['total_us']:.2f}倍になった。",
     '8 SMでは512個のうち少なくとも448個が開始を待ち、B の時間は1.581 msから2.965 msに延びた。')
box(42,442,876,1,L)
center(42,449,876,44,'L2の競合を抑えながら並列性を保つため、ブロックを何回に分けて処理するかを見積もる。',A,True,18)

# 15. Describe the static selector in the same four-step format as stream placement.
add('提案手法   /   課題1   /   SM配分の手順','提案手法｜課題1｜推定Wave数に基づくSM配分',None,
    '1 Waveは全対象SMに同時に常駐できるブロック数に相当する処理量です。各タスクはカーネル1回の起動に対応します。'
    'CUDA Graphで起動情報だけを記録し、カーネルは実行しません。通常のS0は全114 SMを使用でき、ほかのストリームは一つのGCを共有します。'
    '半分の57基を挟む56 SMと64 SMに絞るのは本研究の設計です。指定できる候補はほかにもあり、最適性の保証はありません。'
    'グループ分けには始点からの最長経路の辺数を使います。配置時に決めた段と必ずしも一致しません。'
    '補助側と全体が同時に満たすべき二つの制約を考え、同じブロックを二重に数えないよう最大値を取ります。'
    '同点なら同時にL2を参照するブロックを抑えるため小さい候補を採用します。L2ヒット率は選択に使いません。'
    '\n実装　gc_l2_study/applications/shared_gc/revised.cuh',True)
line(86,'各SMに一度に常駐できるブロック数を、使えるSMすべてで合計したものを1 Waveとする。')
def sm_step(y,num,title,first,second):
    txt(42,y,876,26,f'{num}　{title}',18,N,True)
    line(y+26,first,second)
sm_step(117,'①','通常側と補助側を分け、補助側のSM上限 S の候補を決める',
        '通常側のS0は全114 SMを使える。S1以降は共通のGCで使用できるSM数を制限する。',
        '8基単位で指定するため、全114基の半分（57基）を挟む56 SMと64 SMを候補とする。')
sm_step(197,'②','各タスクのブロック数を調べ、同じ条件のタスクをまとめる',
        '起動設定からブロック数を、CUDA Occupancy APIから1 SMあたりの最大常駐ブロック数 r を得る。',
        'DAGの深さと r が同じタスクをまとめ、補助側のブロック数 B と、通常側を含む総数 N を求める。')
sm_step(277,'③','各グループで補助側とGPU全体のWave数を求め、大きい方を採用する',
        '補助側は B ÷ (S × r)、GPU全体は N ÷ (114 × r) を計算し、それぞれ小数点以下を切り上げる。',
        '補助側のブロックは全体にも含まれる。二重に数えないよう、二つの値の最大値を使う。')
sm_step(357,'④','候補ごとに全グループの推定Wave数を合計し、補助側のSM上限を決める',
        '64 SMで合計が減る場合は、ブロックの開始待ちを減らすために64 SMを選ぶ。',
        '合計が同じ場合は、同時にL2へアクセスするブロック数を抑えるために56 SMを選ぶ。')
box(42,441,876,1,L)
center(42,442,876,32,'実行時間やL2ヒット率を事前に測らず、タスクの配置と起動設定からSM上限を決める。',A,True,18)
cite(13,14)

# 16. Keep the model example distinct from performance comparisons in the evaluation.
add('提案手法   /   課題1   /   既存手法との比較','提案手法｜課題1｜SM配分の計算例と既存手法との比較',None,
    'P13の行列加算では、補助側Bは512ブロックです。56 SMなら448ブロックが常駐でき、残り64個には次のWaveが必要です。'
    '64 SMなら上限は512個です。全体では114×8＝912個が上限で、Aも512個なら両候補で2 Waveと見積もります。'
    'Aを256個とした下段は選択が切り替わる仮想例です。実測の対象は上段です。'
    '下の表は各論文の配分手順を比較したもので、同一環境での性能比較は行っていません。'
    'Liangらは複数の独立したアプリケーションの特性を事前に測定し、同時実行する組とSM配分を探索します。'
    'ZhaoらのThemisは実行中の性能カウンタを使い、目標に応じてSM配分を調整します。'
    '評価章ではタスク配置を固定し、GCなし、56 SM固定、提案配分を比較します。',True)
line(86,'P13の補助側 B は512ブロックである。1 SMに最大8個、GPU全体に最大912個が常駐できる。')
line(114,'B に56 SMを割り当てると上限は448個で2 Wave、64 SMなら512個で1 Waveと見積もる。')
paper_table(150,[155,129,147,161,161,123],['通常側 A','A＋B の計','全体のWave数','56 SMの推定','64 SMの推定','選択結果'],[
    ['512個（P13）','1,024個','2','max(2, 2) ＝ 2','max(1, 2) ＝ 2','56 SM'],
    ['256個（仮定）','768個','1','max(2, 1) ＝ 2','max(1, 1) ＝ 1','64 SM']],30,16,'lccccc',accent=((1,5),(2,5)))
line(246,f'上段では両候補とも2 Waveだが、選んだ56 SMの実行時間は64 SMより{pct(d.change_pct(d.limit64,d.limit56))}長かった。')
paper_table(285,[179,265,139,293],['SM配分手法','前提条件・必要な情報','決定の時点','配分の決め方'],[
    ['Liangら［5］','実行時間とメモリ帯域の事前計測','計画作成時','同時実行する組とSM配分を探索'],
    ['Zhaoら［6］','性能カウンタと学習済みモデル','実行中に更新','性能低下を予測してSM配分を調整'],
    ['56 SM固定（対照）','GPUのSM数と指定単位','実行前に固定','タスクの規模によらず56 SMを使う'],
    ['提案手法','タスク配置・起動設定・常駐上限','実行前に固定','推定Wave数を比較し、同点なら56 SM']],28,15,'llll',hi=(4,))
box(42,433,876,1,L)
center(42,435,876,38,'提案手法は事前計測や実行中の調整を行わず、ブロック数と常駐上限に応じてSM数を決める。',A,True,18)
cite(5,6)

# Evaluation. Each slide states its comparison before showing the evidence.
# SM and placement tests are independent measurements. Only the main trial
# supports the step-by-step decomposition on the final page.
def evaluation(phase,title,comparison,notes,experiment=''):
    labels={'共通':'評価設計','課題1':'SM配分','課題2':'ストリーム割当てと投入順','課題1＋2':'総合評価'}
    if not experiment:
        experiment='配分試験' if phase=='課題1' else '配置試験' if phase=='課題2' else '主試験'
    section='評価   /   '+phase+'　'+labels[phase]+'   /   '+experiment
    add(section,'評価｜'+phase+'｜'+title,None,notes,True)
    line(91,comparison)

def finding(conclusion,detail=''):
    if detail:
        txt(42,419,876,24,detail,14,G)
        assert pages[-1]['shapes'][-1][6]==14,detail
    box(42,451,876,1,'718599')
    center(42,457,876,40,conclusion,A,True,18)
    assert pages[-1]['shapes'][-1][6]==18,conclusion

def grid(top,step,widths,head,rows,align,focus=(),best=(),sz=17):
    """An unboxed, aligned table. A tinted line identifies the comparison of interest."""
    assert sum(widths)==876 and len(head)==len(align)==len(widths)
    for i,row in enumerate([head,*rows]):
        assert len(row)==len(head)
        y=top+step*i
        if i in focus:box(42,y,876,step,'FDF0E3')
        x=42
        for j,(s,w) in enumerate(zip(row,widths)):
            emphasis=(i,j) in best or (i in focus and not j)
            c=N if not i else A if emphasis else I
            txt(x+7,y,w-14,step,s,sz,c,not i or emphasis,align[j])
            x+=w
        box(42,y+step-1,876,1,N if i==0 else L)
    box(42,top,876,1,N)

def bars(top,step,cols,head,rows,ticks,colors,fmt=pct,sz=17):
    """A horizontal bar per comparison, with the exact value and related measures aligned."""
    assert sum(cols)==876 and len(head)==len(cols) and len(colors)==len(rows)
    x=42
    for j,(h,w) in enumerate(zip(head,cols)):
        txt(x+4,top,w-8,25 if j==1 else 48,h,16,N,1,'l' if not j else 'c' if j==1 else 'r')
        x+=w
    x0=42+cols[0]+14
    x1=42+sum(cols[:2])-97
    base=top+49
    def px(v):return x0+(x1-x0)*(v-ticks[0])/(ticks[-1]-ticks[0])
    for t in ticks:
        u=px(t)
        center(u-22,top+24,44,21,str(t).replace('-','−'),G,False,14)
        box(u,base,1.1 if not t else .7,len(rows)*step,G if not t else L)
    box(42,base-1,876,1,L)
    for i,((name,v,*values),c) in enumerate(zip(rows,colors)):
        assert len(values)+2==len(cols) and ticks[0]<=v<=ticks[-1],(name,v,head)
        y=base+i*step
        txt(46,y,cols[0]-6,step,name,sz,I,c==A)
        h=min(21,step*.48)
        if v:box(min(px(0),px(v)),y+(step-h)/2,abs(px(v)-px(0)),h,c)
        txt(x1+4,y,85,step,fmt(v),sz,c,True,'r')
        x=42+sum(cols[:2])
        for value,w in zip(values,cols[2:]):
            txt(x+7,y,w-12,step,value,sz,I,False,'r')
            x+=w
        box(42,y+step-1,876,1,L)

plain='7A899D'
redbar='A41C3C'
s_all=d.s_all
s_base=d.s_base
s_fixed=d.s_fixed
assert all(r['chosen_sm']==d.direct[j]['sm'] for j,r in d.front.items())
# Evaluation overview. Keep the chapter entry and all subsequent page numbers unchanged.
add('評価   /   評価の目的と比較方法','評価',None,
    '提案手法はタスク配置を先に決めてからSM数を決めます。評価では各要因の効果を分けるため、'
    '最初にHLFNETの配置を固定してSM配分を比較し、次に各入力のSM上限を固定して配置を比較します。'
    '配置試験では既存5方式と提案配置のほかに、入力の共有判定を切り替えた2方式も調べます。'
    '総合評価は同じ63条件で別に測定します。GCなしのHLFNET、HLFNETに提案配分を加えた場合、'
    'さらに提案配置を適用した場合の順に比べます。別試験の短縮率は足しません。'
    'GPU時間には計画作成、データ転送、GCの作成・破棄を含めません。時間比は各条件を等しく扱った幾何平均です。'
    '\n実験記録　results/gc_two_stage/adopted/cases.csv、results/gc_two_stage/frontier/comparison.csv')
line(87,'提案するSM配分とタスクのストリームへの割り当てが、',
     '単一GPUで依存タスク全体の実行時間をどれだけ短縮するかを検証する。')
line(146,'H100 PCIeで7種類の処理を全63条件で実行し、最初のタスクの開始から全タスクの完了までを測る。')
txt(42,188,876,27,'課題1　GCによるSM配分の効果',18,N,True)
line(215,'既存手法のHLFNETで決めたストリーム割り当てと投入順を固定する。',
     '逐次実行を基準に、GCなし、56 SM固定、提案配分の実行時間を比較する。')
txt(42,279,876,27,'課題2　タスクのストリームへの割り当てと投入順の効果',18,N,True)
line(306,'入力ごとに課題1で選んだSM上限を固定し、提案配置と既存5方式を比較する。',
     '親タスクの直後に子タスクを置くことで、全体の実行時間が短くなるかを調べる。')
txt(42,370,876,27,'総合評価　SM配分とタスク配置を組み合わせた効果',18,N,True)
line(397,'GCなしのHLFNETを基準に、提案配分だけを適用した場合と、提案配置も加えた場合を比べる。',
     '実行時間の短縮に伴い、L2ヒット率が上がり、DRAM読出量が減ったかを確認する。')
end(473,f'両手法の併用でGCなしのHLFNETより63条件中{d.full_wins}条件で速くなり、GPU時間は{pct(d.full_gain)}短縮した。')

evaluation('共通','7種類の処理と全63条件の測定方法',
    'H100 PCIe（114 SM）で、各条件のGPU時間を51回測定し、中央値を比較する。',
    '時間はCUDAイベント、L2とDRAMはNsight Computeで測定します。L2は読み書きを含む全検索セクタのヒット率、'
    'DRAM読出量は10の6乗バイトを1 MBとします。各条件を等しく扱い、時間比と読出量比は幾何平均、'
    'L2ヒット率の差は算術平均です。モデルは出力処理だけを対象とします。配置8方式の追加試験は時間だけを測定しました。',
    '入力と計測範囲')
grid(130,31,[206,580,90],['対象','入力と計測した処理','条件数'],[
    [name,desc,str(len(js))] for (name,js),desc in zip(d.workloads,[
    'web-Google、web-BerkStan のリンク集計','SuiteSparse の疎行列を使った最小二乗法の勾配計算',
    '合成画像1,024枚の前処理と正規化相互相関','Kodak画像24枚の平滑化と転置',
    'llm.c の確率変換と交差エントロピー計算','Whisper、OPUS-MT、SmolLM2 の出力処理を各16条件',
    '合成入力の埋め込み集約（512または8,192ブロック）'])],'llr',sz=16)
line(384,'配分試験と主試験では、L2ヒット率とDRAM読出量も別に3回測り、中央値を使う。')
finding('比較の対象はGPUでの計算時間であり、計画作成・データ転送・GCの作成と破棄は含めない。',
        '各条件を等しく集計し、時間比とDRAM読出量比には幾何平均、L2ヒット率の差には算術平均を用いた。')

def sm_comparison_table():
    path,rows,keys,labels=comparison_data()
    ref='Adriaens et al., HPCA 2012, §3.5'
    url='https://www1.ece.neu.edu/~ningfang/SimPaper/The%20Case%20for%20GPGPU%20Spatial%20Multitasking.pdf#page=9'
    evaluation('課題1','SM配分によるGPU時間の短縮効果',
        '「＋」の4方式はHLFNETの配置と投入順を保ち、GCによる補助側のSM配分だけを変えた。',
        '逐次実行を1倍とします。HLFNETは終端までの段数が多いタスクから、依存関係を満たす最も早い空き枠に配置します。'
        '通常側は全114 SMを利用でき、補助側のストリームは一つのGCを共有します。'
        'Evenでは全114 SMの半分に最も近い8基単位の56 SMを選びます。'
        'Smart Evenは通常側と補助側の各グループで最大のブロック数を求め、各側でその数を超えるSM数の合計を最小化します。'
        'RoundsはEvenよりどちらの側の推定Wave数も増やさない候補の中で、両側の推定Wave数の和を最小化します。'
        '両方式は同点なら均等に近い配分を選びます。原論文の排他分割を仮定して計算した補助側の上限だけを共有GCに適用しました。'
        '提案手法では各グループで補助側とGPU全体の推定Wave数の大きい方を取り、その合計が減るときだけ64 SMにします。'
        '時間短縮率は丸め前の値から計算します。次ページからのSM全探索は同じ63条件での別測定です。'
        '\n実験記録　'+str(path)+'\n実装　experiments/gc_two_stage/rounds/policies.py\n'+ref+'　The Case for GPGPU Spatial Multitasking\n'+url,'SM配分の比較')
    rules={
        'serial':'1本のストリームで順に実行する。',
        'hlf':('終端までの段数が多いタスクから、','最も早く空く枠に置く。GCは使わない。'),
        'shared_even':'全114 SMの約半分の56 SMに固定する。',
        'shared_smart':('ブロック数から使い切れないSM数を','見積もり、余りが最も少ない配分を選ぶ。'),
        'shared_rounds':('通常側も補助側もEvenよりWave数を','増やさず、両側の合計を最小にする。'),
        'shared_proposed':('補助側と全体のWave数の大きい方を取り、','合計が減る時だけ56から64 SMに増やす。')}
    data=[[label,rules[k],f(float(rows[k]['serial_speedup']),3)+'倍',pct(float(rows[k]['avg_l2_pct'])),
           f(float(rows[k]['avg_read_MB']))+' MB'] for k,label in zip(keys,labels)]
    paper_table(128,[134,349,143,118,132],['手法','実行方法・SM配分の決め方','逐次比Speedup','L2ヒット率','DRAM読出量'],
                data,(30,31,46,31,46,46,46),16,'llrrr',accent=((6,0),(6,2),(4,3),(4,4)),accent_color=A)
    txt(42,410,634,28,'全63条件の速度は幾何平均、L2とDRAMは算術平均。次ページとは別に測定した。',14,G)
    txt(687,410,231,28,ref,13,G,False,'r')
    source(ref,url)
    gains=[pct(100*(1-float(rows[k]['serial_speedup'])/float(rows['shared_proposed']['serial_speedup'])))
           for k in ('hlf','shared_even','shared_rounds')]
    finding(f'提案手法はGPU時間をHLFNET単体比で{gains[0]}、Even比で{gains[1]}、Rounds比で{gains[2]}短縮した。')


sm_comparison_table()

gcgain=d.effects('hlf','fixed','GCなし → 56 SM固定')
tuning=d.effects('fixed','selected','56 SM固定 → 提案配分')
evaluation('課題1','GCの導入とSM数の調整による効果の比較',
    'HLFNETのまま、まず補助側を56 SMに制限し、次にブロック数に応じて56 SMか64 SMを選ぶ。',
    main[22]['notes']+'\n固定56 SMからの追加短縮の95%区間は'+d.interval('fixed')+'です。')
bars(142,55,[240,323,133,180],['変更前 → 変更後','GPU時間の短縮率（%）','L2差（pt）','DRAM読出削減率'],
     [(row[0],value,row[1],row[2]) for row,value in [(gcgain,s_fixed['saving_vs_hlf_pct']),(tuning,s_all['saving_vs_fixed_pct'])]],
     [0,2,4,6,8],[B,A])
line(323,'提案は53条件で56 SMを選び、固定配分と一致した。64 SMを選んだ10条件では8条件で短縮した。')
line(365,f'変更した10条件の短縮率は{pct(d.adjusted["saving_vs_fixed_pct"])}。全63条件では{pct(s_all["saving_vs_fixed_pct"])}で、L2ヒット率はわずかに低下した。')
finding('L2ヒット率の上昇は主にGCの導入時に見られた。SM数の調整による追加短縮は処理ごとに異なる。',
        '各行の左側を基準に集計した。短縮率は加算できない。pt はヒット率の差を表すパーセントポイント。')

evaluation('課題1','56 SMから64 SMへの変更による処理別の時間短縮率',
    '56 SM固定を基準に、提案配分での時間短縮率を処理別に示す。負の値は実行時間の増加を表す。',
    main[19]['notes']+'\n各処理の逐次比（逐次、HLFNET、固定、提案の順）\n'+'\n'.join('　'.join(r) for r in d.family_rows))
families=[]
for name,jobs in d.workloads:
    delta=100*(1-d.geom(d.front[j]['selected_us']/d.front[j]['fixed_us'] for j in jobs))
    changed=sum(d.front[j]['chosen_sm']==64 for j in jobs)
    families.append((name,delta,f'{changed} / {len(jobs)}',f(d.family_ratio(jobs,'selected'),3)+'倍'))
bars(124,29,[187,386,141,162],['対象','固定56 SMからの短縮率（%）','64 SM選択数','提案の逐次比'],
    families,[-2,0,4,8,12,14],[A if x[1]>0 else redbar if x[1]<0 else plain for x in families],sz=16)
line(385,'再帰ガウシアンとEmbeddingBag（8,192ブロック）では、推定Wave数が減っても遅くなった。')
finding('Web・疎行列・NCC画像照合で改善した。次に、選んだ配分と14配分中の最短時間を比べる。',
        '提案の逐次比は、逐次実行に対する速度向上倍率。EmbeddingBag は2条件のうち1条件だけ64 SMを選んだ。')

matrix_job='parabolic_fem'
trial=d.front[matrix_job]
sweep={n:d.sweep_rows[matrix_job,'hlf'+str(n)] for n in d.sm_list}
assert trial['chosen_sm']==64 and trial['fastest_sm']==72
assert max(sweep,key=lambda n:sweep[n]['l2_pct'])==48
evaluation('課題1','疎行列の勾配計算でのSM数と実行時間の関係',
    '疎行列 parabolic_fem の勾配計算で、HLFNETの配置を固定し、補助側を8～112 SMで比較した。',
    '実行前には56 SMと64 SMだけを比べます。実測14配分は評価用です。各配分のSM数、時間（µs）、L2（%）、DRAM読出量（MB）\n'+
    '\n'.join(f"{n}　{z['us']:.2f}　{z['l2_pct']:.2f}　{z['read_MB']:.2f}" for n,z in sweep.items()))
txt(42,126,475,24,'GPU時間（µs）　短いほど速い',16,N,1)
for tick in (0,4000,8000,12000):
    y=286-tick*.009
    box(86,y,830,.8,L if tick else G)
    txt(34,y-11,46,22,str(tick),13,G,0,'r')
for j,(n,z) in enumerate(sweep.items()):
    x=87+j*59.2
    c=A if n==64 else T if n==72 else B
    h=z['us']*.009
    box(x+13,286-h,33,h,c)
    center(x,263-h,59,22,str(round(z['us'])),c,True,14)
    center(x,288,59,23,str(n),c,True,16)
txt(42,288,42,23,'SM',15,G,1)
for x,c,t in [(576,A,'提案　64 SM'),(756,T,'最短　72 SM')]:
    box(x,136,18,11,c)
    txt(x+26,129,135,25,t,16,c,1)
line(324,f'推定Wave数の合計が56 SMの{trial["estimate56"]:,.0f}から64 SMの{trial["estimate64"]:,.0f}に減るため、64 SMを選んだ。')
line(366,f'提案は{f(trial["selected_us"])} µs、実測最短は{f(trial["best_us"])} µsで、差は{f(trial["selected_us"]-trial["best_us"])} µs（{pct(trial["gap_pct"])}）だった。')
finding('この入力では実測最短との差は0.30%だった。同じ方法で全63条件の差を調べる。',
        '14配分の測定値は評価のみに使用。L2ヒット率は48 SMで最高の80.25%となり、最短時間を記録した72 SMでは80.22%だった。')

evaluation('課題1','全63条件での提案配分の実行時間と最短時間の差',
    '入力ごとに14配分の最短時間を基準とし、固定56 SMと提案配分が何%長くかかったかを比較する。',
    main[21]['notes']+'\nOPUS-MTの入力分割は80、64、48、40、24行。試行を分けた場合の差は'+pct(d.held)+'です。')
bars(139,52,[146,323,104,101,101,101],['配分方式','最短との差（%）','最短一致','1%以内','2%以内','5%以内'],
    [(name,r['gap_pct'],*[str(d.within(key,t))+'件' for t in (0,1,2,5)]) for name,key,r in
     [('56 SM固定','fixed_gap_pct',s_fixed),('提案配分','gap_pct',s_all)]],[0,1,2,2.5],[B,A])
line(317,f'最短との差は平均{pct(s_fixed["gap_pct"])}から{pct(s_all["gap_pct"])}に縮まった。提案は63条件中{d.within("gap_pct",5)}条件で最短から5%以内に入った。')
line(360,f'最大差はOPUS-MTの{pct(d.worst["gap_pct"])}。56 SMと64 SMで推定Wave数が同じため、速い64 SMを選べなかった。')
finding('課題1では、固定配分より実測最短に近づいた。次に、提案が選んだSM数で配置を比べる。',
        '件数は累積。平均は時間比の幾何平均。最速配分を選ぶ26試行と差を測る25試行を分けた場合、提案の差は1.17%。')

evaluation('課題2','SM配分を固定したタスク配置の比較方法',
    '各入力に課題1で選んだ56 SMまたは64 SMを使い、ストリームの割当てと投入順だけを変える。',
    '最大5ストリームで、各タスクのコストを1とします。各論文の配置規則を同じ実行環境に適用しました。'
    'Webと疎行列の7件では入力配列のアドレス範囲を使い、先頭2タスクの共有量が補助タスクと後続タスクの共有量以上で、'
    'かつ正のときに補助側を先に投入します。対照として共有判定をHLFNETに加えた方式と提案から外した方式も測定しました。')
grid(134,34,[210,666],['配置方式','ストリームと投入順の決め方'],[
    ['親ストリーム継承','親と同じストリームを使う。親が複数ならIDの小さい親を選ぶ。'],
    ['Nimble式','依存辺の最大マッチングを使い、ストリーム間の同期を減らす。'],
    ['SCFNET','始点からの段数が小さい順に、最も早く空く位置に置く。'],
    ['段数＋件数','終端までの段数が多い順に、担当タスク数の少ない列に置く。'],
    ['HLFNET','終端までの段数が多い順に、最も早く空く位置に置く。'],
    ['提案配置','親の直後に子を置ける組を優先し、同点なら終端までの段数で決める。']],
    'll',focus=(6,),sz=16)
line(384,'Webと疎行列の7条件では、入力データの共有量から先頭2タスクの投入順を決める（共有判定）。')
finding('既存5方式と提案配置を比べ、さらに共有判定の有無を変えた2方式で効果を確かめる。',
        '最大5ストリーム。比較対象は各手法の配置規則を同一環境に実装したもの。全8方式で入力とSM数をそろえた。')

evaluation('課題2','提案配置と既存5方式・対照2方式の比較',
    '各方式から提案配置に替えたときの時間短縮率を示す。右の3列は全63条件の内訳である。',
    main[31]['notes']+'\n全方式のデータ　results/gc_two_stage/adopted/comparison.csv\n'+
    '\n'.join(f"{name}　NCC {v['pipeline']:.2f}%　再帰ガウシアン {v['gaussian']:.2f}%" for name,v in zip(d.labels,d.compared)))
assert [v['base'] for v in d.compared]==['parent','nimble','scf','rank','hlf','hlf_shared','edge']
names=['親ストリーム継承','Nimble式','SCFNET','段数＋件数','HLFNET','HLFNET＋共有判定','提案から共有判定を除外']
bars(124,31,[227,351,93,110,95],['比較元','提案配置への変更による短縮率（%）','短縮','同一計画','延長'],
     [(label,v['saving'],v['wins'],v['same'],v['losses']) for label,v in zip(names,d.compared)],
     [-1,0,2,4,6],[B,B,B,B,A,plain,redbar],sz=16)
box(42,327,876,1.3,G)
line(394,'HLFNETと比べると、画像処理2件は短縮、57件は同じ実行計画、疎行列4件は延長となった。')
finding(f'既存5方式で最速のHLFNETより{pct(d.best_existing["saving"])}短縮した。次に画像処理で配置の違いを調べる。',
        '下2行は共有判定の効果を調べる対照。重複を除く95通りの計画を各51回測定し、出力を照合した。')

plan_data=d.read('../block_validation/repeat/plans.csv')
def plan_at64(job,method):
    steps=next(row['steps'] for row in plan_data if row['job']==job and row['sm']=='64' and row['method']==method)
    return [tuple(map(int,x.split('.'))) for x in steps.strip('/').split('/')]
for method,seq in [('hlf',[0,4,3,2]),('proposed',[0,0,0,0])]:
    lanes=dict(plan_at64('gaussian',method))
    assert [lanes[i] for i in (0,24,48,72)]==seq
    assert all(d.cases[job,method]['sm']==64 for job in ['gaussian','pipeline',matrix_job])

# Paired retest at fixed 56 SM. Keep the original 64-SM trial and its aggregates intact.
gauss56={r['method']:r for r in d.read('../gaussian/fixed56/summary.csv')}
gauss_methods=('hlf','proposed')
g0,g1=[d.cases['gaussian',k] for k in gauss_methods]
for key,r in gauss56.items():
    assert r['sm']=='56'
    assert next(p['steps'] for p in plan_data if p['job']=='gaussian' and p['method']==key and p['sm']=='56') == next(
        p['steps'] for p in plan_data if p['job']=='gaussian' and p['method']==key and p['sm']=='64')
a56,b56=[gauss56[k] for k in gauss_methods]
gain0=100*(1-g1['base_us']/g0['base_us'])
gain_both=100*(1-g1['test_us']/g0['base_us'])
gain64=d.direct['gaussian']['same_sm_pct']
evaluation('課題2','再帰ガウシアンでSM数を固定したときの配置の効果',
    'Kodak画像24枚の処理時間を、GCなし・HLFNET（10.726 ms）を基準に比較した。',
    'GCなしでは両配置とも全ストリームが全114 SMを利用できます。GCありでは通常ストリーム0は全114 SMを使用可能です。'
    'ストリーム1～4は単一のGCを共有し、補助側の合計上限を56 SMまたは64 SMとしました。'
    '星印は提案するSM配分アルゴリズムが選んだ上限です。HLFNETと提案配置のどちらでも64 SMが選ばれました。'
    'GCなしの2行は64 SMと同じ主試験の値で、56 SMは別の追加試験です。'
    '図は1枚目の4工程です。24枚で72本の依存辺のうち同じストリームで親子が連続したのはHLFNETで0本、提案で72本です。'
    '56 SMの追加試験はσ=10、次数0のrecursiveGaussianです。参照実行と全画像の出力をバイト単位で照合しました。'
    '重複する割り当て計画は同じ実行結果を使用します。再帰ガウシアンでは提案配置の計画はedge56と同じです。'
    '5回の準備実行後に実行順を入れ替え、各方式を51回測定しました。GCの生成と破棄はGPU時間に含めません。'
    'Nsight Computeのapp-rangeで24枚全体のL2ヒット率（読書き合計）とDRAM読出量を別途測定しました。'
    '全行の時間短縮率は、1から各条件のGPU時間をGCなし・HLFNETのGPU時間で割った値を引き、百分率で示します。丸める前の中央値を用います。56 SMは測定回が異なるため参考値です。'
    f'主試験に記録された56 SMでも、HLFNETの{g0["fixed_us"]/1000:.3f} msから提案配置の{g1["fixed_us"]/1000:.3f} msへ{100*(1-g1["fixed_us"]/g0["fixed_us"]):.2f}%短縮しました。'
    'この比較は配置と投入順の効果を合わせて示しており、GCの導入効果やL2ヒット率だけの寄与を示しません。'
    '\n追加実験　experiments/gc_two_stage/gaussian/fixed56.py\n記録　results/gc_two_stage/gaussian/fixed56/summary.csv',
    '再帰ガウシアン・GCなし、56 SM固定、64 SM固定')
for x,t in [(42,'1枚目の配置'),(235,'平滑化'),(409,'転置'),(583,'平滑化'),(757,'転置')]:
    center(x,123,158,24,t,N,True,16)
for j,(method,label,c,fill) in enumerate([('hlf','HLFNET',B,LB),('proposed','提案配置',A,LA)]):
    y=150+j*31
    txt(47,y,175,27,label,17,c,1)
    lanes=dict(plan_at64('gaussian',method))
    for k in range(4):
        x=235+174*k
        block(x,y,158,27,f'ストリーム {lanes[24*k]}',fill,c,16)
        if k<3:center(x+156,y,20,27,'→',G,True,15)
gauss_step=21
gauss_top=214
gauss_base=gauss_top+49
gauss_rows=[
    ('GCなし・HLFNET',g0['base_us']/1000,g0['base_l2'],g0['base_mb']),
    ('GCなし・提案配置',g1['base_us']/1000,g1['base_l2'],g1['base_mb']),
    ('56 SM 固定・HLFNET',float(a56['gpu_ms']),a56['l2_pct'],a56['dram_read_MB']),
    ('56 SM 固定・提案配置',float(b56['gpu_ms']),b56['l2_pct'],b56['dram_read_MB']),
    ('64 SM 固定・HLFNET',g0['test_us']/1000,g0['test_l2'],g0['test_mb']),
    ('64 SM 固定・提案配置',g1['test_us']/1000,g1['test_l2'],g1['test_mb'])]
bars(gauss_top,gauss_step,[206,267,106,124,173],
     ['SM上限と配置','24枚のGPU時間（ms）','時間短縮率','L2ヒット率','DRAM読出量（MB）'],
     [(label,ms,'基準' if i==0 else pct(100*(1-ms/gauss_rows[0][1])),pct(float(l2)),f(mb))
      for i,(label,ms,l2,mb) in enumerate(gauss_rows)],
     [0,3,6,9,12],[B,A]*3,lambda v:f(v,3),sz=16)
for row in (2,4):box(42,gauss_base+row*gauss_step-1,876,1,N)
# The star marks the selected SM cap for either task placement.
assert g0['sm']==g1['sm']==64
for i,shape in enumerate(pages[-1]['shapes']):
    if shape[0]=='text' and shape[5]=='SM上限と配置':
        pages[-1]['shapes'][i]=(*shape[:4],25,*shape[5:])
txt(46,238,195,22,'★ 提案配分が選んだSM数',14,'B34D09',True)
for row in (4,5):
    center(220,gauss_base+row*gauss_step,23,gauss_step,'★','B34D09',True,16)
line(391,f"HLFNETのまま64 SMに制限すると、基準よりGPU時間が{-g0['gc_saving_pct']:.2f}%延びた。")
finding(f'提案配置は、GCなしで{gain0:.2f}%、GCで補助側を64 SMに制限すると{gain_both:.2f}%短縮した。',
        '負の短縮率は時間の増加を示す。56 SMは別測定のため参考値。GPU時間は51回、L2とDRAMは3回の中央値。')

assert plan_at64(matrix_job,'hlf')==[(1,0),(0,1),(2,0),(3,0)]
assert plan_at64(matrix_job,'proposed')==[(0,1),(1,0),(2,0),(3,0)]
hlf_mat,prop_mat=[d.cases[matrix_job,k] for k in ('hlf','proposed')]
delta_us=prop_mat['test_us']-hlf_mat['test_us']
delta_pct=100*delta_us/hlf_mat['test_us']
evaluation('課題2','疎行列の勾配計算でタスクの投入順を変えた効果',
    '疎行列 parabolic_fem の勾配計算で、補助側を64 SMに固定し、先頭2タスクの投入順だけを変えた。',
    'Mを行列、xとyをベクトルとし、a＝Mx、b＝Mᵀy、c＝Mᵀa、g＝c−bで最小二乗法の勾配gを求めます。'
    '通常側がa、c、g、補助側がbです。aとbは独立ですがこの対称行列では同じ行列データを読みます。'
    'ID 1、0、2、3をa、b、c、gと表しました。投入順は実際の開始時刻を保証しません。'
    '中央値の小さな差から、有意性や遅延の原因を断定することはできません。'
    '\n計画　results/gc_two_stage/block_validation/repeat/plans.csv','主試験・配置のみ変更')
for j,(label,ops) in enumerate([('HLFNET','abcg'),('提案配置','bacg')]):
    y=149+j*44
    txt(46,y,162,34,label,17,N,1)
    for k,op in enumerate(ops):
        x=210+180*k
        block(x,y,156,34,{'a':'a ＝ M x','b':'b ＝ Mᵀ y','c':'c ＝ Mᵀ a','g':'g ＝ c − b'}[op],
              LT if op=='b' else LB,T if op=='b' else B,16)
        if k<3:center(x+157,y,22,34,'→',G,True,16)
bars(241,38,[172,368,148,188],['投入順','GPU時間（µs）','L2ヒット率','DRAM読出量（MB）'],
     [(label,z['test_us'],pct(z['test_l2']),f(z['test_mb'])) for label,z in [('HLFNET　a → b',hlf_mat),('提案配置　b → a',prop_mat)]],
     [0,1000,2000,3000],[B,A],f)
line(379,f'共有判定で、同じ行列を読む a より b を先に投入すると、実行時間は{f(delta_us)} µs（{pct(delta_pct)}）長くなった。')
finding('配置変更で短縮したのは画像処理2件に限られ、共有判定を加えて速くなった条件はなかった。',
        '矢印は投入順。青は通常側、緑は補助側。a と b は独立で、どちらを先に投入しても計算結果は同じ。')

evaluation('課題1＋2','SM配分とタスク配置による処理別の時間短縮率',
    'GCなしのHLFNETを基準に、SM配分のみを変えた場合と、配置も変えた場合を比べた。',
    '主試験の全63条件です。2本の棒の分母は同じです。再帰ガウシアンはHLFNETにSM配分を加えると遅くなり、'
    '配置まで変えると短縮しました。前ページの配置単体の短縮率はSM配分を加えた後の時間が分母です。')
for x,c,label in [(45,B,'課題1　SM配分のみ'),(323,A,'課題1＋2　SM配分と配置')]:
    box(x,142,23,10,c)
    txt(x+32,132,265,28,label,16,c,1)
txt(632,132,284,28,'HLFNETからの時間短縮率（%）',16,N,1,'r')
for v in (0,5,10,15,20,25,30):
    x=253+v*16.5
    center(x-21,164,42,24,str(v),G,False,14)
    box(x,189,1,224,G if not v else L)
for i,(label,c) in enumerate([('配分のみ',B),('両方',A)]):
    txt(754+i*82,164,78,24,label,15,c,1,'r')
for i,(label,js) in enumerate(d.workloads):
    y=189+i*32
    txt(42,y,186,32,f'{label}（{len(js)}件）',16,I)
    for k,(key,c) in enumerate([('hlf_gc_us',B),('test_us',A)]):
        gain=100*(1-d.geom(d.direct[j][key]/d.direct[j]['base_us'] for j in js))
        x=253+gain*16.5
        box(min(x,253),y+5+k*12,abs(gain)*16.5,9,c)
        txt(754+k*82,y,78,32,f(gain),16,c,1,'r')
    box(42,y+31,876,.65,L)
finding('再帰ガウシアンはSM配分だけでは0.93%延びたが、配置も変えると基準より18.57%短縮した。',
        '負の値は時間の増加。Web・GPT-2・CTranslate2・EmbeddingBagでは配置と投入順が一致し、2本の棒は同じ長さになる。')

def gaussian_interaction(previous_page):
    """Effect of introducing the same GC cap, relative to each layout's own baseline."""
    import csv
    import numpy as np

    path=Path('../../../results/gc_two_stage/block_validation')
    times={m+str(s):{} for m in gauss_methods for s in (0,48,64)}
    with (path/'repeat/kodak_time.csv').open() as fp:
        for job,arm,i,ms in csv.reader(fp):
            if job=='gaussian' and arm in times:
                times[arm][int(i)]=float(ms)
    ids=np.random.default_rng(42).integers(0,51,(20000,51))
    def contrast(method,cap):
        x,y=[np.array([times[method+str(s)][i] for i in range(51)]) for s in (0,cap)]
        a,b=np.median(x),np.median(y)
        u,v=np.median(x[ids],axis=1),np.median(y[ids],axis=1)
        return 1000*(a-b),100*(1-b/a),1000*(u-v),100*(1-v/u)
    h,p=[contrast(m,64) for m in gauss_methods]
    h48,p48=[contrast(m,48) for m in gauss_methods]
    for m,record,result in zip(gauss_methods,(g0,g1),(h,p)):
        assert np.isclose(result[0],record['base_us']-record['test_us'])
        assert np.isclose(result[1],record['gc_saving_pct'])
        assert len({r['steps'] for r in plan_data if r['job']=='gaussian' and r['method']==m and r['sm'] in ('0','48','64')})==1
    # Time saved is positive. This is the negative of the interaction in elapsed time.
    diff=p[0]-h[0]
    lo,hi=np.percentile(p[2]-h[2],[2.5,97.5])
    plo,phi=np.percentile(p[3],[2.5,97.5])
    l2gap=g1['l2_change_pt']-g0['l2_change_pt']
    evaluation('課題1＋2','タスク配置とSM配分の相互作用',
        f'P{previous_page}の再帰ガウシアンで、各配置のGCなしを基準に、補助側を64 SMに制限した効果を比べた。',
        'P37の短縮率は全行でGCなしのHLFNETを基準にしています。この図はGCの効果を取り出すため、'
        '各配置のGCなしを基準とします。Kodak画像24枚の同じ96タスクで、配置ごとに投入順と割り当てを固定しました。'
        '図の短縮時間はGCなしの中央値から64 SMの中央値を引いた値で、正が短縮です。'
        f'提案配置とHLFNETの短縮時間の差は{f(p[0])} − ({f(h[0])}) ＝ {f(diff)} µsです。'
        '実行時間の増減で計算した場合には符号が逆になります。丸め前の数値を使います。'
        f'提案配置だけでのGC追加の短縮率は{pct(p[1])}、95%区間は{pct(plo)}～{pct(phi)}で、0を含みます。'
        'これは配置間の差についての区間とは異なります。51回の対応を保ったブートストラップ2万回の百分位区間です。'
        f'L2ヒット率の変化の差は{f(l2gap)}ポイントです。測定は各3回で、配置の変更に伴いストリーム間の同期も変わります。'
        '中間データの再利用と同時実行数の変化が関係する可能性がありますが、L2が原因とは断定できません。'
        '48 SMは事前に選んだ配分ではなく、同じ主試験で測定した追加の比較条件です。'
        '\nresults/gc_two_stage/block_validation/repeat/kodak_time.csv、repeat/plans.csv、kodak_profile.csv',
        '再帰ガウシアンの相互作用')
    bars(126,43,[135,439,135,167],['タスク配置','GCによる短縮時間（µs）','時間短縮率','L2ヒット率の変化'],
         [(label,result[0],pct(result[1]),f"{record['l2_change_pt']:+.2f} pt".replace('-','−'))
          for label,result,record in [('HLFNET',h,g0),('提案配置',p,g1)]],
         [-120,-80,-40,0,40],[redbar,B],lambda v:f(v),sz=17)
    line(273,f'同じ64 SMの制限で、HLFNETでは{f(-h[0])} µs延び、提案配置では{f(p[0])} µs短くなった。')
    line(304,f'短縮時間の差は{f(diff)} µsで、95%信頼区間は{f(lo)}～{f(hi)} µsとなり、0を含まない。',bold=True)
    line(342,f'参考として48 SMに制限した場合も、HLFNETでは{pct(-h48[1])}延び、提案配置では{pct(p48[1])}短縮した。')
    line(375,'L2ヒット率の変化も配置で異なるが、各3回の測定では、時間差の原因までは特定できない。')
    finding('再帰ガウシアンでは、タスク配置とSM配分の相互作用を実行時間の差から確認した。',
            f'各条件51回測定。提案配置でのGCによる時間短縮率の95%信頼区間（ブートストラップ法）は{pct(plo)}～{pct(phi)}。')

def gaussian_contributions(previous_page):
    """Four arms of the same 24-image trial; all displayed savings use HLFNET without GC."""
    import csv
    import numpy as np

    # Estimate the extra effect of GC after placement, preserving each randomized round.
    path=Path('../../../results/gc_two_stage/block_validation')
    times={'proposed0':{},'proposed64':{}}
    with (path/'repeat/kodak_time.csv').open() as fp:
        for job,arm,i,ms in csv.reader(fp):
            if job=='gaussian' and arm in times:
                times[arm][int(i)]=float(ms)
    a,b=[np.array([t[i] for i in range(51)]) for t in times.values()]
    assert np.allclose([np.median(a),np.median(b)],[g1['base_us']/1000,g1['test_us']/1000])
    ids=np.random.default_rng(42).integers(0,51,(20000,51))
    lo,hi=np.percentile(100*(1-np.median(b[ids],axis=1)/np.median(a[ids],axis=1)),[2.5,97.5])
    assert lo<0<hi
    for method,n in [('hlf',0),('proposed',72)]:
        streams=[[] for _ in range(5)]
        for task,lane in plan_at64('gaussian',method):
            streams[lane].append(task)
        assert sum(v==u+24 for s in streams for u,v in zip(s,s[1:]))==n

    def change(before,after):
        return pct(100*(1-after/before))
    placement=change(g0['base_us'],g1['base_us'])
    extra=pct(g1['gc_saving_pct'])
    total=change(g0['base_us'],g1['test_us'])
    evaluation('課題1＋2','再帰ガウシアンの高速化に寄与した要因',
        f'P{previous_page}の再帰ガウシアンはKodak画像24枚をまとめた1条件である。GCなしのHLFNETを基準とする。',
        '1枚につき平滑化、転置、平滑化、転置の順に実行します。画像同士は独立で、合計96タスク、依存辺72本です。'
        '通常側は全114 SMを使えます。GCを使う場合、補助ストリーム4本で64 SMを共有します。'
        'HLFNETでは全画像の平滑化を投入した後に転置を投入します。1枚目の4工程はS0、S4、S3、S2に分かれます。'
        '提案配置は画像ごとの4工程を同じストリームで連続させます。異なる画像を並行処理し、親の出力を子が早く読み出せます。'
        'ストリーム間の完了待ちを要する依存辺は72本から0本になります。'
        f'64 SM固定で配置と投入順を変えた場合は{pct(gain64)}短縮し、DRAM読出量は{change(g0["test_mb"],g1["test_mb"])}減少しました。'
        'L2での再利用と同期削減がそれぞれ何秒寄与したかは分離できません。HLFNETへのGC追加で時間が延びた原因もこの表だけでは断定できません。'
        f'提案配置でのGC追加は、GCなしの提案配置が分母で、短縮率は{extra}です。表の短縮率の差とは分母が異なります。'
        '各方式51回のGPU時間の中央値を比較し、同一ラウンドの対を保ったブートストラップを2万回行い、百分位法で95%区間を求めました。'
        'L2ヒット率は読み書き合計です。L2とDRAMは別測定3回の中央値です。'
        '\nresults/gc_two_stage/block_validation/repeat/kodak_time.csv、repeat/plans.csv、comparison.csv',
        '再帰ガウシアンの主試験')
    items=[('HLFNET',g0,'base'),('HLFNET',g0,'test'),('提案配置',g1,'base'),('提案配置',g1,'test')]
    rows=[]
    for name,r,key in items:
        us=r[key+'_us']
        rows.append([name,'なし' if key=='base' else '64 SM',f(us/1000,3),pct(r[key+'_l2']),
                     f(r[key+'_mb']), '基準' if not rows else change(g0['base_us'],us)])
    grid(130,33,[125,139,151,141,181,139],['タスク配置','補助SM上限','GPU時間（ms）','L2ヒット率','DRAM読出量（MB）','時間短縮率'],
         rows,'llrrrr',focus=(4,),best=((4,2),(4,3),(4,4),(4,5)),sz=16)
    line(303,'HLFNETのままSMを制限すると、L2ヒット率が下がり、DRAM読出量と実行時間が増えた。')
    line(332,'提案配置では、画像ごとに平滑化と転置を同じストリームで続け、中間データを早く再利用する。',
         '親子が連続する依存辺が0本から72本に増え、ストリームをまたぐ完了待ちが不要になった。')
    line(388,f'提案配置にGCを加えたときの短縮率は{extra}で、追加の効果は明確ではない。')
    finding(f'高速化の主因は配置と投入順の変更で、GCなしで{placement}、GC併用で{total}短縮した。',
            f'提案配置でのGC追加による短縮率の95%区間は{pct(lo)}～{pct(hi)}。GPU時間は各51回の中央値。')

evaluation('課題1＋2','全63条件でのGPU時間の短縮効果',
    '主試験では、GCなしのHLFNETに提案SM配分を加え、続いてタスク配置も変えた。',
    main[26]['notes']+'\n提案配置を固定してGCだけを追加する逆順の対照では、時間を8.43%短縮、L2は4.06ポイント上昇、'
    'DRAM読出量は7.41%減少しました。\n実験記録　results/gc_two_stage/adopted/cases.csv')
h0,h1,p0,p1=('hlf','base'),('hlf','test'),('proposed','base'),('proposed','test')
combined=[d.pair_row(label,before,after) for label,before,after in
          [('① SM配分を追加',h0,h1),('② さらに配置を変更',h1,p1),('全体　①と②を適用',h0,p1)]]
bars(139,49,[194,274,98,137,173],['変更内容','時間短縮率（%）','L2差（pt）','読出削減率','短縮／同じ／延長'],
     [(name,float(time[:-1]),l2,dram,counts) for name,l2,dram,time,counts in combined],
     [0,3,6,9],[B,B,A])
line(352,f'全体では{d.full_wins}条件で短縮し、そのうち{d.full_triples}条件でL2ヒット率の上昇とDRAM読出量の削減も確認した。')
line(384,f'提案配置を固定した場合も、GCでSMを制限するとGPU時間は{d.pair_row("",p0,p1)[3]}短縮した。')
finding(f'全体の短縮率は{pct(d.full_gain)}。主な効果はSM配分の{pct(d.hlf_all["saving"])}で、配置変更による追加短縮は{pct(d.same_gain)}だった。',
        '①と全体はGCなしのHLFNET比、②は配分後のHLFNET比。主試験は両試験とは別の測定で、短縮率は足さない。')

# 30
add('まとめ   /   研究課題への回答','まとめ｜課題1＋2｜全63条件の時間短縮には主にSM配分が寄与',None,
    'SM数の制限と2候補から選ぶ規則を区別します。主試験での基準はGCなしのHLFNETです。配分試験での追加短縮は56 SM固定が基準です。'
    '対象は入力が既知のGPU区間です。測定値を使わずに配分を決めますが、規則の設計に同じデータセットを使用したため未知入力への汎化は今後の課題です。',True)
line(98,'配置とSM数を事前計測なしで決め、63条件中59条件でGCなしのHLFNETより速くなった。',
     f'63条件全体では、GPU時間を逐次実行比で{pct(d.paired_result("serial_us"))}、GCなしのHLFNET比で{pct(d.full_gain)}短縮した。',bold=True)
study(184,'課題1　SM配分で共有L2の競合と並列性をどう両立するか',
     f'HLFNETにGCを加えると、L2ヒット率は{f(d.hlf_all["l2pt"])}ポイント上昇し、DRAM読出量は{pct(d.hlf_all["read_saving"])}減った。',
     f'時間は{pct(d.hlf_all["saving"])}短縮した。別の配分試験では、56 SM固定からの追加短縮は{pct(d.s_all["saving_vs_fixed_pct"])}だった。')
study(294,'課題2　同じSM配分でも、親子を連続して置くと効果があるか',
     f'同じSM数で配置を変えると、主試験でさらに{pct(d.same_gain)}短縮した。改善は画像処理2件に限られた。',
     '57件は同じ計画で、疎行列4件では時間が延びた。重要度だけの寄与は切り分けていない。')
end(410,'固定56 SMからの変更では、L2ヒット率が0.02ポイント下がっても実行時間は短くなった。',
    'このため、SM配分による時間短縮のすべてをL2ヒット率の上昇だけで説明することはできない。')
assert len(pages)==28
# 31–36
reuse(25,'付録   /   主試験   /   HLFNETでGCが有効だった28条件から7例を抜粋',{
    'アプリケーション別のSpeedup（逐次実行基準）':'アプリケーション別の速度向上倍率（逐次実行基準・抜粋7例）'})
reuse(26,'付録   /   主試験・7例の詳細',{'左はHLFNET単体、右は提案スケジューラ。':'矢印の左がHLFNET単体、右が提案。','P25':'P31','全63条件はP27':'全63条件はP29'})
add('付録   /   行列加算の予備実験   /   2本の同時実行','行列加算では、推定Wave数が同じでも実行時間は異なる',None,
    'P13と同じ予備実験です。どちらもAとBは512ブロックで、各ブロックは256スレッドです。'
    '実行時間は52回、メモリ指標は別測定6回の中央値です。全63条件の主試験には含めません。'
    '実験記録　results/gc_two_stage/matrix_add/boundary/summary.csv',True)
line(93,'P16で56 SMを選んだ例について、64 SMも実測して確かめた。対象は最初の行列加算2本だけ。')
line(131,'A ＝ X ＋ Y と B ＝ U ＋ V を同時に実行する。各行列は2,048 × 2,048要素で、加算を32回繰り返す。')
line(170,'A と B は各512ブロック。GPU全体の常駐上限は912個なので、両配分とも2 Waveを要する。')
paper_table(219,[153,128,124,139,176,156],['B の上限','A（µs）','B（µs）','L2ヒット率','DRAM読出量（MB）','全体（µs）'],
    [[lab,f(z['a_us']),f(z['b_us']),pct(z['l2_pct']),f(z['read_MB']),f(z['total_us'])]
     for lab,z in [('56 SM（提案）',d.limit56),('64 SM',d.limit64)]],37,16,accent=((1,1),(1,3),(1,4),(2,2),(2,5)))
line(356,f'56 SMでは、64 SMより A の処理は{f(d.limit64["a_us"]-d.limit56["a_us"])} µs短く、B の処理は{f(d.limit56["b_us"]-d.limit64["b_us"])} µs長い。')
end(415,f'56 SMの全体時間は64 SMより{pct(d.change_pct(d.limit64,d.limit56))}長かった。',
    '推定Wave数が同じでも、各タスクの所要時間と重なり方によって全体の時間は変わる。')
reuse(29,'付録   /   同じ提案配置でのGCの効果・主試験',{'P26の比較元':'P32の比較元'})
reuse(30,'付録   /   同じ提案配置で時間が延びた条件・主試験')
reuse(33,'付録   /   同じSM数で配置を変えた影響・主試験',{'tmt_symはGCの追加で7.46%短縮したが、同じ64 SMで投入順を変えると0.17%延びた。':'tmt_symはHLFNETにGCを加えると7.46%短縮し、そこから投入順を変えると0.17%延びた。'})

# 37–38. Academic papers and implementation manuals use the same numeric identifiers.
for k,desc in enumerate(['GPUの資源競合とタスク配置','SM配分、性能指標とキャッシュの再利用']):
    subset=refs[10*k:10*k+10]
    first_y,pitch=82,42
    add('付録   /   参考文献','参考文献｜共通｜'+desc,None,
        '\n'.join(f'[{k*10+j}] {a}. {title}. {v}\n{url}' for j,(a,v,title,url) in enumerate(subset,1)))
    for j,(author,venue,title,url) in enumerate(subset,1):
        y=first_y+(j-1)*pitch
        txt(42,y,50,46,f'[{10*k+j}]',16,N,True)
        txt(101,y,815,22,author+'    '+venue,14,G,False)
        txt(101,y+19,815,21,title,15,N,True)
        source(title,url)
        box(42,y+pitch-3,876,0.7,L)
# Preserve source IDs used by the evaluation charts and cross-references.
# The placement walkthrough (11) and wave diagnostic (14) are now folded into 10 and 13.
source_ids = [n for n in range(1,39) if n not in (11,14)]
assert len(pages)==len(source_ids)

# Record a consistent source trail in the speaker notes of the evaluation slides.
for n,pg in zip(source_ids,pages):
    if 17<=n<=30:
        record=('frontier/comparison.csv' if n<=23 else 'adopted/comparison.csv' if n<=25
                else 'adopted/cases.csv' if n in (26,27) else 'adopted/scheduler_pairs.csv')
        pg['notes']+='\n実験記録　results/gc_two_stage/'+record
    if n==18:pg['notes']+='\n［16］'+refs[15][-1]

def evidence():
    import csv
    root=Path('../../../results/gc_two_stage/stream_sync')
    results=[]
    for path in [root,root/'repeat']:
        with (path/'summary.csv').open() as f0:
            r=next(csv.DictReader(f0))
            assert int(r['pairs'])==400
            results.append({k:float(v) for k,v in r.items()})
    add('関連研究   /   タスク配置   /   Kwonら［10］と本研究の検証実験','関連研究｜タスク配置と計算の並列性',None,
        'Nimbleは依存関係のある演算をストリームに割り当てます。依存関係から許される並列性を保ちつつ、ストリームをまたぐ同期回数を最小化します。'
        '本研究の実験はその原理を調べる小さな例です。Nimble全体の再現や同時実行率の測定ではありません。'
        'AはXを2倍し、BはYを3倍します。CはAの出力に1を加えます。Bは独立です。各入力16 MiB、各4ブロック、1024スレッド、1 SMあたりの同時常駐上限は1ブロックです。'
        '3本の作業用ストリームは同じ8 SMのGCを共有します。A、B、Cの投入順を固定し、Cをストリーム2または0に置きます。'
        '別のストリームではAがイベントを記録し、Cがそのイベントを待ちます。同じストリームでは投入順が依存関係を保証します。'
        '回数はA→Cに必要な明示的なイベント待ちだけを数え、両条件に共通の開始と終了の計測用同期は除きます。待ち時間そのものは測っていません。'
        '条件の先行順を均等に無作為化した400組を2回実施しました。全体時間は共通の開始からBとCの両方が終わるまでの中央値です。'
        '出力を両配置で照合しました。2回とも全体時間の差は1 µs未満で、この例から他のDAGの性能は予測できません。'
        '\n実験　experiments/gc_two_stage/stream_sync　記録　results/gc_two_stage/stream_sync')
    line(89,'Kwonら［10］は、依存関係に沿ってタスクをストリームに割り当てるNimbleを提案した。')
    line(121,'独立したタスクの並列性を保ちながら、ストリーム間の同期回数を最小化できると示した。')
    box(42,158,876,1,L)
    line(166,'H100で A の出力を使う C の配置だけを変え、同期イベントの待ち回数と全体時間を比べた。')
    center(42,199,104,27,'依存関係',N,True,16)
    block(154,195,131,33,'A ＝ 2X','274F73',W,16)
    center(285,195,42,33,'→',N,True,21)
    block(327,195,144,33,'C ＝ A ＋ 1','DFE6EB',I,16)
    block(516,195,155,33,'B ＝ 3Y（独立）','D5DCE0',I,16)
    center(684,195,234,33,'各16 MiB・GC 8 SMを共有',G,False,15)
    box(42,242,876,1,N)
    for x,w,title in [(42,138,'A と C の配置'),(180,75,'Stream 0'),(255,75,'Stream 1'),(330,75,'Stream 2'),(405,88,'待ち回数'),(493,279,'全体時間（µs） 1回目'),(772,146,'2回目（µs）')]:
        center(x,244,w,31,title,N,True,15)
    box(42,276,876,1,N)
    for j,(key,lab) in enumerate([('separate_us','別ストリーム'),('same_us','同じストリーム')]):
        y=281+37*j
        center(42,y,138,30,lab,N,True,16)
        center(180,y,75,30,'A → C' if j else 'A',I,True,16)
        center(255,y,75,30,'B',I,True,16)
        center(330,y,75,30,'空き' if j else 'C',I,False,16)
        center(405,y,88,30,f'{1-j} 回',I,True,16)
        related_bar(504,y,168,results[0][key],1300,'274F73' if j else '8796A2')
        center(772,y,146,30,f"{results[1][key]:,.2f}",I,True,16)
    box(504,276,1,76,G)
    box(42,353,876,1,N)
    line(362,'A と C を同じストリームに置くと、B は独立に実行でき、A → C の同期待ちは1回から0回になった。',
         f"全体時間は1回目に{-results[0]['saving_pct']:.2f}%、2回目に{-results[1]['saving_pct']:.2f}%延びた。いずれも差は1 µs未満だった。")
    bg_close('親子を同じストリームに置くと同期は減ったが、この条件では全体時間は短縮しなかった。',(10,'Appendix A（本研究の実測は各400組の中央値）'))

# Keep one matrix example in the talk, with implementation details after the summary.
background_story = ('serial_model', 'parallel_model', 'gc_model', 'wave_model')
background_detail = ('block_intro', 3, 4, 'sm_memory', 'gpu_high_hit', 'sm_cutaway',
                     'copy_bytes', 'copy_evidence', 'occupancy', 'block_rounds', 'block_memory')

# Reused appendix figures have their own original titles in the source deck.
# Key the presentation headings by figure ID so insertions keep their labels.
appendix_headings = {
    'block_intro': ('共通', 'タスク、ブロック、SMの関係'),
    3: ('課題1', '各3ブロックのタスクを同時実行したときのSM利用'),
    4: ('課題1', '各6ブロックのタスクを同時実行したときのSM利用'),
    'sm_memory': ('共通', 'L2読出ヒット率とDRAM読出量の関係'),
    'gpu_high_hit': ('共通', '行列加算におけるGPU内部のデータ経路'),
    'sm_cutaway': ('共通', 'SM内部でのデータの読み出しと行列加算'),
    'copy_bytes': ('課題1', '二つのコピー処理の入出力とL2容量の比較'),
    'copy_evidence': ('課題1', 'コピー処理の逐次実行と同時実行の比較'),
    'occupancy': ('課題1', '行列加算の常駐Warp数と理論Occupancy'),
    'block_rounds': ('課題1', '512ブロックの行列加算におけるSM数とWave数'),
    'block_memory': ('課題1', 'SM配分と実行初期のメモリフットプリントの関係'),
    31: ('課題1＋2', '逐次実行を基準とした7例の速度向上倍率'),
    32: ('課題1＋2', '提案手法とHLFNET単体の比較（7例）'),
    33: ('課題1', '推定Wave数が同じ場合の行列加算の実行時間'),
    34: ('課題1', 'Webグラフと工学系疎行列7件でのGCの効果'),
    35: ('課題1', 'GCの導入で実行時間が延びた4条件'),
    36: ('課題2', 'データ共有量が等しい場合の投入順の影響'),
}

def assemble():
    # Page ids of the reused figures remain stable. Resolve references after
    # inserting agendas and the review slide, including those in speaker notes.
    original=dict(zip(source_ids,pages))
    pages.clear()
    starts={n:i for i,(n,_) in enumerate(chapter_info) if i>0}
    order=[]
    for n in original:
        if n==2:order.append('agenda0')
        if n in (3,4):continue
        if n==5:order.extend(('background_overview', 'comparison_intro', 'task_input_map', *background_story, 'reuse_order', 'background_summary'))
        if n==27:order.append('gaussian_interaction')
        if n==29:order.append('gaussian_contributions')
        if n==31:order.extend(background_detail)
        if n==9:order.append('evidence')
        if n==10:order.append('proposal_overview')
        order.append(n)
    for key,j in starts.items():
        order.insert(order.index(key),'agenda'+str(j))
    positions={key:i for i,key in enumerate(order,1)}
    assert len(positions)==len(order) and original.keys()<=positions.keys()
    toc=[(109+75*j,name,positions[n]) for j,(n,name) in enumerate(chapter_info)]
    agendas=[positions['agenda'+str(j)] for j in range(len(toc))]
    def resolve(t):
        return re.sub(r'(?<![a-zA-Z0-9])P(\d{1,2})(?![a-zA-Z0-9])',
                      lambda m:'P'+str(positions[int(m[1])]),t)
    for i,key in enumerate(order,1):
        if key=='background_overview':background_overview()
        elif key=='comparison_intro':comparison_intro()
        elif key=='task_input_map':task_input_map()
        elif key=='block_intro':block_intro()
        elif key=='wave_model':wave_model()
        elif key=='reuse_order':reuse_order()
        elif key=='background_summary':background_summary()
        elif key=='proposal_overview':proposal_overview()
        elif key=='gaussian_interaction':gaussian_interaction(positions[26])
        elif key=='gaussian_contributions':gaussian_contributions(positions[28])
        elif isinstance(key,int) and original[key] is placement_requirements:placement_requirements(positions['reuse_order'])
        elif key in background_story:reuse_model(background_story.index(key))
        elif key=='sm_memory':sm_memory()
        elif key=='gpu_high_hit':gpu_high_hit()
        elif key=='sm_cutaway':sm_cutaway()
        elif key=='copy_bytes':copy_bytes()
        elif key=='copy_evidence':copy_evidence()
        elif key=='occupancy':occupancy()
        elif key=='block_rounds':block_rounds()
        elif key=='block_memory':block_memory()
        elif key=='evidence':
            evidence()
        elif isinstance(key,str):
            agenda(agendas.index(i),toc)
        else:
            pg=original[key]
            pg['notes']=resolve(pg['notes'])
            pg['shapes']=[(*z[:5],str(i) if z[1:3]==(866,510) else resolve(z[5]),*z[6:])
                          if z[0]=='text' else z for z in pg['shapes']]
            pages.append(pg)
        if key in background_detail:
            amend(pages[-1],{'背景   /':'付録   /'})
        if key in appendix_headings:
            phase,topic=appendix_headings[key]
            pg=pages[-1]
            title=f'付録｜{phase}｜{topic}'
            assert d.font(True).getlength(title)*d.TITLE/100<=878*.967,title
            pg['shapes']=[(*z[:5],title,*z[6:]) if z[0]=='text' and z[2]==23 and z[5]==pg['title'] else z
                          for z in pg['shapes']]
            pg['title']=title
    return toc,agendas,positions

toc,agendas,positions=assemble()
d.toc_rows=toc

def align_tables():
    for pg in pages:
        shapes=pg['shapes']
        header_rows={z[2] for z in shapes if z[0]=='rect' and z[1]==42 and z[3]==876 and 20<z[4]<=50 and z[5]==N}
        if not header_rows:continue
        adjusted=[]
        for z in shapes:
            k,x,y,w,h,*a=z
            if k=='rect' and x==42 and w==876 and y in header_rows and a[0]==N:
                adjusted.extend([('rect',x,y,w,1.5,N),('rect',x,y+h-1,w,1,N)])
            elif k=='rect' and x==42 and w==876 and y>min(header_rows) and 20<h<=50 and a[0] in (W,LB,LA):
                continue
            elif k=='text' and y in header_rows and a[2]==W:
                adjusted.append((*z[:7],N,*z[8:]))
            else:adjusted.append(z)
        pg['shapes']=adjusted
align_tables()

# Draw speed comparisons from the same data labels used in the tables.
# The chart and supporting measurements stay editable in PowerPoint.
def speed_chart(source_id,top,bottom,widths,cols,headers,ticks,colors,grouped=False):
    pg=pages[positions[source_id]-1]
    zone=[z for z in pg['shapes'] if top<=z[2]<bottom]
    rows={}
    for z in zone:
        if z[0]=='text':rows.setdefault(z[2],[]).append(z[5])
    data=[rows[y] for y in sorted(rows)[1:]]
    assert data and len(data)==(7 if grouped else len(colors))
    assert sum(widths)==876 and len(widths)==len(headers)
    assert all(len(row)==len(cols) for row in data) and sorted(cols)==list(range(len(cols)))
    pg['shapes']=[z for z in pg['shapes'] if z not in zone]
    pages.append(pg)
    left=42
    axis=left+widths[0]+12
    right=left+widths[0]+widths[1]-(16 if grouped else 82)
    base=top+43
    step=(bottom-base)/len(data)
    def px(x):return axis+(x-ticks[0])/(ticks[-1]-ticks[0])*(right-axis)
    for v in ticks:
        x=px(v)
        center(x-21,base-22,42,20,str(v).replace('-','−'),G,False,13)
        box(x,base,1.1 if v==0 else .65,bottom-base,N if v==0 else L)
    for i,w in enumerate(widths):
        align='l' if i in [0,1] else 'r'
        if i==1:
            txt(left,top,w,21,headers[i],16,N,1,'c')
        else:
            c=colors[i-2] if grouped and i>1 else N
            txt(left,top+7,w-4,30,headers[i],15,c,1,align)
        left+=w
    box(42,base-.8,876,.8,L)
    for j,row in enumerate(data):
        y=base+j*step
        mid=y+step/2
        left=42
        label=row[cols[0]]+('（'+row[1]+'件）' if grouped else '')
        txt(left,y,widths[0]-5,step,label,16,I,1 if grouped else 0)
        for k in range(4 if grouped else 1):
            s=row[cols[1+k]]
            v=float(s.replace('−','-').lstrip('約').rstrip('%倍'))
            assert ticks[0]<=v<=ticks[-1]
            color=colors[k if grouped else j]
            size=6 if grouped else min(20,step*.52)
            y_bar=mid+(k-1.5)*7 if grouped else mid
            if v:box(min(px(v),px(0)),y_bar-size/2,abs(px(v)-px(0)),size,color)
            if not grouped:
                txt(max(px(v),px(0))+6,y,75,step,s,16,color,1)
        left=42+widths[0]+widths[1]
        for k,w in enumerate(widths[2:]):
            s=row[cols[1+k if grouped else 2+k]]
            txt(left,y,w-4,step,s,15 if grouped or len(data)>4 else 16,colors[k] if grouped else I,grouped,'r')
            left+=w
        if j<len(data)-1:box(42,y+step-.4,876,.6,'DFE6EF')
    box(42,bottom,876,.9,L)
    assert pages.pop() is pg

muted='6A7E99'
slower='A41C3C'
speed_chart('copy_evidence',209,449,[140,374,167,195],[0,1,2,3],
    ['各入力と実行順','両方の完了まで（µs）　短いほど速い','L2読出ヒット率（%）','DRAM読出量（MiB）'],[0,350,700,1050,1400],[B,T,B,slower,B,slower])
speed_chart(13,179,337,[108,332,128,142,166],[0,4,1,2,3],
    ['B のSM上限','全体の実行時間（ms）','B の常駐上限','L2読出ヒット率','DRAM読出量（MB）'],[0,1,2,3],[B,T,T,slower])
speed_chart(32,132,410,[134,228,39,141,77,84,173],[0,6,1,2,3,4,5],
    ['対象','時間短縮率（%）','SM','L2ヒット率（%）','差（pt）','読出減','GPU時間（ms）'],[0,10,20,30],[A]*7)
speed_chart(33,205,342,[121,353,87,87,99,129],[0,5,1,2,3,4],
    ['B の上限','全体の時間（µs）　短いほど速い','A（µs）','B（µs）','L2ヒット率','DRAM読出（MB）'],[0,600,1200,1800],[A,T])
speed_chart(34,130,410,[145,322,94,98,101,116],[0,5,1,2,3,4],
    ['データセット','時間短縮率（%）','L2差（pt）','読出削減率','GCなし（ms）','提案配分（ms）'],[0,2,4,6,8],[A]*7)
speed_chart(35,132,338,[231,230,47,83,84,106,95],[0,6,1,2,3,4,5],
    ['処理と入力分割','時間延長率（%）','SM','L2差（pt）','読出減','GCなし（µs）','提案（µs）'],[0,1,2,3,4,5],[slower]*4)
speed_chart(36,239,410,[162,367,75,133,139],[0,4,1,2,3],
    ['入力','投入順の変更による時間短縮率（%）','配分','HLFNET（µs）','提案配置（µs）'],[-0.2,-0.15,-0.1,-0.05,0],[slower]*4)


def apply_figure_colours():
    """Recolour diagram and plot shapes without rebuilding their text or geometry."""
    blue,grey='274F73','555E66'
    blue_fill,grey_fill='E0EAF2','DCDFE0'
    loss,loss_fill='90483A','F5EBE6'
    diagrams={
        task_ink['A']:blue,task_ink['B']:grey,
        task_fill['A']:blue_fill,task_fill['B']:grey_fill,
        B:blue,T:grey,A:loss,LB:'EDF1F4',LT:grey_fill,LA:loss_fill,
        '3D5066':'4E5A63','40566D':'4E5A63','536882':'53616C',
        'DFE5EB':'E4E8EB','A1B3C4':'A8B3BC','9CABB9':'A5ADB4',
        'E4E8EE':'EFF0F1','E7EBF0':'EFF0F1','EDEFF3':'EFF0F1','EFF2F6':'EFF0F1',
    }
    # Series labels share their bar's hue. Neutral values use a darker ink
    # than the neutral bars, so the small labels remain legible on white.
    bars={B:'85919C',T:blue,A:blue,slower:loss,'7A899D':'A9B0B7',
          LB:'EAEDF0',LT:blue_fill,LA:blue_fill,'DFE6EF':'E2E5E7'}
    # Keys are the source identifiers consumed by assemble(), not slide numbers.
    figures=('background_overview','comparison_intro','task_input_map',*background_story,'reuse_order',
             10,12,*background_detail)
    charts=(13,20,21,22,23,25,26,27,28,29,'copy_evidence',31,32,33,34,35,36)
    # Distinguish extra series (measured optimum, baseline, etc.) from the proposal.
    variants={
        22:{T:'25282B',B:'9DA7AF',A:'316B97'},
        31:{B:'ABB3BA',T:'71787E'},
        33:{T:'77838C'},
        'copy_evidence':{task_ink['A']:blue,task_ink['B']:grey},
    }
    for key in (*figures,*charts):
        shapes=pages[positions[key]-1]['shapes']
        palette=(bars if key in charts else diagrams) | variants.get(key,{})
        for i,z in enumerate(shapes):
            kind,x,y=z[:3]
            # Exclude page furniture, the concluding sentence, and the
            # adjacent reference tables on the four introductory models.
            if y<80 or y>=457 or (key in (10,12,13) and y>=430) or (key in background_story and x>=596):
                continue
            field=5 if kind=='rect' else 7
            colour=palette.get(z[field])
            if colour is None:continue
            if kind=='text' and colour in ('85919C','A9B0B7','9DA7AF','ABB3BA','77838C','71787E'):
                colour=grey
            elif kind=='rect' and colour==grey:
                colour='656B70'
            shapes[i]=(*z[:field],colour,*z[field+1:])

apply_figure_colours()

def export_diagrams(base,doc,diagram_ids):
    # Export a separate native deck without changing the main slide sequence.
    full=pages[:]
    try:
        pages[:]=[full[n-1] for n in diagram_ids]
        d.OUT=base
        d.render_pptx()
    finally:
        pages[:]=full
        d.OUT=out
    with pymupdf.open() as diagrams:
        for n in diagram_ids:
            diagrams.insert_pdf(doc,from_page=n-1,to_page=n-1)
        diagrams.set_toc([[1,pages[n-1]['title'],i] for i,n in enumerate(diagram_ids,1)])
        diagrams.save(base.with_suffix('.pdf'),garbage=4,deflate=True)


def render():
    for i,p in enumerate(pages,1):
        assert any(z[0]=='text' and z[1]==866 and z[5]==str(i) for z in p['shapes'])
        for kind,x,y,w,h,*attrs in p['shapes']:
            if kind=='text':
                t,size,_,bold,_=attrs
                ratio=d.font(bold).getlength(t)*size/100/w
                if ratio>.995:print('Review width',i,round(ratio,2),t)
        assert 'preview' not in p
    d.render_pptx()
    doc=d.render_pdf()
    prs=Presentation(out.with_suffix('.pptx'))
    for a in agendas:
        for y,name,n in toc:
            assert name in pages[n-1]['title']
            doc[a-1].insert_link({'kind':pymupdf.LINK_GOTO,'page':n-1,'to':pymupdf.Point(0,0),
                                  'from':pymupdf.Rect(42,y,918,y+63)})
            for shape in prs.slides[a-1].shapes:
                if shape.has_text_frame and shape.text and shape.top==d.Pt(y):
                    shape.click_action.target_slide=prs.slides[n-1]
    prs.save(out.with_suffix('.pptx'))
    roots={1,positions['block_intro'],positions[2],positions["background_overview"],*agendas,positions[31],positions[37]}
    doc.set_toc([[1 if i in roots else 2,p['title'],i] for i,p in enumerate(pages,1)])
    out.with_suffix('.pdf').write_bytes(doc.tobytes(garbage=4,deflate=True))
    check=Presentation(out.with_suffix('.pptx'))
    assert len(check.slides)==len(doc)==len(pages)
    for i,(s,p) in enumerate(zip(check.slides,pages)):
        assert s.notes_slide.notes_text_frame.text==p['notes']
        assert [sh.text for sh in s.shapes if sh.has_text_frame and sh.text]==[z[5] for z in p['shapes'] if z[0]=='text']
    doc.close()
    doc=pymupdf.open(out.with_suffix('.pdf'))
    assert not doc.is_repaired
    for a in agendas:
        assert [link['page']+1 for link in doc[a-1].get_links()]==[n for _,_,n in toc]
        linked=[sh.click_action.target_slide for sh in check.slides[a-1].shapes
                if sh.has_text_frame and sh.text and sh.top in [d.Pt(y) for y,_,_ in toc]]
        assert linked==[check.slides[n-1] for _,_,n in toc for _ in range(3)]
    assert sum(len(p.get_links()) for p in (doc[-2],doc[-1]))==len(refs)
    contact=Image.new('RGB',(3*618,((len(doc)+2)//3)*351),'#c8d5e5')
    for i,p in enumerate(doc):
        pix=p.get_pixmap(matrix=pymupdf.Matrix(.635,.635))
        contact.paste(Image.frombytes('RGB',(pix.width,pix.height),pix.samples),(i%3*618+4,i//3*351+4))
    contact.save(out.with_suffix('.png'))
    # Preserve page numbers and speaker notes in the figure-only excerpt.
    export_groups = {
        '_proposal': list(range(positions['proposal_overview'], positions['agenda3'])),
        '_background': list(range(positions['background_overview'], positions['reuse_order']+1)),
        '_hardware': [positions[k] for k in ('task_input_map', *background_story, *background_detail[3:])],
        '_l2_hit': [positions['gpu_high_hit'], positions['sm_cutaway']],
    }
    for suffix,diagram_ids in export_groups.items():
        export_diagrams(out.with_name(out.name+suffix),doc,diagram_ids)
    evaluation_doc=pymupdf.open()
    start,end=positions[17]-1,positions[29]
    evaluation_doc.insert_pdf(doc,from_page=start,to_page=end-1)
    evaluation_doc.set_toc([[1 if n+1 in (positions[17],positions[19],positions[24],positions[28]) else 2,
                            pages[n]['title'],n-start+1] for n in range(start,end)])
    out.with_name(out.name+'_evaluation.pdf').write_bytes(evaluation_doc.tobytes(garbage=4,deflate=True))
    evaluation_doc.close()
    with pymupdf.open(out.with_name(out.name+'_evaluation.pdf')) as excerpt:
        assert len(excerpt)==end-start
        for i,page in enumerate(excerpt):
            assert page.get_pixmap().digest==doc[start+i].get_pixmap().digest
    with pymupdf.open(out.with_name(out.name+'_background.pdf')) as part:
        assert len(part)==positions['reuse_order']-positions['background_overview']+1
    # Refresh existing page links as well as the moved technical figures.
    previews={int(path.stem.split('_p')[-1]) for path in out.parent.glob(out.name+'_p[0-9]*.png')
              if path.stem.split('_p')[-1].isdigit()}
    previews.update((*export_groups['_background'], *export_groups['_hardware'], *(positions[k] for k in background_detail), positions[2], positions['background_summary'],
                     positions[5],positions[6],positions[7],positions[8],positions['evidence'],positions[19],positions[26],positions[29]))
    previews.update(range(positions['proposal_overview'],len(doc)+1))
    for n in sorted(previews):
        if 1<=n<=len(doc):
            doc[n-1].get_pixmap(matrix=pymupdf.Matrix(2,2)).save(out.with_name(f'{out.name}_p{n}.png'))
    print('Verified',len(pages),'pages, notes, TOC and references.')
    if '--preview' not in sys.argv:
        d.viewer(doc)
        viewer=out.with_suffix('.html').read_text()
        # Reuse the first agenda's links at each chapter break.
        sections=viewer.split('</section>')
        sections[1],anchor,tail=sections[1].partition('<a href=')
        assert anchor
        for a in agendas:
            sections[a-1]+=anchor+tail
        viewer='</section>'.join(sections).replace('q("#toc").onclick=()=>show(1);',
                                                    f'q("#toc").onclick=()=>show({agendas[0]-1});')
        assert f'q("#toc").onclick=()=>show({agendas[0]-1});' in viewer
        assert [i for i,v in enumerate(sections,1) if '<a href=' in v]==agendas
        out.with_suffix('.html').write_text(viewer)
        img=re.findall(r'data:image/png;base64,([^"]+)',viewer)
        assert len(img)==len(doc)
        assert re.findall(r'href="#(\d+)"',viewer)==[str(n) for _,_,n in toc]*len(agendas)
        for i,p in enumerate(doc):
            assert pymupdf.Pixmap(base64.b64decode(img[i])).digest==p.get_pixmap(matrix=pymupdf.Matrix(2,2)).digest
        print('All HTML pages match PDF.')
if __name__=='__main__':render()
