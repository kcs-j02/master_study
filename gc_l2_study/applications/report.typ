#let data = json(bytes(sys.inputs.tables))
#let ink = rgb("#142f46")
#let blue = rgb("#466f8d")
#let sea = rgb("#006966")
#let orange = rgb("#ae440d")
#let pale = rgb("#fff0df")
#let grey = rgb("#465e72")
#let wash = rgb("#f1f6f8")
#set document(title: "Green Contextsによる出力処理の高速化 ── 音声認識・翻訳・言語モデルの追加実験", description: "H100 PCIe上の公開CUDAカーネルで、GC自体の効果とスケジューリング手法の差を分析する。")
#set text(font: ("Noto Sans CJK JP", "DejaVu Sans"),lang:"ja",size:11.35pt,fill:ink)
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
  #text(size:8.4pt,fill:grey)[Green Contexts　 /　 公開モデルの出力評価] #h(1fr)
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
#let effect(rows,hi:())=tab((1.6fr,1.23fr,1.32fr,1.47fr,.76fr),("モデル / 実装","L2ヒット率 (%)","DRAM読出 (MB)","完了時間 (ms)","短縮率"),rows,sz:8.75pt,dy:6pt,dx:3pt,highlight:hi,negative:true)
#part("01","追加実験の結論")
#heading(level:1)[音声認識・翻訳・言語モデルでGCを検証]
前回のGPT-2に続き、4つの公開モデルで出力確率と正解トークンの損失を計算した。CTranslate2（CT2）のカーネルでは、3モデルとも8通りの分割のうち7条件で、同じ配置のままGreen Contexts（GC）でSMを分けると速くなった。
#call[GCを使う効果と、配分を選ぶ効果][
CT2の24条件中 #bold[#data.counts.at(0) 条件] でL2ヒット率が上がり、DRAM読み出し量と時間が減った。GCを使う手法同士では、提案法は容量厳守法に対してモデル別に2.11〜9.41%短縮した。簡略版のピーク評価とは全24条件で同じ配置になった。]
#cap[図1　128＋64＋64トークンの完了時間　／　短いほど速い]
#grid(columns:(1fr,1fr),align:center,
 text(size:9pt,fill:blue,weight:"bold")[■ 同じ配置でGCなし],
 text(size:9pt,fill:orange,weight:"bold")[■ 提案法でGCあり])
#v(7pt)
#for row in data.bars {
 bar(row.at(0),row.at(1),.17)
 v(3pt)
 bar("",row.at(2),.17,hot:true)
 v(7pt)
}
#cap[表1　各8条件の集計　／　右2列は各基準に対する時間短縮率]
#tab((1.7fr,.72fr,.8fr,.78fr,1.04fr,.88fr),("モデル / 実装","時間短縮","3指標改善","差≥1","対GCなし","対逐次"),data.summary,sz:9pt,dx:3pt,dy:5pt,highlight:(1,2,3),negative:true)
#note[「差≥1」は、L2が1ポイント以上上昇し、読み出しと時間が各1%以上減った条件数。微差を除く参考集計で、統計的有意性を表さない。短縮率は時間比の幾何平均から算出。負値は遅延。Marian 1024は標準設定を変更した追加実験。]
#bold[範囲]　実データから得たスコアのGPU処理を測った。音声や文章の入力から生成完了までの時間は測定していない。CT2の3例には共通の実装を使った。

