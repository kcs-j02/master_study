#let data = json(bytes(sys.inputs.tables))
#let ink = rgb("#142f46")
#let blue = rgb("#466f8d")
#let sea = rgb("#006966")
#let orange = rgb("#ae440d")
#let pale = rgb("#fff0df")
#let grey = rgb("#465e72")
#let wash = rgb("#f1f6f8")
#set document(title: "L2ヒット率の上昇と低速化の切り分け", description: "H100 PCIe上の公開CUDAカーネルで、GC自体の効果とスケジューリング手法の差を分析する。")
#set text(font: ("Noto Sans CJK JP", "DejaVu Sans"),lang:"ja",size:12.3pt,fill:ink)
#set par(leading:.88em,spacing:.83em,justify:false)
#set page(paper:"a4",margin:(x:18mm,top:23mm,bottom:21mm),
 header:context [
  #set text(size:8.3pt,fill:grey)
  #text(weight:"bold",fill:sea)[単一GPUの静的スケジューリング] #h(6pt) / #h(6pt) 追加実験 #h(1fr) H100 PCIe #h(5pt) ・ #h(5pt) 公開CUDAカーネル
  #v(3pt)
  #line(length:100%,stroke:0.65pt+rgb("#bed0db"))
 ], footer:context [
  #line(length:100%,stroke:0.6pt+rgb("#bed0db"))
  #v(3pt)
  #text(size:8.4pt,fill:grey)[Green Contexts　 /　 L2ヒット率と完了時間] #h(1fr)
  #text(size:9pt,weight:"bold")[#(if counter(page).get().first() < 10 {"0"} else {""})#counter(page).display("1")　/　#counter(page).final().first()]
 ])
#let rule = line
#let border = rgb("#d4e1e9")
#let bold(body,c:ink) = text(weight:"bold",fill:c,body)
#let note(body) = block(width:100%,above:9pt,below:9pt)[#set text(size:9.8pt,fill:grey);#set par(leading:.67em);#body]
#let part(code,name) = {
  if code != "01" {pagebreak()}
  text(fill:sea,size:10pt,weight:"bold",tracking:.45pt)[#code　 /　#name]
  v(12pt)
}
#show heading.where(level:1): it => block(above:0pt,below:16pt)[#set par(leading:.49em);#text(size:20pt,weight:"bold",fill:ink,it.body)]
#let sub(body) = block(above:19pt,below:10pt)[#text(size:14pt,weight:"bold",fill:sea,body)]
#let call(title,body) = block(width:100%,fill:wash,inset:(x:12pt,y:10pt),stroke:(left:2.4pt+sea),above:14pt,below:9pt)[
 #set par(leading:.72em,spacing:5pt)
 #bold(title,c:sea) #parbreak() #body
]
#let cap(s) = block(above:14pt,below:10pt)[#text(size:10.7pt,fill:ink,weight:"bold",s)]
#let tab(cols,headers,rows,aligns:auto,highlight:(),sz:9.7pt,dy:7pt,dx:4pt,negative:false) = {
 set text(size:sz)
 set par(leading:.58em)
 let n=cols.len()
 let pos=if aligns==auto { (left,) + (right,)*(n - 1) } else {aligns}
 table(columns:cols,align:pos.map(a=>a+horizon),inset:(x:dx,y:dy),stroke:(rest:none,bottom:.48pt+border),
 fill:(x,y)=>if y==0 {ink} else if highlight.contains(y){pale} else if calc.even(y){wash} else {white},
 ..headers.map(a=>text(fill:white,weight:"bold",a)),
 ..rows.enumerate().map(((i,r))=>r.enumerate().map(((j,a))=>{
  if negative and j==n - 1 and str(a).starts-with("−"){text(fill:rgb("#9a2f31"),weight:"bold",a)}
  else if highlight.contains(i+1){bold(a,c:orange)} else {a}
 })).flatten())
}
#part("01","結論　／　H100 PCIeでの追加測定")
#heading(level:1)[L2ヒット率が上がっても遅くなる理由]
#call[4・5本のストリームでは、固定分割が完了を遅らせた][
CTranslate2（CT2）の18条件で、担当・投入順・補助側の合計SM数を同じにして比較した。補助ごとにGCを分けると、1個のGCで共有する場合よりL2ヒット率は6.14ポイント上がったが、18条件すべてで遅くなり、GPU時間は平均6.77%伸びた。]
#cap[表1　各方式から提案方式の個別GCへ変更したときの差]
#tab((1.6fr,.97fr,1.1fr,1fr,.93fr),("比較元","L2差 (pt)","DRAM読出","GPU時間","低速化"),data.groups,highlight:(4,),dy:8pt)
#note[正は増加、負は減少。共有・半分は元の担当で56 SMを共有する。新配置・56共有は通常側の担当だけを提案方式に合わせる。同数共有はさらに補助側の合計SM数も提案方式と一致させた。GCなしは元の担当で全て通常ストリーム。]
#sub[ヒット率はヒット数とミス数の両方で変わる]
同数共有から個別GCに替えると、L2のヒットセクタ数は28.45%増えた一方、ミスセクタ数の減少は3.05%だった。L1で処理できず、L2でヒットする読み出しが増えると、DRAM読み出しがほぼ同じでもL2ヒット率は上がる。
#cap[表2　前回L2上昇と低速化が重なった条件を選んで再測定]
#tab((1.65fr,1.1fr,1.35fr,1.22fr),("比較元","前回該当","両方を再現","再び低速化"),data.counts,dy:6.5pt)
#note[比較元ごとに前回の112条件から抽出。新配置GCなしは提案方式と同じ担当でGCを外した対照。旧方式は元の担当でL2予算に従い補助ごとにSMを割り当てる。比較間で同じ入力が重なるため件数は合算しない。]

