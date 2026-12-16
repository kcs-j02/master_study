#let data = json(bytes(sys.inputs.tables))
#let ink = rgb("#142f46")
#let blue = rgb("#466f8d")
#let sea = rgb("#006966")
#let orange = rgb("#ae440d")
#let pale = rgb("#fff0df")
#let grey = rgb("#465e72")
#let wash = rgb("#f1f6f8")
#set document(title: "GCの担当とSM配分の見直し", description: "H100 PCIe上の公開CUDAカーネルで、GC自体の効果とスケジューリング手法の差を分析する。")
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
  #text(size:8.4pt,fill:grey)[Green Contexts　 /　 担当ストリームとSM数の決定] #h(1fr)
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
#part("01","結論　／　CTranslate2 の出力処理")
#heading(level:1)[大きな処理の同時実行量をGCで抑える]
旧方式は最初の処理を通常ストリームに置き、残る処理にだけSM数の上限を設けていた。新方式は行数の偏りに応じて通常ストリームの担当を選び直し、大きな処理の同時実行量を制御する。
#call[旧方式に比べてL2ヒット率が5.11ポイント上がり、GPU時間が4.19%短縮][
CTranslate2（CT2）で3モデルに各16通りの行分割を適用した。48条件のうち28条件で、L2ヒット率の上昇、DRAM読み出し量の減少、GPU時間の短縮が同時に現れた。5条件で時間が伸び、15条件は同じ配分を選んだ。]
#cap[表1　旧方式との比較　／　CT2、各組24条件]
#tab((.8fr,1fr,1fr,1fr,1.1fr,1.05fr,1fr),("分割","旧 L2","新 L2","差 (pt)","読出減","時間短縮","3指標改善"),data.ct,highlight:(3,),sz:9.6pt)
#note[A–H は設計時にも確認した分割。I–P は配分規則を決めてから測った追加分割。同じモデルの256行を分け直しており、新しい文章や音声への汎化を検証したものではない。]
#cap[図1　Whisper、192行＋64行のGPU実行時間　／　短いほど速い]
#stripe(data.example.map(r=>(r.first(),r.last())),150)
#note[「担当変更＋旧式」は通常ストリームの担当を新方式と同じにして、旧式でSM数を再計算した対照。各棒はGCを保持した状態で101回測った中央値。]
#sub[どこまで言えるか]
CT2ではGCなしの既存スケジューラに比べて47条件で時間が短く、全48条件の短縮率は8.89%。評価範囲は公開カーネルによる確率変換と正解の採点に限る。モデル推論全体の高速化は未確認。

#part("02","配分規則　／　事前計測なしで1案を決定")
#heading(level:1)[どの処理を、何SMで実行するか]
#sub[1　行数の少ない処理を通常ストリームへ]
既存スケジューラが決めた親子の組とタスク投入順を維持する。通常の stream 0 は全114 SMを利用できる。stream 1以降はそれぞれ別のGCを使う。GC同士は重ならないが、通常ストリームはGCのSMでも実行できる。
#v(4pt)
1行を1ブロックで処理するとき、1 SMあたりの最大常駐ブロック数を b とする。全行の処理に必要な最小回数 W を「総行数 ÷ (114 × b)」の切り上げで見積もる。先頭の行数が最小行数の W 倍以上なら、最小の処理を通常側に置く。同数なら末尾を優先する。
#sub[2　W 回で処理できる最小のSM数を割り当てる]
#call[GCごとのSM数 ＝ 8 × 切り上げ（担当行数 ÷ (8 × b × W)）][
合計が明示指定枠の104 SMを超えたら、収まるまで W を1ずつ増やす。W は理想的な並列度からの見積もりであり、実際の実行回数やキャッシュへの常駐を保証しない。]
#cap[例　Whisper の192行＋64行では b ＝ 2、W ＝ 2]
#tab((1.2fr,1.25fr,1.2fr,1.55fr),("方式","通常側","GC側","GCの同時処理上限"),(("旧方式","192行","64行・32 SM","64行"),("担当変更＋旧式","64行","192行・56 SM","112行"),("新方式","64行","192行・48 SM","96行")),highlight:(3,))
#note[旧式は1単位の入出力を 8 SM × b × 語彙数 × 8バイトと見積もり、L2容量に応じて補助側の合計を制限する。補助ごとに8 SMを確保し、行数をSM数で割った値が大きい順に加算する。]
#sub[規則を切り替える条件]
W が2以上で、1回あたりの入力行数を切り上げ、その入力だけでL2容量を超える場合は、元の担当のまま旧式のL2上限を外す。それ以外で b が1、または手順1の行数条件を満たさない場合は旧方式を維持する。

