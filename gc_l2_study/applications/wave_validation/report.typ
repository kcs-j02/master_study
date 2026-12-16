#let data = json(bytes(sys.inputs.tables))
#let ink = rgb("#142f46")
#let blue = rgb("#466f8d")
#let sea = rgb("#006966")
#let orange = rgb("#ae440d")
#let pale = rgb("#fff0df")
#let grey = rgb("#465e72")
#let wash = rgb("#f1f6f8")
#set document(title: "GCの担当とSM配分を変更した効果", description: "H100 PCIe上の公開CUDAカーネルで、GC自体の効果とスケジューリング手法の差を分析する。")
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
  #text(size:8.4pt,fill:grey)[Green Contexts　 /　 担当変更とSM配分の再検証] #h(1fr)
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
#part("01","結論　／　CTranslate2の3モデル・48条件")
#heading(level:1)[大きな処理をGCで制御すると速くなるか]
音声認識・英独翻訳・文章評価の出力処理で、通常ストリームの担当と補助ストリームのSM数を実行前に決めた。H100 PCIeで、同一のモデル出力を16通りに分割して比較した。
#call[GCなし、引用中の旧方式、直前の「共有・半分」を区別する][
GCなし比で、平均L2ヒット率は #data.from_l2 から #data.to_l2 へ上昇し、DRAM読み出し量は #data.from_mb MBから #data.to_mb MBへ減少した。時間は48条件中47条件で短縮した。引用中の旧方式に対しては、L2ヒット率が #data.old.at(0) ポイント上昇し、GPU時間が #data.old.at(2) 短縮した。共有・半分に対する短縮率は #data.half.at(2) だった。]
#cap[表1　各基準から提案方式に替えた場合　／　CT2の48条件]
#let compare(cols,rows,highlight:(),dy:7pt)=tab(cols,("比較元","L2差 (pt)","読出減","時間短縮","短縮数","3指標"),rows,highlight:highlight,sz:9.6pt,dy:dy)
#let widths=(1.57fr,1fr,1fr,1.08fr,.88fr,.9fr)
#compare(widths,data.ct,highlight:(3,4))
#note[「GCなし」は元の配置。「新配置GCなし」は提案方式と同じ通常側の担当、同じ投入順で全て通常ストリーム。「3指標」はL2上昇・DRAM読み出し減少・時間短縮が同時に生じた件数。負の短縮率や削減率は増加を示す。]
#cap[図1　GPU時間の幾何平均　／　短いほど速い]
#stripe(data.bars,165)
#note[公開CUDA関数を実験用の起動処理に組み込み、確率変換と正解トークンの採点を測定した。モデル推論全体は未測定。GCの作成・破棄を含む場合は6ページに示す。]
#note[別プロセスでGPU時間を再測定すると、GCなし比8.95%、引用中の旧方式比4.57%、共有・半分比1.39%の短縮だった。図表の主測定と合算していない。]

#part("02","配分の決め方　／　2〜5本のストリーム")
#heading(level:1)[通常側の担当を決め、GCごとのSM数を絞る]
既存スケジューラが、行ごとの確率変換と採点を同じストリームにまとめる。提案方式はその依存関係と投入順を保つ。stream 0 は通常ストリームで、補助側の各ストリームに個別のGreen Context（GC）を作る。
#sub[1　処理の大きさに応じてGCの担当を決める]
1行を1ブロックで処理する。CUDAの占有率APIで1 SMに同時に常駐できる最大ブロック数 b を取得し、全行数を（全SM数 × b）で割って切り上げた数を W とする。入力が偏っている場合、小さい処理を通常側に置いて、大きい処理の同時実行量をGCで制限する。
#sub[2　W 回に収まる最小の8 SM単位を割り当てる]
補助ごとに、担当行数を（8 × b × W）で割って切り上げ、8を掛ける。合計が機器から得た上限104 SMを超えたら W を増やす。通常側は全114 SMを使えるためGCと範囲が重なる。W は理想的な並列度での見積もりである。
#call[例　Whisperの224行＋32行][256行、114 SM、b ＝ 2 より W ＝ 2。通常側に32行を置く。224行のGC側は 8 × ceil(224 ÷ 32) ＝ 56 SM。処理時間やヒット率の事前計測は使わない。]
#cap[表2　実装の条件分岐　／　上から順に判定]
#tab((.89fr,4.9fr,.68fr),("規則","条件と決定内容","件数"),(
 ("capacity","W が2以上で、1回分の入力見積もりがL2容量を超える。元の配置で旧式のL2上限を外す。","16"),
 ("retain","b が1、または先頭の行数が最小行数の W 倍未満。元の配置と旧式を維持する。","36"),
 ("wave","残りは最小の処理を通常側へ置く。同数なら最後を優先し、上式で個別にSM数を決める。","60")
),aligns:(left,left,right),highlight:(3,),sz:9.3pt,dy:6pt)

