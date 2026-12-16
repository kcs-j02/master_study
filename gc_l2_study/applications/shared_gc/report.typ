#let data = json(bytes(sys.inputs.tables))
#let ink = rgb("#142f46")
#let blue = rgb("#466f8d")
#let sea = rgb("#006966")
#let orange = rgb("#ae440d")
#let pale = rgb("#fff0df")
#let grey = rgb("#465e72")
#let wash = rgb("#f1f6f8")
#set document(title: "補助ストリームで1つのGreen Contextを共有する", description: "H100 PCIe上の公開CUDAカーネルで、GC自体の効果とスケジューリング手法の差を分析する。")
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
  #text(size:8.4pt,fill:grey)[Green Contexts　 /　 補助ストリームによるSMの共有] #h(1fr)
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
#part("01","選択した方式　／　CTranslate2の検証結果")
#heading(level:1)[補助ストリーム全体で56 SMを共有する]
通常のstream 0と最大4本の補助ストリームを使う。補助側にはGreen Context（GC）を1つだけ作る。H100 PCIeでは指定可能な8 SM単位で全体の半分を切り下げ、56 SMに固定した。タスクごとの行数・ブロック数・実行時間は配分に使わない。
#call[4・5並列の54条件すべてで前回の個別GCより高速][
CTranslate2（CT2）では、4・5並列のGPU時間が前回方式より10.40%短縮した。2〜5並列を合わせた84条件では、GCなしより7.53%、前回方式より7.82%短かった。]
#cap[図1　CT2の84条件におけるGPU時間の幾何平均　／　短いほど速い]
#stripe(data.bars,160)
#cap[表1　同一入力で測った時間短縮率　／　正は高速化、負は低速化]
#tab((.8fr,.72fr,1.22fr,1.22fr,1.23fr,1.2fr),("並列数","条件数","個別 対 なし","共有 対 なし","共有 対 個別","個別に勝利"),data.width,sz:9.6pt,dy:8pt,highlight:(5,))
#note[2本の場合は補助が1本なので個別と共有が同じ計画になる。同じ測定を使い、差をゼロとした。3〜5本で計画が変わった72条件では69条件で前回より高速、3条件で低速だった。]
#sub[推奨する範囲]
CT2の確率変換と採点を繰り返す場合に推奨する。他の4設定では同じ効果が得られず、全7設定に共通の98条件ではGCなしより6.14%遅かった。推論全体の高速化や、この配分の最適性は確認していない。

#part("02","決定方法　／　配分と配置の違い")
#heading(level:1)[個別に設けていたSMの上限を1つにまとめる]
#let box(label,fg,bg)=block(width:100%,fill:bg,radius:2pt,inset:7pt)[#align(center)[#text(size:10.1pt,weight:"bold",fill:fg,label)]]
#cap[図2　5並列の例。上段が前回、下段が今回]
#box("通常のstream 0　　全114 SMを利用可能",ink,wash)
#v(4pt)
#grid(columns:(1fr,)*4,gutter:4pt,..range(1,5).map(i=>box("stream "+str(i)+"  /  24 SM",white,blue)))
#note[前回は補助ごとに24 SMずつ、計96 SMを4つのGCに割り当てた。1本が早く終わっても、別の補助ストリームはそのGCのSMを使えない。]
#box("通常のstream 0　　全114 SMを利用可能",ink,wash)
#v(4pt)
#box("stream 1   ＋   stream 2   ＋   stream 3   ＋   stream 4　　合計56 SMを共有",white,orange)
#note[今回は4本とも同じGCに作る。残った処理は56 SMの範囲で実行できる。通常側もこの範囲で実行できるため、GC側の独占やストリームごとの同時実行数は保証されない。]
#sub[なぜこの案を選んだか]
前回は4・5並列でL2ヒット率が上がっても、全処理の完了が遅れた。補助ごとに異なる量の処理が残った際の制約を緩めつつ、補助全体が同時に触れるデータを抑えるため、共有するGCに上限を設けた。
#call[配分は実行前に1回だけ計算する][
GCのSM数 ＝ 指定単位 × 切り捨て（総SM数 ÷ 指定単位 ÷ 2）\
H100 PCIeでの計算は 8 × 切り捨て（114 ÷ 8 ÷ 2）＝ 56 SM。]
#note[既存の行分割で予備測定を行い、共有する範囲を半分に決めた。評価用の新しい分割に対しては固定した規則を使用。実行時の探索、プロファイリング、早期解放は行わない。]

