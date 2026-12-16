#let data = json(bytes(sys.inputs.tables))
#let ink = rgb("#142f46")
#let blue = rgb("#466f8d")
#let sea = rgb("#006966")
#let orange = rgb("#ae440d")
#let pale = rgb("#fff0df")
#let grey = rgb("#465e72")
#let wash = rgb("#f1f6f8")
#set document(title: "単一GPUのタスク配置とSM配分 ── Green Contextsを用いた静的スケジューリングの実測評価", description: "H100 PCIe上のllm.cで、GC自体の効果とスケジューリング手法の差を分析する。")
#set text(font: ("Noto Sans CJK JP", "DejaVu Sans"),lang:"ja",size:11.35pt,fill:ink)
#set par(leading:.88em,spacing:.83em,justify:false)
#set page(paper:"a4",margin:(x:18mm,top:23mm,bottom:21mm),
 header:context [
  #set text(size:8.3pt,fill:grey)
  #text(weight:"bold",fill:sea)[単一GPUの静的スケジューリング] #h(6pt) / #h(6pt) 実験報告 #h(1fr) H100 PCIe #h(5pt) ・ #h(5pt) llm.c
  #v(3pt)
  #line(length:100%,stroke:0.65pt+rgb("#bed0db"))
 ], footer:context [
  #line(length:100%,stroke:0.6pt+rgb("#bed0db"))
  #v(3pt)
  #text(size:8.4pt,fill:grey)[Green Contexts　 /　 GPT-2 出力処理] #h(1fr)
  #text(size:9pt,weight:"bold")[#(if counter(page).get().first() < 10 {"0"} else {""})#counter(page).display("1")　/　#counter(page).final().first()]
 ])
#let rule = line
#let border = rgb("#d4e1e9")
#let bold(body,c:ink) = text(weight:"bold",fill:c,body)
#let note(body) = block(width:100%,above:9pt,below:9pt)[#set text(size:9pt,fill:grey);#set par(leading:.67em);#body]
#let part(code,name) = {
  if code != "01" {pagebreak()}
  text(fill:sea,size:10pt,weight:"bold",tracking:.45pt)[#code　 /　#name]
  v(12pt)
}
#show heading.where(level:1): it => block(above:0pt,below:16pt)[#set par(leading:.49em);#text(size:20pt,weight:"bold",fill:ink,it.body)]
#let sub(body) = block(above:19pt,below:10pt)[#text(size:13pt,weight:"bold",fill:sea,body)]
#let call(title,body) = block(width:100%,fill:wash,inset:(x:12pt,y:10pt),stroke:(left:2.4pt+sea),above:14pt,below:9pt)[
 #set par(leading:.72em,spacing:5pt)
 #bold(title,c:sea) #parbreak() #body
]
#let cap(s) = block(above:14pt,below:10pt)[#text(size:10pt,fill:ink,weight:"bold",s)]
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
 block(height:13pt,width:100%,fill:wash)[#block(height:13pt,width:(float(v)/denom)*100%,fill:if hot{orange}else{blue})],
 text(size:10pt,weight:"bold",fill:if hot{orange}else{ink})[#v ms])
#let stripe(items,denom)=block(inset:(x:4pt,y:4pt),width:100%)[
 #for (i,row) in items.enumerate(){bar(row.first(),row.last(),denom,hot:i==items.len() - 1);if i < items.len() - 1{v(6pt)}}
]
#let linktext(url,name) = link(url,text(fill:sea,weight:"bold",name))
#part("01","研究の概要")
#heading(level:1)[単一GPUのタスク配置とSM配分を決める]
#text(size:13.6pt,fill:sea,weight:"bold")[Green Contexts と L2キャッシュの再利用を考慮した静的スケジューリング]
#v(9pt)
公開版 llm.c の GPT-2 出力処理を NVIDIA H100 PCIe で測定した。独立な処理の組ごとに使える演算資源を制限すると、再び読むデータが共有キャッシュに残りやすくなると考えた。資源を絞りすぎると処理が長引くため、提案法は #bold[同時に扱うデータ量と、処理を何回に分けるか] を一緒に評価する。

#v(5pt)
#grid(columns:(1fr,1fr),gutter:15pt,
 block(fill:wash,inset:12pt)[
 #bold[実験 1　配置を固定してGCを追加]
 #v(4pt)
 #text(size:23pt,fill:sea,weight:"bold")[14.46%] #text(size:11pt)[時間短縮]
 #v(3pt)
 18条件中14条件で短縮。うち13条件ではL2ヒット率が上がり、DRAM読み出し量も減少した。
 ],
 block(fill:pale,inset:12pt)[
 #bold[実験 2　GCを使う配置規則を比較]
 #v(4pt)
 #text(size:23pt,fill:orange,weight:"bold")[2.34%] #text(size:11pt)[時間短縮]
 #v(3pt)
 容量超過を許さない比較法に対し、6条件で短縮し、12条件は同じ計画を選んだ。
 ])