#sub[なぜL2に着目するか]
CT2の確率変換では、最大値と指数和の計算、正規化で同じ行を再び読む。同時に処理する行が少なければ、再読時までデータがL2に残りやすいと考えた。制限が強すぎると同時実行量も減るため、時間とDRAM読み出し量を併せて比較した。

#part("03","具体例　／　Whisper tiny.en・LibriSpeech")
#heading(level:1)[同じ56 SMでも、どちらを制限するかで変わる]
#let ex(rows)=tab((1.64fr,.83fr,1.18fr,.86fr,1fr,1fr),("方式","通常の行","補助SM","L2 (%)","読出 MB","時間 µs"),rows,highlight:(5,),sz:9.45pt,dy:7pt)
#cap[表3　分割G　／　224行＋32行]
#ex(data.ex)
#call[補助が1本なので、SM数を固定して担当を比較できる][
共有・半分は32行、提案方式は224行を同じ56 SMで実行した。提案方式でL2ヒット率が23.40ポイント上昇し、DRAM読み出し量はほぼ半減した。この分割では「担当変更＋旧式」も提案方式と同じ配分になる。]
#cap[表4　分割E　／　96行＋64行＋48行＋32行＋16行]
#ex(data.ex2)
#note[「通常の行」はstream 0で担当する行数。補助SMのスラッシュは個別GCの境界を表す。表4の56は補助4本で共有するSM数。「担当変更＋56共有」は最小の16行を通常側に置き、56 SMの共有を維持した。]
#sub[5分割では共有・半分のほうが速い]
提案方式のL2ヒット率は共有・半分より高いが、DRAM読み出し量の差は0.23 MB程度にとどまり、GPU時間は長い。L2ヒット率の高低だけでは、処理全体の完了時間を判断できない。

#part("04","要因の分離　／　CT2の48条件")
#heading(level:1)[担当の変更とSM数の変更を分けて測る]
#cap[表5　比較の出発点を2通りにした場合　／　矢印の左側が基準]
#tab((2.36fr,.87fr,.93fr,1fr,.76fr,.76fr),("変更内容","L2差 (pt)","読出減","時間短縮","短縮数","3指標"),data.parts,highlight:(3,6),sz:9.05pt,dx:2.4pt,dy:7pt)
#note[「旧式」は補助側のL2予算の範囲内で、SMあたりの行数が多い補助から8 SMずつ増やす。担当を変えると旧式でも配分値は変わり得る。「56共有」は補助全体で使うGCを1個・56 SMに固定した。時間比は乗算で合成する。]
#sub[引用中の旧方式からの変化]
旧式のまま担当を変更するとL2が5.10ポイント上がり、時間は0.66%短縮した。同じ担当で新しいSM数に替えると時間は3.97%短縮したが、L2の変化は＋0.05ポイントだった。SM数の変更による時間短縮を、L2の上昇だけでは説明できない。
#cap[表6　共有・半分を基準にしたストリーム本数別の結果]
#tab(widths,("本数","L2差 (pt)","読出減","時間短縮","短縮数","3指標"),data.width,sz:9.6pt,dy:6pt,highlight:(1,))
#call[共有・半分に対する利点は2本のときに大きい][
2本では7.00%短縮した。4本と5本では平均L2が上がっても、時間はそれぞれ5.81%、4.37%伸びた。本数で行分割の比率も変わるため、本数だけが原因とは言えない。]