#part("03","L2と実行時間　／　比較対象による違い")
#heading(level:1)[GCなしよりL2は改善した。個別GCは上回らない]
#call[CT2の84条件で、GCなしから平均5.02ポイント改善][
平均L2ヒット率は #data.l2before から #data.l2after に上がり、DRAM読み出し量は #data.dram 減少した。L2上昇と時間短縮が揃ったのは #data.both 条件、読み出し量も減ったのは #data.triple 条件だった。]
#cap[表2　各並列数でのGCなしと共有GCの比較]
#tab((.72fr,.95fr,1fr,.95fr,.95fr,1fr,1.1fr),("本数","なし L2","共有 L2","差 (pt)","読出減","時間短縮","3指標改善"),data.metrics,highlight:(5,),sz:9.3pt)
#note[L2が1ポイント以上上がり、読み出し量と時間がそれぞれ1%以上減る条件に限定すると #data.margin 件。]
#cap[表3　行数が最大の処理がどこに配置されたか　／　GCなし比]
#tab((1.65fr,.7fr,1fr,1fr,1fr,1.1fr),("配置","条件数","差 (pt)","読出減","時間短縮","3指標改善"),data.positions,sz:9.3pt)
#sub[前回からの高速化の解釈]
個別GCでは平均L2ヒット率が66.77%だった。共有すると64.50%に下がったが、時間は7.82%短くなった。計画が変わる3〜5並列に限っても、3指標が同時に改善したのは #data.diffcount 条件だった。
#v(5pt)
前回からの追加の高速化は、ヒット率の上昇だけでは説明できない。補助間の処理量の差を吸収した可能性がある。今回の比較ではGCの個数と補助側の合計SM数を同時に変えたため、各要因の寄与率は不明である。

#part("04","検証条件　／　実装による違い")
#heading(level:1)[CT2以外では同じ効果を確認できなかった]
#cap[表4　L2、読出量、短縮件数はGCなし比。時間は個別GCとも比較]
#tab((1.25fr,.74fr,.9fr,.93fr,1fr,.96fr,1fr),("実装","条件数","差 (pt)","読出減","短縮件数","対 個別","対 なし"),data.settings,highlight:(8,),negative:true,sz:8.9pt,dy:6pt)
#note[上の3行はCT2。MarianはOPUS-MT、GGML小はSmolLM2、大はQwen2.5。共通分割は各設定14件、CT2のみ追加14件。負の短縮率は低速化。]
#cap[表5　CT2でストリームとGCの作成から破棄まで含めた1回あたりの時間]
#tab((1fr,1.1fr,1.1fr,1.1fr,1fr,1fr),("反復","なし µs","個別 µs","共有 µs","対 なし","対 個別"),data.host,sz:9.4pt)
#note[ホスト時間を1回実行は21試行、100回反復は7試行測定。各条件の中央値をとってから84条件の幾何平均を計算した。モデル推論、準備、転送、計画決定を除く。]
#cap[表6　同じ256行の先頭から分け、最大の処理が各位置に来るよう巡回]
#tab((.7fr,1.55fr,1.55fr,.95fr),("本数","全設定の分割","CT2追加分割","CT2件数/モデル"),data.layouts,sz:9pt,dy:5pt)
#note[公開モデルの出力確率変換と採点を実行。分割前と全出力を照合した。10回の準備後、方式の順を変えて各101回測り、全ストリーム完了までの時間の中央値を使用。Nsight Computeで別に3回測り、L2のヒットセクタ数をヒットとミスの合計で割った率とDRAM読出量の中央値を使用した。差は算術平均、削減率は比の幾何平均から算出した。]