#note[数値は18条件の実行時間比の幾何平均から求めた。比較対象が異なるため、2つの短縮率は加算できない。18条件は同一の公開データから作った。]
#sub[同じ入力で二つの差を読む]
条件12では、256トークンを112・64・48・32に分けた。提案法と同じ3ストリームでGCを外した場合、容量を厳守する2ストリームの場合の両方を測った。
#cap[図 1　全処理が終わるまでの時間（101回の中央値）]
#stripe(data.case,.27)
#note[棒はすべて0 msから開始。橙色が提案法。GCはCUDA Green Contextsの略。]
#call[この条件から分かること][GCの追加で21.40%短縮した。GCを使う容量厳守法からの短縮は4.53%だった。後者は、本研究で配置とSM配分の選び方を変更したことによる差である。]
#sub[評価の範囲]
GPUに入力がある状態から、Softmaxと損失計算が完了するまでを測定した。学習全体の時間、CPUでの探索時間、GCの作成時間は含まない。一般の依存グラフや別のGPUに同じ効果があるかは未検証である。
#v(1fr)
#note[読み方　　背景と手法  02–04　　測定と結果  05–08　　全条件の表  09–10　　出典と再現  11]

#part("02","研究背景と対象")
= SMを分けると、なぜ再利用が変わるのか
GPUでは、複数のストリームに処理を投入すると、独立した処理が同時に動く場合がある。通常のストリームは演算を担うSM（Streaming Multiprocessor）を共有する。GCを使うと、各ストリームに割り当てるSM群を事前に決められる。#bold[分割されるのはSMであり、L2キャッシュは共有されたままである。]#box(text(fill:sea)[［1］])

#sub[出力処理では、同じ行を何度も読む]
公開データは4系列×64トークンで、各行に50,257語のスコアがある。Softmaxがスコアを確率に変換し、その確率から交差エントロピー損失を計算する。#text(fill:sea)[［2–3］]
#let stage(x,title,desc,c) = block(width:100%,fill:wash,inset:9pt,stroke:(top:2pt+c))[
 #text(fill:c,size:9pt,weight:"bold")[#x]
 #v(3pt)
 #bold(title)
 #v(4pt)
 #text(size:9pt)[#desc]
]
#v(5pt)
#grid(columns:(1fr,15pt,1fr,15pt,1fr),align:horizon,
 stage("入力","語彙スコア",[256行 × 50,257列の単精度浮動小数点数。],blue),align(center)[→],
 stage("タスク 1","Softmax",[各行から最大値を引き、指数を総和で割る。],orange),align(center)[→],
 stage("タスク 2","損失計算",[正解語の確率を読み、負の自然対数を求める。],sea))
#note[図 2　1組の処理の依存関係。入力分割の各組にこの2タスクがあり、異なる組の間に依存はない。]
版4のSoftmaxでは、最大値を求めた後、入力を再度読んで指数を計算する。中間配列も総和と正規化のために読み直す。多数の行を同時に処理すると、その間に別の行のデータが持ち込まれ、先に読んだデータが追い出される可能性がある。

#sub[どれだけのデータが同時に必要になるか]
#cap[表 1　行数から見積もった入出力サイズとL2容量]
#tab((1.26fr,1.63fr,1fr),("対象","算出方法","大きさ"),(
 ("1行の入出力","50,257語 × 4バイト × 2","402,056 バイト"),
 ("128行の入出力","402,056 バイト × 128","51.46 MB"),
 ("256行の入出力","402,056 バイト × 256","102.93 MB"),
 ("実機のL2容量","GPU属性から取得","52.43 MB")
),aligns:(left,left,right),highlight:(4,))
#note[MBは10⁶バイト。入出力の合計は容量を見積もるための近似で、実際にキャッシュに常駐した量ではない。]
#call[検証する仮説][同時に進む行数を抑えると、再読時にL2に残るデータが増え、DRAMからの読み直しを減らせる。ただし、SM不足による処理の長期化がこの利点を上回る可能性もある。]