#part("02","実例　／　Whisper tiny.en・64行ずつ4分割")
#heading(level:1)[L1で済んでいた読み出しがL2に移った]
通常ストリームに64行、残りの3本に各64行を置く。補助3本で56 SMを共有する方式と、同じ合計を24・16・16 SMの3個のGCに固定する方式を比較した。入力・カーネル・通常側の担当・投入順は共通。
#let example(rows)=tab((1.14fr,.93fr,.95fr,.95fr,1.03fr,1.03fr),("方式","L2率","ヒット M","ミス M","読出 MB","時間 µs"),rows,highlight:(2,),sz:9.7pt,dy:7.5pt)
#cap[表3　L2全体のヒットとミス　／　Mは百万セクタ]
#example(data.ex)
#cap[図1　同じ読み出しをキャッシュ階層別に調べた結果]
#let linebar(name,h,m)=block(width:100%,above:7pt,below:9pt)[
  #grid(columns:(83pt,1fr),align:(left+horizon,left+horizon),text(size:10pt,name),
    grid(columns:(h*1fr,m*1fr),
      block(width:100%,height:21pt,fill:sea)[#align(center+horizon)[#text(size:10pt,fill:white,weight:"bold",str(h))]],
      block(width:100%,height:21pt,fill:blue)[#align(center+horizon)[#text(size:10pt,fill:white,weight:"bold",str(m))]]))
]
#note[緑がL1ヒット、青がL1ミス。単位は百万セクタ。両方式ともグローバル読み出しは計4.979百万セクタ。]
#linebar("56 SM共有",1.510,3.469)
#linebar("個別GC",0.742,4.237)
#tab((1.04fr,1fr,1.1fr,1.16fr,1.2fr),("方式","L1率","L2読出率","読出ヒット M","読出ミス M"),data.path,highlight:(2,),dy:6pt)
#note[図1と直下の表は別計測。L1はグローバルロード、L2はTEX由来の読み出しに限定した。表3は書き込みなどを含む全L2参照。カウンタは個別の要求を追跡したものではない。]
#call[読み出しミスはほぼ不変][
L1のヒットが約77万セクタ減り、L2の読み出しヒットは約77万セクタ増えた。L2の読み出しミスは両方とも約166万。入力256行 × 51,864要素 × 4バイトは53.11 MBで、表3のDRAM読み出しは両方式ともほぼ入力1回分である。]

#part("03","時間の内訳　／　同じ入力、同じSM総数")
#heading(level:1)[先に始まっても、最後の処理が長引く]
#cap[表4　Whisperの64行×4本　／　開始から各ストリーム完了までのµs]
#tab((1.3fr,1fr,1fr,1fr,1fr,1fr),("方式","通常","補助1","補助2","補助3","全体"),data.dur,highlight:(2,))
#note[全体は試行ごとの最終完了時刻の中央値。各列は別々に中央値を取るため、最も遅い列の値と全体が異なる場合がある。]
#cap[図2　Nsight Systemsで見た4番目の確率変換　／　µs]
#let timeline(label,start,stop,col)=block(above:8pt,below:8pt,width:100%)[
  #grid(columns:(78pt,1fr),gutter:8pt,align:(left+horizon,left+horizon),text(size:10pt,label),
     block(width:100%,height:22pt,fill:wash)[#h((start/140)*100%)#block(height:22pt,width:((stop - start)/140)*100%,fill:col)[#align(center+horizon)[#text(size:9.8pt,fill:white,weight:"bold")[#start → #stop]]]])
]
#timeline("56 SM共有",56.83,126.30,blue)
#timeline("個別GC",12.80,130.62,orange)
#note[最初の確率変換開始を0とし、別プロセス21回の開始・終了時刻の中央値を描いた。図の横軸は0〜140 µs。表4のCUDAイベント測定と別計測。]
個別GCでは4番目の確率変換が約44 µs早く始まったが、16 SMに制限され、終了は約4 µs遅れた。共有で使えた補助側のSMを個別に固定すると、他の補助が先に終わっても、そのSMを残りの補助に融通できない。
#cap[表5　同じ入力を処理する間のSMの状態]
#tab((1.15fr,1.15fr,1.68fr,1.55fr),("方式","実行命令 M","稼働SM当たりwarp","長い依存待ち / 命令"),data.sm,highlight:(2,),sz:9.3pt)
#note[実行命令は百万warp命令。稼働SM当たりwarpはアクティブなwarpの累積数を稼働SMサイクルで割った値。長い依存待ちはLong Scoreboardの累積warpサイクルを実行warp命令数で割った値で、実時間ではない。]
#call[5分割でも最後の担当が変わる][Whisperの96・64・48・32・16行で、補助4を8 SMから16 SMに増やすと同ストリームの完了は133.4から96.5 µsに早まった。次は補助2が遅く、全体の短縮は約3 µsにとどまった。]

#part("04","切り分け　／　CT2の4・5本全18条件")
#heading(level:1)[L1の影響と、固定分割の影響を分ける]
#cap[表6　読み出し経路ごとの平均セクタ数　／　単位は百万]
#tab((1.18fr,.87fr,.96fr,.91fr,.95fr,.9fr,.96fr),("方式","要求","L1ヒット","L1ミス","L2ヒット","L2ミス","読出 MB"),data.cache,highlight:(3,),sz:9pt,dx:2pt)
#note[各列は条件別中央値の算術平均。要求はL1のグローバルロード、L2はTEX由来の読み出し。経路や要求のまとめ方が違うためL1ミス数とL2の参照数には差がある。表1のL2全体の測定とは別に取得した。]
同数共有から個別分割に替えると、18条件すべてでL1のヒット率が下がり、L2の読み出しヒット数が増えた。1行を1ブロックで処理するCT2は、行最大値・指数和・正規化で同じ行を再び読む。限られたSMに複数行が集中すると、再読までにL1に残りにくくなるという説明と整合する。
#cap[表7　検証用ビルドでL1を経由しない読み出しに変更　／　CT2全18条件]
#tab((1.27fr,1.02fr,1.05fr,1.08fr,1.08fr),("方式","通常 L1率","変更 L1率","通常 µs","変更 µs"),data.cg,highlight:(3,),dy:7pt)
#note[ptxas の -flcm=cg を使用。全計画・入力・最大常駐ブロック数を通常版と照合し、L1のグローバルロードのヒット数を再計測した。実行時間は条件別中央値の幾何平均。]
#call[低速化はL1ヒット率の差だけでは説明できない][
全方式のL1ヒット率を0%にしても、同数共有に対して個別分割が5.94%遅かった。通常版での差は6.77%。両ビルドでは読み出し経路自体が変わるので、この差をそのままL1の寄与率とはみなせない。]
#cap[表8　高速化した対照例　／　Whisperの224行＋32行]
#example(data.g)
#note[この分割では補助は1本。56 SMの対象を32行から224行へ移すと、L2ミスが約半分になり、時間も短縮した。]

