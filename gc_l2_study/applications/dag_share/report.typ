#let data = json(bytes(sys.inputs.tables))
#let ink = rgb("#142f46")
#let blue = rgb("#466f8d")
#let sea = rgb("#006966")
#let orange = rgb("#ae440d")
#let pale = rgb("#fff0df")
#let grey = rgb("#465e72")
#let wash = rgb("#f1f6f8")
#set document(title: "依存グラフの並列度に基づくSM配分", description: "H100 PCIe上の公開CUDAカーネルで、GC自体の効果とスケジューリング手法の差を分析する。")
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
  #text(size:8.4pt,fill:grey)[Green Contexts　 /　 依存グラフの並列度とSM配分] #h(1fr)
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
#let bar(label,v,denom,hot:false) = grid(columns:(100pt,1fr,68pt),gutter:8pt,align:(left+horizon,left+horizon,right+horizon),
 text(size:10pt,weight:"bold",fill:if hot{orange}else{ink},label),
 block(height:16pt,width:100%,fill:wash)[#block(height:16pt,width:(float(v)/denom)*100%,fill:if hot{orange}else{blue})],
 text(size:10pt,weight:"bold",fill:if hot{orange}else{ink})[#v µs])
#let stripe(items,denom)=block(inset:(x:4pt,y:4pt),width:100%)[
 #for (i,row) in items.enumerate(){bar(row.first(),row.last(),denom,hot:i==items.len() - 1);if i < items.len() - 1{v(6pt)}}
]
#let linktext(url,name) = link(url,text(fill:sea,weight:"bold",name))
#part("01","提案　／　既存スケジューラにSM配分を追加")
#heading(level:1)[同時に動く処理列の本数からSM数を決める]
既存スケジューラが決めたタスクの配置と順序を保ち、補助ストリームの同時実行量をGreen Context（GC）で抑える。入力はタスクの依存関係、GPUのSM数、GCの指定単位の3つ。処理する行数、起動ブロック数、常駐可能ブロック数、事前計測値を配分に使わない。
#call[H100 PCIeでの規則][
114 SMを8 SMずつの14組として数える。通常のstream 0を含む全ストリームで14組を均等に分け、余った組を番号の小さい補助側から順に足す。実際に上限を設定するのはstream 1以降。処理の途中でGCを解放しない。]
#cap[表1　依存グラフの各段で最も多いタスク数を使う。上限は5本]
#tab((1fr,1.45fr,1.55fr,1.1fr),("並列数","通常側の利用範囲","各GCに指定するSM数","GC合計"),(("2本","全114 SM","56","56"),("3本","全114 SM","40 / 40","80"),("4本","全114 SM","32 / 32 / 24","88"),("5本","全114 SM","24 / 24 / 24 / 24","96")),highlight:(1,),sz:10pt)
#note[通常側には独占するSMを予約していない。GC同士の範囲は重ならず、通常側はGCのSMでも実行できる。端数の2 SMはGCの指定に含めない。]
#sub[狙いと限界]
同時に大量のデータを読み始めると、再読込の前にL2からデータが追い出される可能性がある。補助側が同時に使うSMを制限し、再読込を減らせるかを検証した。
#v(4pt)
今回の処理列は、どれも確率変換と採点の2段だけで構成される。依存関係だけでは処理量の違いが分からない。例えば192行＋64行と64行＋192行には、同じ56 SMを2番目の処理に割り当てる。
#note[既存スケジューラが同じ処理列の親子を同じストリームに置けるケースを対象にした。ストリーム間で依存辺をまたぐグラフへの適用は未検証。]

#call[従来の行数ベースの方式との比較][
同じCT2の48条件で、GCなし比のGPU時間短縮率は前回の8.89%から今回の2.61%に低下した。別の測定であり、両方式を同じ試行で直接比較した値ではない。]
#part("02","性能　／　CTranslate2 の出力処理")
#heading(level:1)[2本と3本のときに平均時間が短縮した]
#call[GCなしの既存スケジューラに対する90条件の結果][
平均L2ヒット率は #data.before から #data.after へ上昇。DRAM読み出し量は14.92%減り、GPU時間は2.60%短縮した。90条件中67条件でL2と時間が両方改善し、そのうち48条件ではDRAM読み出し量も減った。]
#cap[表2　並列数別のGCなしに対する改善幅。時間短縮が負なら低速化]
#tab((.9fr,.7fr,1fr,1.03fr,1.04fr,.95fr,1.03fr),("並列数","条件数","L2差 (pt)","読出減","時間短縮","短縮件数","3指標改善"),data.width,highlight:(5,),negative:true,sz:9.3pt,dy:9pt)
#note[各列は条件ごとに比較。L2差は算術平均、時間と読み出し量の削減率は比の幾何平均から求めた。全体は2本の条件が多く、各並列数を同じ重みで平均した結果とは異なる。]
#cap[図1　Whisperの128行＋128行、全処理の完了までの時間]
#stripe(data.bars,160)
#sub[4本・5本ではなぜ慎重に見るのか]
どちらもL2ヒット率は上がったが、DRAM読み出し量の減少は2%未満だった。SMを制限したときの処理の遅れを補えなかった可能性がある。カウンタは全処理をまとめた値で、個々の処理の待ち時間や原因は特定していない。
#note[ここまでのGPU時間は、GCとストリームを用意して再利用する場合。作成と破棄を含む比較は4ページに示す。]