#part("03","提案アルゴリズム")
= 配置とSM配分をまとめて評価する
#sub[手順 1　依存関係から割当ての単位を作る]
Softmaxとその出力を使う損失計算を一つの鎖として扱う。直接の依存辺をデータ共有の近似とし、同じ鎖は同じストリームで実行する。行数の多い鎖から順に扱い、同数では元の順を保つ。2～5本のストリームについて、各鎖の所属先と各ストリームのSM数を同時に探索する。

#sub[手順 2　処理に何回かかるかを見積もる]
1ブロックが1行を担当する。SM数を $m_j$、1 SMの常駐可能ブロック数を $b$ とすると、ストリーム $j$ の同時処理行数は最大 $m_j b$ となる。行数 $n$ をこの上限で区切り、同じストリーム内の鎖の順に並べる。次の例では $b=2$ である。

#cap[表 2　条件12の提案計画。各列はモデル上の処理回を表す]
#tab((1fr,1.45fr,1.1fr,1.1fr),("割当て","担当する鎖の順","1回目","2回目"),(
 ("66 SM","48行 → 32行","48行","32行"),
 ("32 SM","112行","64行","48行"),
 ("16 SM","64行","32行","32行"),
 ("合計","256行","144行","112行"),
 ("推定量","1行 402,056 バイト","57.90 MB","45.03 MB")
),aligns:(left,left,right,right),highlight:(5,))
#note[32 SMと16 SMを明示指定し、残余66 SMを使用した。回ごとの同期は入れない。各ストリームが同じ速さで進むという計算上の近似である。]

#sub[手順 3　処理回数とL2容量超過を得点に換算する]
同じ回の入出力合計を $D_t$、L2容量を $C$、各ストリームの処理回数の最大値を $R$ とする。次の無次元の得点が最小の候補を選ぶ。
#block(fill:wash,width:100%,inset:7pt)[
 $ S = sum_(t=1)^R max(1, D_t / C) + max(0, (max_t D_t) / C - 1) $
]
各回に最低1を課し、容量を超えた割合を加算する。最も大きい超過分は重みを増すためにもう一度加える。重みは設計上の仮定であり、実測時間を使って学習していない。
#call[条件12での選択][提案計画は2回で、1回目に約10.4%超過する。得点は約2.21。容量を厳守する計画は3回必要で得点は3となるため、前者を選ぶ。]

#note[同点では使用SM数の合計が大きい案、担当行数をSM数で割った値の最大値が小さい案の順に優先する。なお同点ならSM配分、次いで所属番号の辞書順で決める。]
#part("04","比較手法と適用範囲")
= どの既存手法と比較するか
計算を始める前にプロセッサ数を選べる並列タスクのスケジューリング問題として扱う。ここでは、処理を終えた群のSMを別の群へ途中で移さない。ストリームの数とSMの割当てを実行前に固定し、全タスクの完了時間を最小にする。

#sub[通常のCUDAで制御できる範囲]
逐次実行、2本のストリームに交互に置く方法、GrCUDAの規則を参考にした親ストリーム継承の3種類を比較した。親を継承する場合は独立な鎖を別々のストリームに割り当てる。これに加え、提案と同じ配置でGCだけを外した対照を設けた。#text(fill:sea)[［4］]

#sub[GCを使う比較法の設計]
#tab((.92fr,1.65fr,2.15fr),("手法","文献での考え方","本実験への適用"),(
 ("CPA ［5］","最長経路と平均プロセッサ時間を比較する。","鎖ごとに8 SMから開始し、予測時間が最も長い鎖へ8 SMずつ追加する。"),
 ("HEFT ［6］","残りの処理時間を考慮し、最早終了する機械に割り当てる。","各分割案で、行数の多い鎖から予測終了回が最早の群に置く。"),
 ("LPT ［7］","長い仕事から、現在の負荷が最も小さい機械に置く。","各本数でほぼ均等にSMを分割し、担当行数の少ない群に置く。"),
 ("容量厳守 ［8］","同時に扱うデータ量を共有キャッシュ容量内に抑える。","群ごとの最大同時行数の和で容量制約を課し、候補を全探索する。")
),aligns:(left,left,left),sz:9.7pt,dy:8pt,dx:6pt)
#note[原論文の規則を単一GPU向けに移植した。容量厳守は CPU の Space-Bounded Scheduling を参考に作成した比較法。文献の実装そのものや理論保証の再現ではない。]