#part("05","適用範囲　／　CT2以外と測定方法")
#heading(level:1)[GCなしより遅い場合にも同じ理由が当てはまるか]
#cap[表9　元の配置のGCなし → 提案方式　／　今回の再測定]
#tab((1.33fr,1.25fr,1.4fr,1.44fr),("設定と分割","L2率 (%)","DRAM読出 MB","GPU時間 µs"),data.other,sz:9.3pt,dy:7pt)
#note[MarianはOPUS-MT、512は標準、1024は変更版。GGML小はSmolLM2、大はQwen2.5。Oは80/64/48/40/24行、Fは64行ずつ4本、Bは192/64行、Kは200/56行。]
#sub[MarianとQwenは遅くなる箇所が違う]
Marian 1024の分割Fでは、Nsight Systems上で最後の確率変換の終了が244.51から273.06 µsに遅れた。変換終了後から採点完了までは3.33と3.58 µsで、時間差の大部分は確率変換中に発生した。
#v(4pt)
Qwenの分割Kでは、56行側の開始が4.61から449.28 µsに遅れ、終了も660.13から697.48 µsへ遅れた。この例ではL1のグローバルロードのヒット率は両方0%で、CT2のL1低下という説明は当てはまらない。
#sub[測定と判定]
前回の4つの比較でL2上昇・時間増加が重なった条件の和集合52件に、CT2の4・5本の全分割と高速化の対照を含めた計54条件を測定。全出力を未分割の結果と照合した。GPU時間は10回準備後に順序を入れ替え101回測り、全ストリームの最終イベントまでの中央値を採用した。
#v(4pt)
Nsight Computeのapp-rangeで各3回を別計測。L2ヒット率はヒットセクタ数をヒットとミスの合計で割った値。L2差は算術平均、相対変化は条件別の比の幾何平均から1を引いた百分率。測定対象はモデル出力の確率変換と採点で、GC作成・破棄や推論全体は含まない。
#note[微小差も符号で数えた。診断対象は前回の結果から選んでおり、他の入力で低速化する頻度を示すものではない。]

