from csv import DictReader
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
import numpy as np
mpl.rcParams.update({'font.family':'Noto Sans CJK JP','font.size':12,'axes.unicode_minus':False,'pdf.fonttype':42})
navy,blue,orange,muted='#153550','#507797','#cf590f','#456079'
def read(name):
    with open(name) as f:return list(DictReader(f))
results={r['job']:r for r in read('comparison.csv')}
def page(num,title,sub):
    fig=plt.figure(figsize=(14.4,8.1),facecolor='white')
    def t(x,y,s,**kw):fig.text(x,y,s,**kw)
    t(.055,.924,'GPU  /  Green Contexts     •     llm.c   GPT-2  出力層',color=orange,weight='bold',fontsize=13)
    t(.90,.924,f'{num:02d}  /  02',color=muted)
    t(.055,.817,title,fontsize=25,color=navy,weight='bold')
    t(.055,.751,sub,fontsize=14,color=muted)
    return fig
def style(ax):
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0,colors=navy,pad=7)
    ax.grid(axis='y',color='#dde6ee')
    ax.set_axisbelow(True)
def foot(fig,top,bottom):
    fig.text(.055,.139,top,color=navy,fontsize=15,weight='bold')
    fig.text(.055,.068,bottom,color=muted,fontsize=12)
with PdfPages('gc_llm.pdf') as pdf:
    r=results['llm192_1024']
    delta=float(r['l2_on'])-float(r['l2_off'])
    rate=float(r['saving_pct'])
    fig=page(1,f'GCによるL2ヒット率の変化は{delta:+.1f}ポイント、時間短縮率は{rate:.1f}%',
        'Softmax → 交差エントロピー損失  /  192・64トークンの2系統  /  各系統の配置・投入順を固定  /  GCで58・56 SMに分割')
    g=fig.add_gridspec(1,3,left=.07,right=.96,bottom=.31,top=.61,wspace=.34)
    for i,(title,keys,dec,lim) in enumerate([
            ('L2ヒット率（%）',['l2_off','l2_on'],2,100),
            ('DRAM読み出し量（MB）',['read_off_MB','read_on_MB'],1,215),
            ('実行時間（ms）',['off_ms','on_ms'],4,.30)]):
        ax=fig.add_subplot(g[0,i]);style(ax)
        a,b=[float(r[k]) for k in keys]
        delta=f'+{b-a:.1f} pt' if i==0 else f'{100*(b/a-1):+.1f}%'
        ax.set_title(title,loc='left',pad=13,color=navy,weight='bold',fontsize=14)
        ax.set_title(delta,loc='right',pad=13,color=orange,weight='bold',fontsize=14)
        ax.set_ylim(0,lim)
        bars=ax.bar(['GCなし','GCあり'],[a,b],width=.58,color=[blue,orange])
        ax.bar_label(bars,labels=[f'{v:.{dec}f}' for v in [a,b]],padding=4,fontsize=14,color=navy)
    foot(fig,f"101組中{r['wins']}組でGCありが高速。同じ入力分割での逐次実行は{float(r['serial_ms']):.4f} ms。" ,'H100 PCIe   /   llm.c 版4・1,024スレッド   /   CUDAイベント101回、Nsight Compute 3回の中央値   /   GPT-2全体の時間は含まない')
    pdf.savefig(fig);fig.savefig('comparison.png',dpi=145);plt.close(fig)
    fig=page(2,'入力の分け方とカーネルの実装で、GCの効果は変わる',
        '同じ256トークンを使用  /  1ブロック1,024スレッド  /  実行時間は短いほど良い')
    g=fig.add_gridspec(1,2,left=.083,right=.96,bottom=.31,top=.60,wspace=.26)
    for i,(title,keys,labels) in enumerate([
        ('入力の分け方と実行時間（ms）',['llm128_1024','llm192_1024','llm255_1024','opt192_1024'],['128＋128','192＋64','255＋1 ※','192＋64\n最適化版']),
        ('192トークン側のSM数と実行時間（ms）',None,None)]):
        ax=fig.add_subplot(g[0,i]);style(ax)
        ax.set_title(title,loc='left',pad=29,color=navy,weight='bold',fontsize=14)
        if keys:
            x=np.arange(len(keys))
            for j,key in enumerate(['off_ms','on_ms']):
                ax.bar(x+(j-.5)*.34,[float(results[k][key]) for k in keys],width=.34,
                       color=[blue,orange][j],label=['GCなし','GCあり'][j])
            ax.set_xticks(x,labels)
            ax.set_ylim(0,.32)
        else:
            data={r['policy']:float(r['median_ms']) for r in read('sweep.csv') if r['job']=='llm192_1024'}
            x=[24,40,58,72,88,104]
            ax.axhline(data['shared2'],color=blue,ls='--',label='GCなし')
            y=[data['sm'+str(k)] for k in x]
            ax.plot(x,y,color=orange,lw=2.5,marker='o',label='GCあり')
            ax.set_xticks(x)
            ax.annotate(f'{y[2]:.4f}',(58,y[2]),xytext=(0,-22),textcoords='offset points',ha='center',color=orange,weight='bold')
            ax.set_ylim(.15,.36)
            l2={r['policy']:float(r['l2_pct']) for r in read('sweep.csv') if r['job']=='llm192_1024' and r['policy'].startswith('sm')}
            for k in [24,58,88]:
                ax.annotate(f'L2 {l2["sm"+str(k)]:.1f}%',(k,data['sm'+str(k)]),xytext=((-19,16) if k==88 else (5,11)),textcoords='offset points',ha='center',fontsize=10,color=navy)
        ax.legend(ncol=2,bbox_to_anchor=(0,1.01),loc='lower left',frameon=False,borderaxespad=0,fontsize=11)
    fastest=min(x,key=lambda k:data['sm'+str(k)])
    foot(fig,f'3系列＋1系列の版4では、6配分のうち{fastest}＋{114-fastest} SMが最短。L2の数値はヒット率（各配分1回測定）。','※ 255＋1は負荷の偏りを検証するための分割。右図は別試行で測定し、残りのSMを64トークン側に割り当てた。')
    pdf.savefig(fig);fig.savefig('conditions.png',dpi=145);plt.close(fig)