#part("03","要因の切り分け　／　CTranslate2 の48条件")
#heading(level:1)[L2改善と時間短縮は別の段階で生じた]
#cap[表2　通常ストリームの担当変更と、SM数の計算式の変更を順に評価]
#tab((1.85fr,.67fr,.84fr,.92fr,.99fr,1.14fr),("比較","変更数","L2差 (pt)","読出減","時間短縮","3指標改善"),data.stages,highlight:(4,),sz:9.6pt)
#note[変更数は実際に担当またはSM数が変わった条件の数。分母は常に48。変更がなければ同じ測定値を使った。マイナスの短縮率は時間の増加を示す。]
#sub[大きな処理をGC側に置くと、L2ヒット率が上がった]
旧式の計算規則を保って通常側の担当を変えると、L2は5.20ポイント上がり、DRAM読み出しは12.89%減った。大きな処理が同時に触れる行を減らすと、再読込時までデータが残りやすいという仮説に整合する。ただしGPU時間は0.10%伸びた。
#sub[担当を固定してSM数を変えると、時間が縮んだ]
旧式で再計算した配分から新式に変えると、L2は0.09ポイント下がり、時間は4.29%短縮した。配分が変わった25条件すべてで時間が短くなった。SMを絞りすぎた処理の遅れや、通常側との競合を軽減した可能性がある。
#cap[表3　Whisper、192行＋64行での内訳]
#tab((1.55fr,.95fr,.8fr,1fr,1fr,1fr),("方式","通常側の行数","GCのSM","L2","読出 MB","時間 µs"),data.example,highlight:(4,),sz:9.2pt)
#call[時間の短縮分をすべてL2の効果とみなすことはできない][
担当を変えると、旧式でもSM数が変わる。L2の変化、メモリ待ちや並列度の寄与をそれぞれ独立には測定していない。]

#part("04","分割ごとの検証　／　CTranslate2 の3モデル")
#heading(level:1)[行数の偏りが大きい分割で改善が目立つ]
#cap[表4　旧方式からのL2変化と、モデル別のGPU時間短縮率]
#tab((.42fr,1.65fr,1.28fr,.99fr,1.04fr,1fr,1.04fr),("組","分割行数","GCのSM","L2差 (pt)","Whisper","OPUS-MT","SmolLM2"),data.detail,highlight:(7,11),sz:9.5pt,dy:7.8pt,dx:2pt,negative:true)
#note[GCのSMはWhisperでの値をstream 1から順に記載。L2差は3モデルの平均。時間短縮率は正が高速化、負が低速化。色付きのGとKは設計用と追加検証用の各組で最も行数が偏った2分割。]
#sub[同じ規則が有効な例と不利な例]
Whisper のGではL2が41.56%から65.18%に上がり、時間は147.36 µsから117.73 µsに短縮した。一方、NではL2が1.85ポイント上がっても時間は125.95 µsから131.94 µsに伸びた。4本が並行する場合は、各処理が終わる時刻の偏りも調べる必要がある。
#note[追加したI–Pの24条件では15条件で3指標が改善した。時間短縮率は2.93%で、設計時にも参照したA–Hの5.43%より小さかった。]

