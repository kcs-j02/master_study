import csv
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import FancyBboxPatch
mpl.rcParams.update({'font.family':'Noto Sans CJK JP','font.size':12,'axes.unicode_minus':False,'pdf.fonttype':42})
ink='#153550';blue='#507797';orange='#ce570f';muted='#456079';line='#dbe5ed'
def read(f):
    with open(f) as fp:return list(csv.DictReader(fp))
data={(r['job'],r['method']):r for r in read('summary.csv')}
agg={r['method']:r for r in read('aggregate.csv') if r['subset']=='all'}
job='llm3_1024'
def page(i,title,sub):
    global fig
    fig=plt.figure(figsize=(14.4,8.1),facecolor='white')
    t(.053,.923,'GPU   /   Green Contexts      •      公開版 llm.c の GPT-2 出力処理',13,orange,True)
    t(.896,.923,f'{i:02d}  /  05',12,muted)
    t(.053,.815,title,24,ink,True)
    t(.053,.747,sub,14,muted)
def t(x,y,s,size=14,c=ink,b=False):
    fig.text(x,y,s,color=c,fontsize=size,weight='bold' if b else 'normal')
def done(name,msg,note):
    t(.053,.134,msg,14,ink,True)
    t(.053,.063,note,11.5,muted)
    pdf.savefig(fig);fig.savefig(name+'.png',dpi=115);plt.close(fig)
def axis(pos):
    ax=fig.add_axes(pos);ax.spines[:].set_visible(False);ax.tick_params(length=0,pad=6,colors=ink)
    ax.grid(axis='y',color=line);ax.set_axisbelow(True);return ax