#part("05","適用範囲　／　4モデル・7設定・112条件")
#heading(level:1)[実装が異なると効果はどう変わるか]
#cap[表7　元の配置のGCなしと比較　／　1設定あたり16条件]
#compare(widths,data.full,highlight:(8,9),dy:6.4pt)
#note[Whisper tiny.enはLibriSpeech、OPUS-MT en-deはMulti30K、SmolLM2-135MとQwen2.5-0.5BはWikiText-2を使用。上位3設定は同じCTranslate2関数を使う。MarianはOPUS-MTで標準512スレッドと変更版1,024スレッド。GGMLは小がSmolLM2、大がQwen2.5。]
#cap[表8　直前の共有・半分と、引用中の旧方式に対する変化]
#tab((1.6fr,.87fr,.95fr,.95fr,.87fr,.95fr,.95fr),("設定","共有 L2","読出減","時間短縮","旧 L2","読出減","時間短縮"),data.diff,sz:8.9pt,dy:6.3pt,dx:2pt,highlight:(8,9))
#note[左右ともL2はヒット率差（ポイント）。各設定の3つの数値は、左からL2差、DRAM読み出し削減率、GPU時間短縮率。マイナスの時間短縮率は低速化を示す。]
#sub[平均の改善と個別の結果を区別する]
各モデルで同じ256行の出力を繰り返し再分割した。112条件を独立したデータセットとみなすことはできない。標準のMarianとGGMLの2設定では、GCなしに比べて平均GPU時間が伸びた。

#part("06","導入コストと再現性　／　H100 PCIe")
#heading(level:1)[GC作成・破棄を含めた効果を確認する]
#cap[表9　CT2のホスト時間　／　時間は処理1回あたりのµs]
#tab((1.55fr,1.1fr,1.15fr,1.12fr,1.22fr),("方式","1回実行","100回反復","短縮率 1回","短縮率 100回"),data.life,highlight:(5,),sz:9.3pt,dy:6.7pt)
#note[左は各方式の時間、右は各行の方式を提案方式に替えた場合の短縮率。同じストリームとGCを1回または100回使用し、作成から破棄までをホストで計測した。各21試行、7試行の中央値を使用。計画計算、入力転送、モデル推論は除外した。]
#note[GCなし比では1回で10.00%遅く、100回で7.24%速い。共有・半分に対しては100回でも0.24%遅く、作成・破棄込みでの優位性は示せなかった。]
#cap[表10　分割を二群に分けたときのCT2の傾向　／　各24条件]
#tab((.72fr,1.3fr,.97fr,.9fr,.97fr,.78fr,.78fr),("分割","比較元","L2差 (pt)","読出減","時間短縮","短縮数","3指標"),data.splits,highlight:(1,4),sz:9pt,dy:6pt,dx:2.5pt)
#sub[測定条件と照合結果]
H100 PCIe、CUDA 13.1、Nsight Compute 2025.4.1を使用。引用元の448計画を照合した。7方式 × 112条件のうち、同じ入力・配置・投入順・SM構成をまとめた558計画で全出力を未分割の値と照合した。
#v(4pt)
GPU時間は10回の準備後、方式順を入れ替えて101回測り、最終完了までのCUDAイベント時間の中央値を採用した。別に各3回の区間計測から、L2ヒットセクタ比とDRAM読み出し量の中央値を求めた。L2差は算術平均、短縮率は各条件の時間比の幾何平均を1から引いた百分率である。
#note[全結果、実行計画、再現手順は gc_l2_study/applications/wave_validation/ に格納。]