#sub[公平に比較するための共通条件]
DAG、行数、入出力サイズ、起動構成、GPU属性、常駐上限を全手法で利用可能にした。依存辺だけからバイト数は分からないため、配列の大きさは公開実装の引数から取得した。カーネルの実行時間、L2ヒット率、DRAM量の事前計測は使わない。
#note[HEFTでは依存する2タスクを一つにまとめると各鎖は独立する。行数順は、各群での推定処理回数を平均した値の降順と整合する。HEFTとLPTはそれぞれ複数の分割候補で適用し、最大処理回数が少ない計画を優先した。]
#call[どの差を重視するか][CPUの並列計算手法との差に加えて、同じくL2容量を考慮する「容量厳守」との比較を見る。ここでの差が、容量超過と処理回数を同時に評価する価値を示す。]

#note[CPAの移植版では、鎖の所要時間を「行数 ÷ 同時処理行数の上限」として下限を1と置く。各鎖の所要時間と割当SM数の積を合計し、114で割った平均値と最長時間を比較する。]
#part("05","実験設計と集計規則")
= 何を固定し、どこを測ったか
#tab((1.04fr,3.65fr),("項目","測定条件"),(
 ("GPU","NVIDIA H100 PCIe、114 SM、L2容量 52,428,800 バイト。明示要求は8 SM単位。残余群はCUDAが返す値を使った。"),
 ("入力","公開GPT-2検証データの全256トークン。総量を変えず、2～5組に分けた。分割は実験条件として外から与えた。"),
 ("実装","版4は1,024スレッド／ブロック。版7は1,024または512。版7は指数計算と総和をまとめ、ループを展開する。"),
 ("試行数","18条件 × 14手法 × 101回で25,452件。条件ごとに10回のウォームアップ後、各ラウンドの手法順をシャッフル。"),
 ("正しさ","全252計画で分割前のGPU結果と全12,865,792個の確率、256個の損失が一致。公開平均損失とCPU倍精度の損失にも照合。")
),aligns:(left,left),sz:9.85pt,dx:6pt,dy:6.8pt)
#sub[時間とハードウェアカウンタを別に測る]
#bold[時間の測定　]CUDAイベントで先頭ストリームの開始から全ストリームの完了までを測り、101回の中央値を採用した。同じ試行番号どうしの比較も併記する。入力転送、CPU探索、GC生成、出力確認は含まない。

#bold[カウンタの測定　]Nsight Compute の Application Range Replay で、ウォームアップ後の処理全体を測定した。全76件。主要4条件は各3回の中央値、その他のGC対照は各1回。複数パスを伴い、クロックとキャッシュの強制制御は無効にした。
#block(width:100%,fill:wash,inset:9pt)[
 #set text(size:10pt)
 #bold[L2ヒット率]　＝ 100 × ヒット数 ÷（ヒット数 ＋ ミス数）　［%］#linebreak()
 #bold[DRAM読み出し量]　＝ DRAMから読んだバイト数 ÷ 1,000,000　［MB］
]
#note[ヒット数とミス数はL2の全ルックアップのセクタ数。読み出し専用のヒット率とは区別する。]

#sub[短縮率の計算と同一計画の扱い]
条件ごとに「提案法の中央値 ÷ 比較法の中央値」を求め、1から引いて百分率で示す。全体の短縮率は18個の時間比の幾何平均を1から引いた値。各条件の重みは等しい。所属ストリームとSM数、未使用SM数が同じとき、主集計では時間比を1と置く。
#note[例　0.251488 ms から 0.197664 ms への短縮率は 100 × (1 − 0.197664 / 0.251488) ＝ 21.40%。負の短縮率は実行時間の増加を表す。]