#part("02","測定対象")
#heading(level:1)[公開データから256行の入力を作る]
正解文の直前までをモデルに与え、次のトークンの候補ごとにスコアを得た。各モデルの先頭256位置を採用した。トークンの境界はモデルごとに異なる。
#tab((1.32fr,2.05fr,.7fr,.84fr),("モデル","参照データと使用量","語彙数","平均損失"),(
 ("Whisper tiny.en","LibriSpeech 小規模版・音声9件","51,864","0.67947"),
 ("OPUS-MT en-de","Multi30K・英独対訳15組","58,101","1.10652"),
 ("SmolLM2-135M","WikiText-2 raw・先頭257トークン","49,152","3.20167"),
 ("Qwen2.5-0.5B","WikiText-2 raw・先頭257トークン","151,936","2.84807")
),sz:9.3pt,dx:3pt,dy:7pt)
#note[音声は公開の短い検証用サブセット、対訳はtest_2016_flickr、文章はtestを使用。最後の音声・対訳は必要分のみ。平均損失は入力を照合するための値で、モデルの精度比較には使わない。]
#sub[どこからどこまでを計測したか]
#grid(columns:(1fr,14pt,1fr,14pt,1fr),align:center+horizon,
 block(width:100%,fill:wash,inset:9pt)[#align(center)[#bold[事前の入力作成] \ #text(size:9pt)[CPUでモデルを実行 \ スコアをGPUに転送]]],[→],
 block(width:100%,fill:pale,inset:9pt)[#align(center)[#bold[公開CUDA関数] \ #text(size:9pt)[各行のスコアを \ 確率か対数確率に変換]]],[→],
 block(width:100%,fill:pale,inset:9pt)[#align(center)[#bold[共通の後続処理] \ #text(size:9pt)[正解IDを参照し \ 負の対数確率を出力]]])
#note[橙色が計測区間。横方向の矢印はデータ依存。行のグループごとに独立な2タスクの鎖を作る。各鎖は同じストリームで実行し、最後の鎖が終わるまでを測る。]
#sub[同一入力で公開カーネルの実装を比較する]
#tab((1.15fr,1.63fr,1.15fr,1fr),("公開実装","対象モデル","スレッド / ブロック","常駐上限 / SM"),(
 ("CT2","Whisper・OPUS・SmolLM2","1,024","2ブロック"),
 ("Marian 標準","OPUS","512","4ブロック"),
 ("Marian 変更","OPUS","1,024","2ブロック"),
 ("llama.cpp / GGML","SmolLM2","1,024","1ブロック"),
 ("llama.cpp / GGML","Qwen","1,024","2ブロック")
),sz:8.85pt,dx:3pt,dy:5pt)
#note[公開関数の本体を取り出し、型定義と起動側を実験用に用意した。正解を採点する後続処理は共通の自作関数。GGMLは1行1ブロックに固定し、Qwenの16行でも協調起動へ切り替えない。]
#bold[照合結果]　全784通りで各行の全出力と全損失が同じ関数の分割前の出力に一致した。CPU倍精度計算との損失の最大絶対誤差は1.48×10⁻⁶未満だった。

#part("03","第1段階　GCの効果")
#heading(level:1)[配置と投入順を固定して、SM配分だけを変える]
#effect(data.examples,hi:(1,2,3))
#note[表2　前回と同じ128＋64＋64行。各列はGCなし → 提案配置でGCあり。L2はヒットセクタ数を全参照セクタ数で割った値。DRAMは読み出しのみ。1 MB＝10⁶バイト。]
#sub[CT2の3モデルで、時間差は繰り返し観測できた]
#tab((1.25fr,1.98fr,1.98fr,.77fr),("モデル / 実装","GCなし (ms)","GCあり (ms)","短縮回数"),data.interval,sz:8.85pt,dy:7pt,dx:3pt)
#note[左から第1四分位数・中央値・第3四分位数。各ラウンド内でGCありの時間がGCなしを下回った回数を示す。101回は同じ入力の繰り返しであり、異なる101件の入力ではない。]
#sub[分割を192＋64行にすると、読み出しの差が大きい]
#effect(data.boldcase)
CT2は最大値、指数の和、正規化した出力を求めるために同じ行を繰り返し読む。192＋64行では48 SMと16 SMに分け、残る50 SMに仕事を置かない。常駐上限は合計128行となり、同時に使う範囲が狭くなる。後の読み出しまで入力がL2に残りやすくなる、という説明と整合する。
#call[ヒット率から時間短縮の寄与率までは求められない][
同じ英独翻訳でも、Marian標準では128＋64＋64行で読み出しが減っても時間が延びた。SM制限は並列性にも影響する。ヒット率は範囲全体の値であり、どの行が再利用されたかや、待ち時間の内訳までは特定できない。]

#part("04","第2段階　配置とSM配分")
#heading(level:1)[L2に残す量と処理の回数を一緒に考える]
GCでSMを絞ると、同時に読む行数が減る一方で、全行を処理するまでに必要な回数が増える。そこで、L2容量を少し超えても回数を減らせる配置を候補に残す。
#sub[事前の時間測定を使わずに割当てを決める]
#bold[1　依存する処理を組にする。]　DAGの直接依存をデータ共有の近似とし、確率計算とその結果を読む採点を同じストリームに置く。行数が多い鎖から配置し、使用ストリーム数を2〜5本の範囲で変える。