#part("05","適用範囲　／　全7設定とGCの作成・破棄")
#heading(level:1)[カーネルと再利用回数で効果が変わる]
#cap[表5　左の4列は旧方式比、右の2列はGCなし比　／　各16分割]
#tab((1.3fr,.96fr,.98fr,.98fr,1.03fr,.98fr,.98fr),("設定","L2差 (pt)","読出減","時間短縮","3指標改善","L2差 (pt)","時間短縮"),data.settings,highlight:(8,),sz:9.1pt,dy:7.5pt,dx:2pt,negative:true)
#note[上の3行はCT2。Marian はOPUS-MTでのブロックあたりスレッド数。GGML 小はSmolLM2、大はQwen2.5。割合の集計は各条件を同じ重みで扱い、差は丸める前に計算した。]
旧方式比で全体のGPU時間が12.68%短縮した背景には、Marian 512とGGML 大での過剰なSM制限の緩和がある。両設定ともL2は低下し、GCなしを上回れなかった。GGML 小では旧方式を維持した。
#cap[表6　CT2の48条件で、GCの作成から破棄までを含む1回あたりの時間]
#tab((1fr,1fr,1fr,1fr,1fr,1.1fr),("実行回数","GCなし µs","旧方式 µs","新方式 µs","旧比短縮","単体比短縮"),data.cost,highlight:(2,),sz:9pt)
#note[各条件でホスト時間の中央値を取り、48条件の幾何平均を記載。1回実行は21試行、100回実行は7試行。各試行はストリームとGCを作り、実行を繰り返し、最後に破棄した。入力準備・計画決定・推論は含めない。]
#call[GCをまとめて再利用できる場合に効果が出た][
CT2で1回だけ実行するとGCなしより10.03%遅く、同じ形状を100回処理すると1回あたり7.24%速かった。途中でGCを破棄する処理は用いていない。]

#part("06","測定手順　／　解釈と再現性")
#heading(level:1)[公開モデルの出力を使った比較条件]
#cap[表7　各モデルで正解系列を与えて得た256行のFP32スコア]
#tab((1.5fr,1.62fr,1fr,1.3fr),("モデル","公開入力","語彙数","処理実装"),(("Whisper tiny.en","LibriSpeech 9件","51,864","CT2"),("OPUS-MT en-de","Multi30K 15対","58,101","CT2 / Marian"),("SmolLM2-135M","WikiText-2","49,152","CT2 / GGML"),("Qwen2.5-0.5B","WikiText-2","151,936","GGML")),sz:9.3pt)
#sub[処理と比較の範囲]
公開CUDAカーネルで行ごとに確率または対数確率へ変換し、後続タスクで正解トークンの負の対数確率を求めた。2〜5本の独立な処理列を実験用に構成し、親子は同一ストリームで実行した。評価対象はこの区間で、入出力転送やモデル本体は含めない。
#v(5pt)
H100 PCIe（114 SM、L2 50 MiB）を使用。112条件に4方式を適用し、同一計画をまとめた349通りすべてで、分割前のGPU出力と損失が一致した。CPU倍精度で求めた損失との最大絶対誤差は 1.48 × 10⁻⁶ 未満。
#sub[時間とカウンタは別に取得]
各方式を10回ずつ準備実行し、各ラウンドで順番を入れ替えて101回計測した。GPU時間は共通開始イベントから最も遅い完了イベントまでの中央値。短縮率は各条件の「新時間 ÷ 比較時間」の幾何平均を1から引いた百分率。読み出し削減率も同様に求めた。
#v(5pt)
Nsight Compute の app-range で全ストリームを含む区間を各3回測定した。L2ヒット率はヒットしたセクタ数をヒットとミスの合計で割った値。各回の率とDRAM読み出し量の中央値を用いた。L2差は条件別の差の算術平均。CT2の旧方式比でL2が1ポイント以上改善し、読み出し量と時間も各1%以上減ったのは23条件だった。
#note[実装・記録　gc_l2_study/applications/cache_wave/ に配分規則、事前計画、全試行、計測スクリプトを収録。カーネルの版と公開入力の出典は上位の applications/README.md に記載。]