def box(x,y,w,h,label,c):
    fig.add_artist(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=.003,rounding_size=.008',fc=c,ec='none',transform=fig.transFigure))
    fig.text(x+w/2,y+h/2,label,ha='center',va='center',fontsize=14,color='white',weight='bold')
with PdfPages('gc_scheduling.pdf') as pdf:
    page(1,'GCの効果とスケジューリングの効果を別々に測る','NVIDIA H100 PCIe   /   114 SM・L2 52.43 MB   /   4系列 × 64トークン   /   Softmax → 交差エントロピー損失')
    t(.055,.63,'実験 1　タスク配置を固定',17,orange,True)
    t(.055,.558,'通常のCUDAストリームとGCを比較し、',15)
    t(.055,.499,'L2ヒット率・DRAM読み出し量・時間を測る。',15)
    t(.055,.375,'実験 2　各手法が配置とSM数を選択',17,orange,True)
    t(.055,.304,'GCを共通にし、並列計算やキャッシュ管理の',15)
    t(.055,.245,'既存手法を移植して全タスクの完了時間を比べる。',15)
    t(.56,.63,'例　128＋64＋64 の提案配置',17,ink,True)
    t(.56,.54,'32 SM',14,muted,True);box(.65,.503,.285,.087,'128 トークン',orange)
    t(.56,.406,'82 SM',14,muted,True);box(.65,.369,.134,.087,'64 トークン',blue);box(.8,.369,.135,.087,'64 トークン',blue)
    t(.56,.275,'各枠は2カーネル。横方向は投入順を表す。',12,muted)
    done('design','配置の選択に使うのは依存関係、行数、入出力サイズ、GPUの静的な属性。事前の時間計測は不要。','入力分割は実験条件として固定。1〜5ストリーム。測定範囲は出力処理のカーネル群で、モデル全体とCPU探索を除く。')
    page(2,'一度に読み直すデータ量から、配置とSM配分を決める','各ストリームで同時に処理できる行数を推定し、同じ回に進む行の入出力サイズを足す。')
    t(.055,.638,'1　依存する処理をまとめる',16,orange,True)
    t(.075,.565,'Softmaxと損失計算を同じストリームに置く。',14)
    t(.055,.466,'2　処理回数と容量超過を見積もる',16,orange,True)
    t(.075,.392,'同時処理行数の上限 ＝ SM数 × 常駐ブロック数',14)
    t(.075,.326,'1行の入出力 ＝ 50,257語 × 4バイト × 2',14)
    t(.075,.26,'候補ごとに処理回数とL2超過のペナルティを足す。',14)
    t(.56,.638,'128＋64＋64 での推定値',16,ink,True)
    for k,(name,p) in enumerate([('CPA','cpa'),('HEFT','heft'),('提案法','proposed')]):
        v=float(data[job,p]['wave_peak'])/1e6;y=.536-.102*k
        t(.56,y,name,14,ink,True);box(.64,y-.015,.29*v/100,.062,f'{v:.1f} MB',orange if k==2 else blue)
    t(.56,.236,'L2容量は52.43 MB。棒は同時処理量の推定上限。',12,muted)
    done('policy','128行側を32 SMで64行ずつ処理し、別の82 SMでは64行の処理を2組続ける。各回の合計は128行。','版4・1,024スレッドで常駐上限は2ブロック／SM。実際の進行は非同期で、推定した回ごとの同期は行わない。')
    a,b=data[job,'off'],data[job,'proposed']
    page(3,'実験 1　同じ配置でGCを加えたときの変化','128＋64＋64   /   2ストリーム   /   投入順と依存関係を固定   /   GCありは32 SMと残余82 SMの組合せ')
    for j,(key,title,d) in enumerate([('l2','L2ヒット率（%）',2),('read_MB','DRAM読み出し量（MB）',2),('ms','実行時間（ms）',4)]):
        v=[float(r[key]) for r in (a,b)]
        ax=axis([.075+j*.315,.31,.24,.296]);ax.set_title(title,color=ink,weight='bold',pad=16,fontsize=15)
        bars=ax.bar(['GCなし','GCあり'],v,color=[blue,orange],width=.57)
        ax.set_ylim(0,max(v)*1.28);ax.bar_label(bars,labels=[f'{x:.{d}f}' for x in v],padding=3,color=ink,fontsize=14)
    done('effect',f"L2ヒット率は{float(b['l2'])-float(a['l2']):+.2f}ポイント、読み出し量は{100*(float(b['read_MB'])/float(a['read_MB'])-1):+.2f}%、実行時間は{float(a['saving_pct']):.2f}%短縮。",'時間は101回の中央値、Nsight Computeは別実行3回の中央値。実行の重なりや帯域利用も変わるため、L2単独の寄与率は未確定。')
    page(4,'実験 2　GCを使う手法同士で、実行時間を比べる','左は128＋64＋64の例。右は同じ公開入力で分割とカーネルを変えた18条件。比較手法はGC向けの移植版。')
    methods=['cpa','heft','lpt','bounded','proposed']
    labels=['CPA','HEFT','LPT','容量厳守','提案法']
    ax=axis([.083,.31,.414,.296]);vals=[float(data[job,p]['ms']) for p in methods]
    ax.set_title('実行時間（ms）',loc='left',color=ink,weight='bold',pad=14,fontsize=15)
    bars=ax.bar(labels,vals,color=[blue]*4+[orange],width=.67)
    ax.set_ylim(0,max(vals)*1.22);ax.bar_label(bars,labels=[f'{v:.4f}' for v in vals],padding=4,color=ink)
    for j,(label,p) in enumerate(zip(['比較対象']+labels,['']+methods)):
        if p=='proposed':continue
        r=agg.get(p);y=.618-.082*j
        t(.55,y,label,13,ink,True)
        for x,val in zip([.653,.722,.79,.86],['短縮','同一','延長','短縮率'] if not r else [r['shorter'],r['same'],r['longer'],f"{float(r['geometric_saving_pct']):.2f}%"]):
            t(x,y,val,13,orange if x>.85 and r else ink,True)
    done('comparison','容量厳守と同じ配置になった場合は同等と判定。容量の超過を許すことで、処理回数を減らせる場合がある。','短縮率は比較対象に対する時間比の幾何平均から算出。18条件は同一データの派生条件で、独立したアプリケーションではない。')
    job='llm401_1024'
    labels=['同じ配置・GCなし','容量厳守＋GC','提案法＋GC']
    a,b,c=[data[job,k] for k in ['off','bounded','proposed']]
    page(5,'同じ入力で、GCの効果と容量厳守法からの改善を確認','112＋64＋48＋32トークン  /  版4・1,024スレッド  /  容量厳守は2ストリーム、提案法は3ストリーム')
    for i,(name,row) in enumerate(zip(['条件']+labels,[None,a,b,c])):
        y=.61-i*.092;col=orange if i==3 else ink
        vals=[name,'SM配分','推定回数','L2ヒット率','DRAM読出し','時間'] if not row else [
            name, row['sm'] if i!=1 else '114を共有', row['rounds']+'回' if i!=1 else '–',
            f"{float(row['l2']):.2f}%", f"{float(row['read_MB']):.2f} MB", f"{float(row['ms']):.4f} ms"]
        for x,v in zip([.059,.276,.418,.543,.693,.839],vals):t(x,y,v,14,col,i in (0,3))
    t(.059,.218,'提案法は処理量が一時的にL2容量を超える案を許し、処理回数の見積もりを3回から2回に減らした。',14)
    done('joint_effect',f"実行時間の短縮率は、配置を固定してGCを加えると{float(a['saving_pct']):.2f}%、GCを使う容量厳守法と比べると{float(b['saving_pct']):.2f}%。",'時間は101回、カウンタは3回の中央値。比較の基準が違うため、2つの短縮率は加算できない。')