#bold[2　配置とSM数の組を列挙する。]　H100 PCIeの114 SMを分ける。明示指定は8 SM単位とし、端数を含む1群にはドライバの残余を使う。残余に仕事を置かない案も含め、各群のSM数を実機で照合した。

#bold[3　各回の入出力量を見積もる。]　1回に処理できる行数は各群のSM数と1 SM当たりの常駐ブロック上限の積とする。各群の同じ回の処理行数を合算し、語彙数と8バイト（FP32の入力と出力）を掛けて Dₜ とする。L2容量 C は50 MiB。
#call[評価値が最小の組を採用][
#align(center)[#bold[Σₜ max(1, Dₜ / C) ＋ max(0, maxₜ Dₜ / C − 1)]]
左の項は処理回数と各回の容量超過、右の項は最も大きな超過を評価する。Dₜ は処理量の近似であり、実際のL2占有量や所要時間を直接表さない。]
#cap[表3　Whisper・128＋64＋64行　／　L2と時間の最適値が異なる例]
#tab((1.12fr,.72fr,.74fr,.62fr,.86fr,1.03fr,.94fr),("方式","所属先","SM数","回数","L2","読出 (MB)","時間 (ms)"),data.detail,highlight:(4,),sz:9.2pt,dy:6pt)
#note[所属先は各鎖のストリーム番号。提案法は128行を32 SMの群に、64行ずつの2本を82 SMの群に置く。「回数」は最も長い群の予測値。]
容量厳守法はL2ヒット率が最も高いが、処理は推定3回に分かれる。提案法は推定2回に抑え、読み出しが少し増えても完了時間を18.76%短縮した。

#part("05","第2段階　既存手法との比較")
#heading(level:1)[どの比較法に対して時間を短縮できたか]
#cap[表4　各手法を基準にした提案法の時間短縮率　／　各8分割の幾何平均から算出]
#tab((1.37fr,1fr,1fr,1fr,1.19fr,1.45fr),("基準","Whisper","OPUS","SmolLM2","Marian 1024","短縮 / 同一 / 遅延"),data.method,sz:9.1pt,dx:3pt,dy:6pt,highlight:(8,9,10))
#note[最初の3列はCT2、4列目はOPUSをMarianの変更設定で処理。最右列はCT2の計24条件。所属先・SM配分・残余が一致する計画は時間比1とし、勝敗に数えない。短縮率＝100 ×（1 − 提案時間 / 基準時間 の幾何平均）。負値は提案法が遅い。]
#sub[比較法ごとに何を変えたか]
#bold[GCなしの4方式]　逐次、2本へ交互配置、独立な根ごとに親のストリームを引き継ぐGrCUDAの規則、提案配置からGCだけを外す対照を用意した。

#bold[GCありの比較方式]　均等配分と行数比例のほか、最長側へ資源を追加するCPA、予測終了が最も早い群を選ぶHEFT、長い鎖を負荷の小さい群に置くLPTを移植した。容量厳守法は各群の最大処理量の和をL2容量内に制限する。

#bold[提案式の構成要素]　処理回数だけを最小化、全SM使用に限定、回数と最大処理量だけを評価する3案を比較した。各方式の定義と同点時の選択は前回と共通。
#call[この実験で残った課題][
CT2では容量厳守法に対して16条件で短縮し、6条件は同一、2条件で遅延した。ピーク評価と提案法は24条件すべてで同一。各回の超過を個別に評価する効果は、この入力集合では確認できない。]

#part("06","効果の境界")
#heading(level:1)[同じ入力でも実装と分割で効果が変わる]
#cap[表5　同じ配置のGCなしに対する短縮率（%）　／　負値は時間の増加]
#tab((.38fr,1.62fr,.75fr,.75fr,.75fr,.75fr,.75fr,.75fr,.75fr),("ID","行数の内訳","音声","翻訳","文章","M512","M1024","G小","G大"),data.matrix,sz:9.05pt,dy:6pt,dx:3pt,highlight:(3,))
#note[音声・翻訳・文章はCT2のWhisper・OPUS・SmolLM2。MはMarianのスレッド数。G小はGGMLのSmolLM2、G大はQwen。各列は同じ入力を8通りに分け直したもので、独立標本ではない。]
#sub[GCの制限が不利になった3つの場面]
#bold[均等な4分割]　CT2のFでは、各群が同じ長さの鎖を2本ずつ受け持つ。3モデルともL2ヒット率は上がったが、読み出し量の変化は0.03 MB未満で、時間は1.64〜2.12%増えた。