#note[試行は同一GPU・同一入力での反復であり、独立に抽出したアプリケーションの標本ではない。中央値と四分位点は測定の変動を記述する。統計的な母集団への一般化は行わない。]
#part("06","実験 1　GC自体の効果")
= 配置を固定し、SMの共有だけを切り替える
条件09では128行の鎖を1本のストリームに、64行の鎖を2本まとめてもう一方に置く。GCなしでは114 SMを共有する。GCありでは128行側に32 SMを指定し、64行側には残余82 SMを割り当てる。タスク投入順と依存関係は変えない。
#cap[図 3　条件09の実測値。青はGCなし、橙はGCあり]
#let pair(title,key,a,b,limit,delta) = block(width:100%,inset:(x:9pt,y:9pt),fill:wash)[
 #text(size:9.5pt,weight:"bold")[#title]
 #v(7pt)
 #for (x,c) in ((a,blue),(b,orange)) {
  grid(columns:(1fr,38pt),gutter:3pt,align:(left+horizon,right+horizon),block(fill:c,height:11pt,width:(float(x)/limit)*100%),text(size:9.2pt,weight:"bold",fill:c,x))
  v(5pt)
 }
 #text(size:10.2pt,weight:"bold",fill:orange)[#delta]
]
#grid(columns:(1fr,1fr,1fr),gutter:7pt,
 pair("L2ヒット率（%）",0,"72.57","77.30",100,"＋4.73 ポイント"),
 pair("DRAM読出量（MB）",1,"82.81","59.48",90,"28.17% 減少"),
 pair("実行時間（ms）",2,"0.2185","0.1921",.24,"12.08% 短縮"))
#note[棒の起点はすべて0。単位と尺度は指標ごとに異なる。処理時間は101組すべてでGCありが短かった。]
#cap[表 3　同じ入力での逐次実行と各配置の比較]
#tab((1.55fr,1fr,1fr,1.1fr,.9fr),("方法","SM配分","L2（%）","読出（MB）","時間（ms）"),data.three,highlight:(7,),sz:9.3pt)
#note[「—」は未測定。容量厳守と提案法は同じ配置を選んだ。0.1918 msと0.1921 msの違いは、同一計画を別々に測定した際の変動として扱う。]

#sub[カウンタの変動まで見る]
DRAM読み出し量の3回の範囲は、GCなしで64.31～117.83 MB、GCありで59.39～60.70 MBだった。提案配置で同時に扱う推定量は各回51.46 MBとなる。L2にデータが残りやすくなったという説明と整合するが、時間短縮の何割がL2に由来するかは識別できない。
#call[全18条件の内訳][14条件で時間が短縮した。このうち13条件はヒット率上昇とDRAM読み出し減少も確認できた。残る1条件では読み出し量が増えた。4条件では時間が延びた。]

#part("07","実験 2　スケジューリング規則の比較")
= GCを使う手法同士で、どこまで差があるか
#bold[最も近い比較対象は容量厳守法である。] 同じ候補から、容量内に収まる配置に絞る場合と、一時的な超過を許す場合を比較した。18条件中6条件で提案法が短縮、12条件で同一計画となった。異なる計画を選んだ6条件だけの短縮率は6.86%だった。

#cap[表 4　提案法から見た全18条件の比較]
#tab((1.86fr,.68fr,.68fr,.68fr,1fr,1fr),("比較対象","短縮","同一","延長","主集計","実測比"),data.all,highlight:(10,),sz:9.65pt,dy:6.1pt)
#note[上から4行はGCなし、以下はGCあり。短縮・同一・延長は条件数。主集計は同一計画の時間比を1とし、実測比は同じ計画でも別に測った中央値を使用した。いずれも正の値が提案法の短縮率。]
#sub[何を組み合わせた効果か]
- #bold[回数優先] はL2容量の制約を外し、最大処理回数が最小の計画を探す。これに対する短縮率は12.91%であり、容量を評価に含める根拠となる。
- #bold[全SM使用] は未使用SMを許さずに同じ得点で選ぶ。提案法が短いのは3条件、長いのは4条件で、SMを余らせると常に速くなるわけではない。
- #bold[旧試作] は最大処理回数に、各群のピーク量の和から求めた容量超過の係数を掛ける。提案と17条件で一致し、回ごとの評価に変えた差は条件18に限られた。
#note[均等配分は各鎖にほぼ同数のSMを割り当て、行数比例は行数比からの配分誤差を最小化する。比は各条件の中央値から計算し、最後に丸めた。短縮・延長は中央値の大小であり、統計的有意性の判定ではない。]