#part("06","配置と合計SM数をそろえた比較　／　CT2全18条件")
#heading(level:1)[18条件で個別分割と共有を比較する]
#cap[表10　処理完了までのGPU時間（µs）と同数共有からの増加率]
#tab((.66fr,1.66fr,.66fr,.97fr,.96fr,.98fr,.91fr,.95fr),("条件","行分割","計SM","半分","担当変更","同数共有","個別","増加率"),data.compare,highlight:(3,9,15),sz:8.9pt,dx:2pt,dy:6.1pt)
#note[wh はWhisper、tm はOPUS-MT、tl はSmolLM2。橙は64行ずつの均等分割。計SMは提案方式が補助側に割り当てた合計。通常ストリームは114 SMを利用でき、補助と使用範囲が重なる。]
#sub[表の読み方]
「半分」は元の担当で56 SMを共有。「担当変更」は提案方式と同じ担当で56 SMを共有。「同数共有」はそのまま補助側の合計SM数も合わせる。「個別」はその合計を補助ごとのGCに固定した提案方式。最後の2列の時間を比べると、担当と合計SM数の差を除いて個別分割の影響を調べられる。
#note[測定コード、各ストリームの時刻、カウンタ、生データは gc_l2_study/applications/wave_diagnosis/ に格納。]