#bold[同じ翻訳入力でスレッド数を変更]　BでMarian標準は24＋8 SM、変更後は48＋16 SMを選んだ。前者では48.77%遅く、後者では3.53%速い。常駐上限も割当ても変わるため、スレッド数だけの効果には分解できない。

#bold[語彙の大きいQwen]　Cでは提案法が32 SMだけを使用し、読み出しが約44 MB減っても時間は約1.5倍になった。SmolLM2のGGMLは共有メモリを1ブロック当たり196,736バイト使い、もともと1 SM当たり1ブロックが上限だった。
#cap[表6　同じGCを使う比較法に対する短縮率　／　各8分割]
#tab((1.7fr,1fr,1fr,1fr,1fr,1fr),("モデル / 実装","CPA","HEFT","LPT","容量厳守","ピーク評価"),data.controls,sz:8.85pt,dx:3pt,dy:5pt,highlight:(1,2,3))
#note[容量厳守法を上回っても、同じ配置のGCなしに負ける場合がある。例としてQwenでは対容量厳守で34.02%短縮した一方、対GCなしで55.85%遅くなった。]

#let allrows(title,rows) = {
 cap(title)
 tab((.37fr,1.21fr,1.35fr,1.52fr,1.62fr,.77fr,.5fr),("ID","SM数","L2 (%)","DRAM読出 (MB)","完了時間 (ms)","短縮率","一致"),rows,sz:8.45pt,dy:3.75pt,dx:2pt,highlight:(3,))
}
#let guide = [左からGCなし → GCあり。SM数は提案法で仕事を置いた群のみ。右端は3組の計測でL2上昇と読み出し減が同時に起きた回数。行数の内訳は表5を参照。]
#part("07","全測定値　1 / 2")
#heading(level:1)[CTranslate2の24条件]
#note[#guide]
#allrows("音声認識　／　Whisper tiny.en",data.wh)
#allrows("英独翻訳　／　OPUS-MT en-de",data.tm)
#allrows("次トークン予測　／　SmolLM2-135M",data.tl)
#note[中央値で3指標が改善した #data.counts.at(0) 条件のうち、#data.counts.at(2) 条件で3組ともカウンタが改善した。微差を除く表1の基準でも #data.counts.at(1) 条件が残った。橙色は共通の比較例C。]
#part("08","全測定値　2 / 2")
#heading(level:1)[Marianとllama.cppの32条件]
#note[#guide]
#allrows("OPUS-MT　／　Marian 標準 512スレッド",data.mt)
#allrows("OPUS-MT　／　Marian 変更 1,024スレッド",data.mx)
#allrows("SmolLM2-135M　／　GGML",data.lm)
#allrows("Qwen2.5-0.5B　／　GGML",data.qw)

#part("09","追加対照　分割前との比較")
#heading(level:1)[256行を一括処理できる場合にも速いか]
ここまでの逐次実行は、各鎖の計算を1本のストリームに順に投入している。別の基準として、全行をまとめて確率計算1回と採点1回で処理する方法を追加した。入力、精度、出力内容を揃え、3方式を同じラウンドで改めて測定した。
#cap[表7　左の時間3列は分割Cの比較、右の短縮率と短縮数は8条件の集計]
#tab((1.73fr,.81fr,.82fr,.77fr,.98fr,.96fr,.69fr),("モデル / 実装","一括","GCなし","提案法","対一括","対GCなし","短縮数"),data.control,sz:8.85pt,dx:3pt,dy:7pt,highlight:(1,2,3))
#note[時間の単位はms。分割Cは128＋64＋64行。「短縮数」は一括実行を上回った条件数。一括実行は毎条件で同じ256行を測り直した。異なる8種類の一括入力を使ったわけではない。]
#sub[3種類の基準で確かめられること]
#bold[一括実行]　全行が揃うまで待てる場合の対照。分割の仕方、起動回数、ストリーム数も変わる。ここでの差には分割そのものの効果が含まれる。

#bold[逐次実行]　分割を固定し、同じ鎖を順に実行した場合との比較。複数ストリームの効果も含むため、GC単独の効果は分離できない。

