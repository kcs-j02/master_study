"""Generate the two-page Japanese results sheet from the validated CSV files."""
from pathlib import Path
from policies import read
import typst
here=Path(__file__).resolve().parent
root=here.parents[2]
out=root/'results/gc_two_stage/rounds'
def load(name):
    return read(out/(name+'.csv'))
s={r['method']:r for r in load('summary') if r['group']=='all'}
c={(r['group'],r['base'],r['test']):r for r in load('contrasts')}
ci={(r['base'],r['test']):r for r in load('time_intervals')}
jobs={r['job']:r for r in load('rounds_vs_proposed')}
def fmt(v,suffix='',digits=2,sign=False):
    return (format(float(v),('+' if sign else '')+f'.{digits}f')+suffix).replace('-','−')
def pct(x):return fmt(x,'%')
def signed(x):return fmt(x,'%',sign=True) if float(x) else '0.00%'
def pp(x):return fmt(x,' pt',sign=True)
def mark(k,text):
    return '#text(fill: '+k+',weight:"bold")['+text+']'
def table(widths,header,rows,hi):
    def cell(x):return '['+x+']'
    return ('#table(columns: ('+widths+'), align:(left,'+'right,'*(len(header)-1)+'), '
        'stroke: none, inset:(x:6pt,y:5.5pt), fill:(x,y)=>if y==0 {navy} else if y in '+str(hi)+' {mint} else if calc.even(y) {pale} else {white},\n'
        +','.join(cell(mark('white',x)) for x in header)+',\n'
        +',\n'.join(','.join(cell(mark('green',x) if i in hi else x) for x in r) for i,r in enumerate(rows,1))+')\n')
def stat(method,label):
    r=s[method]
    return [label,fmt(r['serial_speedup'],'×',3),pct(r['avg_l2_pct']),fmt(r['avg_read_MB']),
            signed(r['time_saved_pct']),signed(r['oracle_gap_pct'])]
def contrast(group,layout='shared',ref='rounds'):
    return c[group,layout+'_'+ref,layout+'_proposed']
def effect(label,r):
    return [label,r['n'],pp(r['l2_change_pt']),signed(r['read_saved_pct']),signed(r['time_saved_pct']),
            ' / '.join(r[k] for k in ('faster','same_arm','slower'))]