#part("08","実験 2　効果が出た条件と反例")
= 容量を超えても、処理回数が減る場合
#cap[表 5　容量厳守法と提案法が異なる計画を選んだ全6条件]
#tab((.51fr,1.69fr,.82fr,.83fr,.79fr,.82fr,.72fr),("番号","トークン分割","回数","厳守","提案","短縮率","組数"),data.different,aligns:(left,left,right,right,right,right,right),sz:9.1pt,dy:6pt,dx:3pt,highlight:(3,))
#note[時間の単位はms。回数はモデルの推定値で「容量厳守 → 提案」。組数は101組のうち提案法の実行時間が短かった組の数。番号の＋は追加した分割。]
#sub[条件12　L2ヒット率と時間がともに改善した]
#tab((1.7fr,1.05fr,1fr,1.04fr,.94fr),("方法","SM配分","L2（%）","読出（MB）","時間（ms）"),data.case,sz:9.25pt,dy:6pt,highlight:(3,))
#note[カウンタは3回の中央値。時間の中央50%は、GCなしで0.2461～0.2532 ms、容量厳守で0.2045～0.2089 ms、提案法で0.1949～0.1994 ms。]
GCを加えた場合と、GC内で配置を変えた場合の両方で、L2ヒット率上昇・DRAM読み出し減少・時間短縮が同時に観測された。容量厳守から提案への変更ではストリーム数とSM配分がともに変わるため、両者の効果は分離できない。

#sub[条件18　ヒット率が下がっても時間は短縮した]
版7・255＋1では、容量厳守法から提案法へ変えるとヒット率は77.17%から74.36%へ低下し、読み出し量も58.13 MBから66.01 MBへ増えた。それでも時間は2.32%短縮した。処理回数を減らす利点が競合の影響を上回った可能性がある。この極端な分割は感度を調べるための条件である。
#call[GCなしが速かったケースもある][条件08の96＋96＋64では、GCを加えるとヒット率は78.05%から79.50%に上がったが、時間は0.1839 msから0.1980 msへ7.66%延びた。ヒット率だけでは高速化の有無を判定できない。]

#part("09","付録 A　全18条件のカウンタと実行時間")
= 同じ配置でGCの有無を比較する
表の各行で入力、タスク、投入順、ストリーム番号を固定した。矢印の左がGCなし、右がGCあり。回数列は各側のカウンタ測定回数で、3回の場合は中央値を示す。実行時間は各側101回の中央値である。
#cap[表 6　GC追加による変化。時間はms、読み出し量はMB]
#tab((.54fr,1.58fr,.45fr,1.67fr,1.58fr,.78fr,.78fr,.8fr),("番号","トークン分割","回数","L2ヒット率（%）","DRAM読出量","なし","あり","短縮率"),data.gc,aligns:(left,left,right,right,right,right,right,right),sz:8.45pt,dx:2.2pt,dy:6.4pt,negative:true,highlight:(9,12))
#note[橙色の2行は本文で取り上げた条件。赤色の負値は時間の増加。番号の＋は従来の10条件に追加した8分割で、独立した新規データセットではない。丸め前の値で短縮率を計算した。]
#sub[表の読み方]
条件01～16は版4・1,024スレッド、条件17は版7・1,024スレッド、条件18は版7・512スレッド。行数が同じでも実装と起動構成が変わると、1 SMに常駐できるブロック数が変わる。
#call[条件04と17はどちらも192＋64][版4ではGC追加で18.46%短縮した。版7ではGCなしでも読み出し量が入力全体の約51.46 MBに近く、GCを加えた時間差は約0.00003 msだった。版4で観測した利点を版7の同じ分割にそのまま適用することはできない。]

#part("10","付録 B　配置と手法別の実行時間")
= どの入力で、どの比較法が速いか
番号は前ページと共通。SM列は提案法が使用した各群のSM数、空き列は処理を割り当てなかったSM数で、合計は全行で114となる。逐次以外の時間列はGCあり。全列で小さいほど速い。
#cap[表 7　提案法の割当てと主要6手法の実測中央値（ms）]
#tab((.54fr,1.5fr,.52fr,.83fr,.83fr,.83fr,.83fr,.85fr,.85fr),("番号","SM","空き","逐次","CPA","HEFT","LPT","厳守","提案"),data.times,aligns:(left,left,right,right,right,right,right,right,right),sz:8.65pt,dy:6.35pt,dx:2.5pt,highlight:(9,12))
#note[「厳守」は容量厳守法。橙色は本文の例。表は同じ計画も別々に計測した値を示す。同一計画での微差は表4の主集計では勝敗に含めない。]
#sub[探索時間を含めるとどうなるか]
全比較案をまとめて生成したCPU時間は、2本の鎖で約0.13～0.16 ms、3本で約0.94～0.95 ms、4本で約7.3～7.8 ms、5本で約61.9～62.5 msだった。計画を繰り返し使う前提であり、単発のGPU実行より長くなる場合がある。
#call[この結果で示せる範囲][全手法の候補をまとめて生成した時間からは、提案法だけの計画コストは求められない。入力が毎回変わる処理では、計画の再利用回数とGCの生成・破棄を含む総時間を別途検証する必要がある。]