#call[作成と破棄を含めた場合][
CT2の90条件で、1回だけ実行するとGCなしより16.16%遅かった。同じ形状で100回再利用すると1回あたり2.47%短縮した。]
#part("03","対照実験　／　処理の並び順を変える")
#heading(level:1)[担当を変える案は、順番によって遅くなった]
同じSM数で、最初の処理を通常ストリームに置く案と、最後の処理を通常ストリームに置く案を比べた。前者を採用した。入力ごとに速い方を選ぶ処理は行わない。
#cap[表3　通常ストリームの担当と順序の影響　／　GCなし比]
#tab((1.45fr,.72fr,1fr,1.03fr,1fr,1.1fr),("通常側の担当","条件数","L2差 (pt)","読出減","時間短縮","3指標改善"),data.order,highlight:(1,3,5),sz:9.5pt,dy:9pt)
#note[元の16分割は行数の多い順。逆順は均等な2分割・4分割の重複を外した14分割。各モデルの同じ256行を分け直した。両順序で共通の14分割に限った計84条件でも、採用案の短縮率は #data.matched だった。]
#cap[表4　Whisperの例。行数の順序と、GCなしから採用案への変化]
#tab((1fr,1.45fr,1.6fr,1.65fr,1fr),("行数","L2 (%)","読出 (MB)","時間 (µs)","短縮率"),data.examples,sz:9.1pt,negative:true)
#sub[依存関係が同じでも、処理量は異なる]
224行＋32行では短い側に上限を設けるため、L2改善は小さく、時間が伸びた。逆順では224行を担当するGCに上限がかかり、読み出し量が大きく減った。タスクの順序による差は残る。
#note[両案の時間を確認してから通常実行に使う方式を決定した。同じ90条件での比較であり、未知のデータに対する性能保証はない。]

#part("04","範囲と費用　／　公開カーネルと実行条件")
#heading(level:1)[GCの再利用とカーネル実装が結果を左右する]
#cap[表5　実装別のGCなし比。先頭3行はCTranslate2（CT2）]
#tab((1.47fr,.74fr,.97fr,1.05fr,.93fr,1.1fr,1.12fr),("実装・モデル","条件数","L2差 (pt)","読出減","短縮件数","3指標改善","時間短縮"),data.settings,sz:9pt,negative:true)
#note[MarianはOPUS-MTの512または1,024スレッド設定。GGML小はSmolLM2、大はQwen2.5。CT2以外は従来の8分割だけを測った。全7設定に共通する8分割の計56条件では、GPU時間は1.32%伸びた。]
#cap[表6　CT2の90条件で作成・破棄を含めた1回あたりのホスト時間]
#tab((1.1fr,1.15fr,1.15fr,1.2fr),("実行回数","GCなし (µs)","採用案 (µs)","短縮率"),data.host,sz:10pt,negative:true)
#note[各試行でストリームと必要なGCを作成し、指定回数の実行後にまとめて破棄。1回実行は21試行、100回実行は7試行の中央値をとり、90条件の幾何平均を示した。入力準備と計画決定は除く。]
#sub[測定方法]
公開モデルの出力に対し、確率変換と正解トークンの採点を実行した。モデル推論全体は含まない。全122条件の3方式で分割前の出力と一致した。GPU時間は10回の準備実行後に順序を変えて101回測定し、共通開始から最終完了までの中央値を用いた。
#v(4pt)
Nsight Computeで同じ処理区間を別に3回測定した。L2ヒット率はヒットしたセクタ数をヒットとミスの合計で割った率。率とDRAM読み出し量は各3回の中央値を使用した。
#note[実装、計画、測定記録は gc_l2_study/applications/dag_share/ に収録。公開入力の出典とカーネルの版は applications/README.md に記載。]