p=contrast('all')
q=contrast('all','split')
rows=[stat('serial','逐次実行'),stat('hlf','HLFNET単体')]
rows.extend(stat('shared_'+k,v) for k,v in [('even','Even'),('smart','Smart Even'),('rounds','Rounds'),('proposed','提案'),('best','実測最短（参考）')])
rows2=[stat('split_'+k,v) for k,v in [('even','Even'),('smart','Smart Even'),('rounds','Rounds'),('proposed','提案幅を転用'),('best','実測最短（参考）')]]
head=['配分規則','逐次比','平均L2','読出量（MB）','時間短縮率','最短との差']
cols='1.6fr,0.8fr,0.85fr,1.1fr,1fr,1fr'
text='''#let navy=rgb("102f55")
#let green=rgb("006e66")
#let orange=rgb("a94413")
#let pale=rgb("f0f4f9")
#let mint=rgb("e1f3ed")
#set page(paper:"a4",margin:(x:39pt,y:47pt),
header:context [#text(9pt,weight:"bold",fill:green)[GPU SCHEDULING    /    課題1] #h(1fr) NVIDIA H100 PCIe   ·   114 SM #v(3pt) #line(length:100%,stroke:0.7pt+navy)],
footer:context [#line(length:100%,stroke:0.5pt+rgb("becbda")) #v(3pt) #text(size:8.5pt)[静的SM配分の評価　 /　 2026年12月14日] #h(1fr) #counter(page).display("1 / 1",both:true)])
#set text(font:"Noto Sans CJK JP",size:10pt,lang:"ja",fill:navy)
#set par(leading:0.6em,spacing:0.75em)
#let title(x)=text(size:20pt,weight:"bold",x)
#let sub(x)={v(5pt);text(size:12pt,weight:"bold",x)}
#let note(x)=text(size:9pt,fill:rgb("415872"),x)
#title[SMを共有すると配分規則の優劣が変わる]

HLFNETのタスク配置・投入順を固定し、63入力でSM数の選び方を比較した。各手法は実行時間やカウンタの事前計測を使わず、実行前に一つの配分を決めた。

#grid(columns:(1fr,1fr),gutter:10pt,
block(fill:mint,inset:11pt,width:100%)[*共有時の提案とRoundsの時間差* \\
#text(18pt,weight:"bold",fill:green)[@SH@ 短縮]　@SW@件短縮・@SL@件延長],
block(fill:rgb("fff0e4"),inset:11pt,width:100%)[*排他時の提案幅とRoundsの時間差* \\
#text(18pt,weight:"bold",fill:orange)[@SP@ 延長]　@PW@件短縮・@PL@件延長])

#sub[1　通常ストリームが全SMを使える場合]

通常ストリームは全114 SMを利用できる。残りのストリームは1つのGCで上限を共有する。Even、Smart Even、Roundsは排他分割で計算した補助側の幅を適用した。

@MAIN@
#sub[2　主側と補助側のSMを排他的に分ける場合]

2つのGCで主側と補助側のSMを分割した。補助側を56から64 SMに増やすと、主側は58から50 SMに減る。提案幅は共有向けに選んだ値をそのまま適用した。

@SPLIT@
#note[逐次比は逐次時間を各方式の時間で割った値。時間短縮率の基準はHLFNET単体。最短との差は、入力ごとに同じ構成で実測した最短時間に対する超過率を示す。時間比は幾何平均、L2と読出量は算術平均。L2は読み書きを含む検索セクタのヒット率、読出量はDRAMからの読み出し量。緑は提案幅を示す。]

#sub[配分の効果をどう解釈するか]

@BASE@　共有時に提案がRoundsと別の幅を選んだのは26件で、残る37件は同一の測定値を使用した。@TIE@

#block(fill:pale,inset:10pt,width:100%)[*web-BerkStanで優劣が逆転した例*  \\
@WEB@]

#note[追加検証　Roundsの同点判定を理想の半数（57 SM）から指定可能な56 SMに変え、同距離なら小さい幅を選ぶと、共有時の提案の短縮率は@SENS@となった。]

#pagebreak()
#title[どの入力でL2改善と時間短縮が両立したか]

共有構成でRoundsを基準に提案を比較した。各指標は正の値が改善を示す。短縮・同一・延長は全体時間の比較で、同一は両手法が同じSM数を選んだ件数。

@GROUP@
#note[各行は全63件から切り出した集計で、行間に重複がある。CTranslate2は3モデルの出力処理を各16分割した48件で、モデル全体の推論時間は含まない。]

#sub[配分が変わった入力の例（左がRounds、右が提案）]

@EXAMPLE@
@DETAIL@

#block(fill:pale,inset:10pt,width:100%)[*配分の変更方向で結果が分かれる* \\
@DIR@]

#sub[静的な配分規則]

- *Even*　114 SMに対し、8の倍数で均等に最も近い56 SMを補助側に割り当てる。
- *Smart Even*　各群の最大ブロック数を超える余剰SMを最小にし、同点なら均等に近づける。
- *Rounds*　主側と補助側の推定回数がどちらもEvenより増えない範囲で、両者の合計を最小にする。同点なら均等に近づける。
- *提案*　補助側とGPU全体で必要な回数の大きい方を段別に合計する。56 SMから64 SMに増やすのは、合計が減る場合に限る。

#note[原論文の独立アプリケーションを、依存グラフの主側と補助側の2群に置き換えた。グラフの深さと1 SMの常駐上限が等しいカーネルをまとめ、ブロック数を同時常駐可能数で割って切り上げた。原論文の追試と区別する。#link("https://doi.org/10.1109/HPCA.2012.6168946")[Adriaensら、HPCA 2012、§3.5]]

#sub[測定方法と限界]

#note[全63入力で逐次、GCなし、共有14幅、排他13幅を測定。各構成で出力を照合し、順序を入れ替えた51回のCUDAイベント時間の中央値を用いた。GC作成・破棄、計画、転送は含まない。選択幅と対照を含む417構成はNsight Computeのapp-rangeで各3回測定し、中央値を採用した。開発時と同じ入力を用いたため、未知の入力での改善幅は未検証。@CI@]
'''
groups=[effect(label,contrast(g)) for label,g in [('全条件','all'),('異なる配分','different'),('CTranslate2','ct2'),('CT2以外','non_ct2'),('Web・工学系','sparse')]]
ex=[]
for j,name in [('bag512','EmbeddingBag 512'),('wh_a','Whisper tiny.en'),('pipeline','NCC画像照合'),('BerkStan','web-BerkStan'),('gaussian','recursiveGaussian')]:
    r=jobs[j]
    ex.append([name,r['rounds_sm']+' → '+r['proposed_sm'],fmt(r['rounds_us'])+' → '+fmt(r['proposed_us']),
               pp(r['l2_change_pt']),signed(r['read_saved_pct']),signed(r['time_saved_pct'])])