#part("11","付録 C　再現方法と参考文献")
= 測定記録と実装をたどる
#sub[実験を再現する]
プロジェクト内の #bold[gc_l2_study/methods/] に計測コードと記録を保存した。入力は公開ファイルから取得し、SHA-256を照合する。モデル全体を再実行せず、保存済みの出力スコアと正解IDを利用する。
#tab((1.62fr,2.76fr),("ファイル","確認できる内容"),(
 ("policy.hpp ／ bench.cuh","分割・配置の選択、ストリームへの投入、正しさと時間の確認"),
 ("cases.sh ／ reproduce.sh","18条件の指定と、ビルド・時間測定・カウンタ取得の手順"),
 ("report.py ／ summary.csv","計画の照合、四分位数、中央値、全252計画の集計"),
 ("profile.csv ／ gc_effect.csv","生のヒット数・ミス数・読出バイト数、GCの対比較"),
 ("aggregate.csv","同一計画を同等とした全体・従来条件・追加条件の集計")
),aligns:(left,left),sz:9.5pt,dy:6.2pt)
#note[実機での再測定はCUDA 13.1、H100 PCIe、Nsight Computeの性能カウンタ権限を要する。既存の記録だけを再集計する場合は同ディレクトリで python3 report.py を実行する。]
#sub[公開ソース・比較手法の出典]
#let ref(n,url,head,body) = block(width:100%,above:11pt,below:11pt)[
 #set text(size:9.95pt)
 #set par(leading:.54em)
 #grid(columns:(28pt,1fr),[#text(fill:grey)[［#n］]],[#linktext(url,head) #h(3pt) #body])
]
#ref("1","https://docs.nvidia.com/cuda/cuda-programming-guide/04-special-topics/green-contexts.html","NVIDIA, CUDA Programming Guide, Green Contexts.",[SM群の分割とストリームの実行範囲。])
#ref("2","https://github.com/karpathy/llm.c/blob/f1e2ace651495b74ae22d45d1723443fd00ecd3a/dev/cuda/softmax_forward.cu","Karpathy et al., llm.c, Softmax forward.",[版4・版7および同じリビジョンの #linktext("https://github.com/karpathy/llm.c/blob/f1e2ace651495b74ae22d45d1723443fd00ecd3a/dev/cuda/crossentropy_forward.cu","Cross-entropy forward 版1") を使用。])
#ref("3","https://huggingface.co/datasets/karpathy/llmc-starter-pack","Karpathy, llmc-starter-pack.",[GPT-2 124M の公開検証データ。入力ファイルは gpt2_124M_debug_state.bin。])
#ref("4","https://doi.org/10.1145/3719276.3725199","Multi-GPU Greedy Scheduling Through a Polyglot Runtime (2025).",[GrCUDAの親ストリームを再利用する考え方を参照。])
#ref("5","https://doi.org/10.1109/ICPP.2001.952048","Radulescu and van Gemund (2001).",[A Low-Cost Approach towards Mixed Task and Data Parallel Scheduling.])
#ref("6","https://experts.azregents.edu/en/publications/performance-effective-and-low-complexity-task-scheduling-for-hete/","Topcuoglu, Hariri and Wu (2002).",[Performance-Effective and Low-Complexity Task Scheduling for Heterogeneous Computing.])
#ref("7","https://fanchung.ucsd.edu/ron/papers/69_02_multiprocessing.pdf","Graham (1969).",[Bounds on Multiprocessing Timing Anomalies.])
#ref("8","https://www.cs.cmu.edu/~blelloch/papers/SBFGK14.pdf","Simhadri et al. (2014). Experimental Analysis of Space-Bounded Schedulers.",[共有キャッシュの容量制約を参考にした。])
#v(1fr)
#note[計測記録の基準リビジョン　d26feeb　　／　　資料作成日　2026年12月12日]