#bold[同じ配置でGCなし]　同じ鎖を同じストリームに同じ順序で投入する。GCを有効にしてSM群を割り当てる効果を確認するには、この比較を使う。
#call[CT2の3モデルでは一括実行も上回った][
再測定では全24条件で提案法の中央値が一括実行より短かった。一方で、均等4分割のFはGCなしのほうが速かった。一括実行を上回ることだけを根拠に、GCが効いたとは判断できない。]
#note[追加対照は10回のウォームアップ後に3方式を毎回並べ替えて各101回実行した。主実験とは別の測定で、測定値を混ぜていない。計16,968回。カウンタの再取得は行っていない。]

#part("10","測定方法と参照先")
#heading(level:1)[測定値の読み方と再現方法]
#sub[時間とカウンタを別に測る]
NVIDIA H100 PCIe 1台、CUDA 13.1、Nsight Compute 2025.4.1を使用。7設定 × 8分割 × 14方式を実行し、各10回のウォームアップ後に方式の順を毎回シャッフルして各101回、計79,184回測定した。時間はCUDAイベントで開始から全ストリームの完了までを取り、中央値を比較した。

プロファイラではApplication Range Replayを使い、同じGPU区間を3回ずつ計測した。GCなし・提案法は全56条件、容量厳守・LPTはCT2の3設定とMarianの変更設定で測定し、合計528区間となった。クロック固定とキャッシュの強制初期化は行っていない。L2ヒット率とDRAM読み出し量は指標ごとに中央値を取った。
#call[実用上の前提][
モデルの推論、データ転送、CPU探索、GC作成は時間に含めていない。WhisperのCで全方式の計画作成に約0.92 msかかり、GPU処理1回の短縮は約0.010 msだった。毎回探索する運用の効果は未確認であり、同じ形状で計画を再利用する想定である。]
#sub[公開実装・入力・比較規則]
#let ref(url,s) = linktext(url,s)
#text(size:10pt)[
CUDA関数　#ref("https://github.com/OpenNMT/CTranslate2/blob/b3c82e9855f491bbe26ed04cbca8facf4609dfc3/src/ops/softmax_gpu.cu","CTranslate2")　/　#ref("https://github.com/marian-nmt/marian-dev/blob/c9f287db75b4ed27979717ff0cf543000e2e5b2e/src/tensors/gpu/tensor_operators.cu","Marian")　/　#ref("https://github.com/ggml-org/llama.cpp/blob/8ea3a8cca4b68d767486c86d16d291d6884ffcd3/ggml/src/ggml-cuda/softmax.cu","llama.cpp")　/　#ref("https://docs.nvidia.com/cuda/cuda-programming-guide/04-special-topics/green-contexts.html","Green Contexts")

モデル　#ref("https://huggingface.co/openai/whisper-tiny.en","Whisper tiny.en")　/　#ref("https://huggingface.co/Helsinki-NLP/opus-mt-en-de","OPUS-MT")　/　#ref("https://huggingface.co/HuggingFaceTB/SmolLM2-135M","SmolLM2")　/　#ref("https://huggingface.co/Qwen/Qwen2.5-0.5B","Qwen2.5")

データ　#ref("https://huggingface.co/datasets/hf-internal-testing/librispeech_asr_dummy","LibriSpeech 小規模版")　/　#ref("https://github.com/multi30k/dataset","Multi30K")　/　#ref("https://huggingface.co/datasets/Salesforce/wikitext","WikiText")

比較規則　#ref("https://doi.org/10.1145/3719276.3725199","GrCUDA")　/　#ref("https://doi.org/10.1109/ICPP.2001.952048","CPA")　/　#ref("https://doi.org/10.1109/71.993206","HEFT")　/　#ref("https://fanchung.ucsd.edu/ron/papers/69_02_multiprocessing.pdf","LPT")　/　#ref("https://www.cs.cmu.edu/~blelloch/papers/SBFGK14.pdf","Space-Bounded Schedulers")
]
#note[比較論文から規則を取り出して独立な鎖と固定SM群に適用した。原論文の実装との直接対決ではない。再現手順と出典の固定版は gc_l2_study/applications/README.md に記載した。]
#sub[測定記録の対応]
#text(size:10pt)[effects.csv はGCの有無、aggregate.csv は比較方式別の集計、results.csv は全配置と時間、counters.csv はセクタ数と読み出しバイト数、controls.csv は一括実行との比較を収録。元の計測記録は measurements.zip と control_times.csv から再集計できる。]