rng=ci['shared_rounds','shared_proposed']
v=s['shared_proposed']
web={x['method']:float(x['us'])/1000 for x in load('by_input') if x['job']=='BerkStan'}
shr,shp,spr,spp=[web[k] for k in ('shared_rounds','shared_proposed','split_rounds','split_proposed')]
down,up,low=[contrast(k) for k in ('rounds64','proposed64','rounds_lt56')]
tokens=dict(
 WEB=f'補助側を56から64 SMに増やすと、共有時は{shr:.3f} msから{shp:.3f} msに短縮し、排他時は{spr:.3f} msから{spp:.3f} msに延びた。排他時は主側の推定回数が2,956回から3,431回に増える。共有時は主側のSM上限が114のまま保たれる。',
 SENS=pct(next(x for x in load('ties') if x['layout']=='shared' and x['target']=='56')['time_saved_pct']),
 DIR=f"64から56 SMに抑えた11件は全て短縮し、L2は平均{pp(down['l2_change_pt'])}、DRAM読み出しは{pct(down['read_saved_pct'])}減った。56から64 SMに増やした10件では8件が短縮したが、平均L2は{pp(up['l2_change_pt'])}。24または48から56 SMに増やした5件は全て延長した。",
 SH=pct(p['time_saved_pct']),SP=pct(-float(q['time_saved_pct'])),SW=p['faster'],SL=p['slower'],PW=q['faster'],PL=q['slower'],
 MAIN=table(cols,head,rows,(6,)),SPLIT=table(cols,head,rows2,(4,)),
 GROUP=table('1.3fr,0.6fr,0.9fr,1fr,1fr,1.55fr',['入力','件数','L2差','読出削減','時間短縮','短縮 / 同一 / 延長'],groups,(1,)),
 EXAMPLE=table('1.48fr,0.8fr,1.6fr,0.9fr,0.9fr,0.9fr',['対象','補助SM','時間（µs）','L2差','読出削減','時間短縮'],ex,()),
 BASE=f"共有時にHLFNET単体から提案へ切り替えると、L2は{pp(v['l2_change_pt'])}、DRAM読み出しは{pct(v['read_saved_pct'])}減り、時間は{pct(v['time_saved_pct'])}短縮した。",
 TIE=f"Roundsの候補も48・56・64 SMに限定すると、共有時の提案の時間短縮率は{pct(contrast('all',ref='rounds_local')['time_saved_pct'])}だった。",
 DETAIL=f"全63件のうち、L2上昇・DRAM読み出し減少・時間短縮がそろったのは{p['triple']}件。NCC画像照合ではL2が低下しても時間が短くなった。時間差のうちL2改善に由来する割合はこの測定からは分からない。",
 CI=f"入力を固定し試行を復元抽出した共有時の対Rounds短縮率の95%区間は{pct(rng['low'])}〜{pct(rng['high'])}。")
for key,value in tokens.items():text=text.replace('@'+key+'@',str(value))
assert '@' not in text
pdf=root/'paper/gc_rounds_comparison.pdf'
pdf.write_bytes(typst.compile(text.encode()))

# Provide a browser and VS Code fallback for Remote-SSH PDF webviews.
import base64
import pymupdf
with pymupdf.open(pdf) as document:
    html=['''<!doctype html><html lang="ja"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>静的SM配分の比較実験｜H100</title>
<style>
body{margin:0;background:#e4eaf0;color:#102f55;font:16px sans-serif}
nav{display:flex;gap:1.25rem;justify-content:center;padding:1rem}
a{color:#005962}img{display:block;width:min(100%,920px);margin:0 auto 20px;background:white}
@media print{nav{display:none}img{width:100%;margin:0;break-after:page}@page{size:A4;margin:0}}
</style><nav><a href="#p1">1　配分規則の比較</a><a href="#p2">2　入力別の結果</a></nav>''']
    for i,page in enumerate(document,1):
        img=page.get_pixmap(matrix=pymupdf.Matrix(2.5,2.5)).tobytes('png')
        pdf.with_name(f'{pdf.stem}_p{i}.png').write_bytes(img)
        data=base64.b64encode(img).decode()
        html.append(f'<img id="p{i}" alt="静的SM配分の評価 {i}ページ" src="data:image/png;base64,{data}">')
    pdf.with_suffix('.html').write_text('\n'.join(html+['</html>']),encoding='utf-8')
