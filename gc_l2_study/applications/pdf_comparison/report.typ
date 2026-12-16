#let data = json(bytes(sys.inputs.tables))
#let ink = rgb("#142f46")
#let blue = rgb("#466f8d")
#let sea = rgb("#006966")
#let orange = rgb("#ae440d")
#let pale = rgb("#fff0df")
#let grey = rgb("#465e72")
#let wash = rgb("#f1f6f8")
#set document(title: "共有・半分を公開アプリケーションの出力処理で検証", description: "H100 PCIe上の公開CUDAカーネルで、GC自体の効果とスケジューリング手法の差を分析する。")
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
  #text(size:8.4pt,fill:grey)[Green Contexts　 /　 共有・半分と公開アプリケーション] #h(1fr)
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
 text(size:10pt,weight:"bold",fill:if hot{orange}else{ink})[#v ms])
#let stripe(items,denom)=block(inset:(x:4pt,y:4pt),width:100%)[
 #for (i,row) in items.enumerate(){bar(row.first(),row.last(),denom,hot:i==items.len() - 1);if i < items.len() - 1{v(6pt)}}
]
#let linktext(url,name) = link(url,text(fill:sea,weight:"bold",name))
#part("01","結論　／　指定資料と同じ7設定・8分割")
#heading(level:1)[音声認識・翻訳・文章評価で「共有・半分」を検証]
依存グラフからタスクの配置を決め、先頭を通常ストリーム、残りを1つのGreen Context（GC）に置いた。H100 PCIeで補助全体の上限を56 SMに固定した。入力は指定資料 gc_applications_report.pdf と同じ4モデル・256行の出力スコアを使用した。
#call[CT2ではGCなしに対して3指標が平均で改善][
CTranslate2（CT2）の24条件では、平均L2ヒット率が #data.CT2.delta ポイント上がり、DRAM読み出し量が #data.CT2.dram 減少、GPU時間が #data.CT2.time 短縮した。3指標が同じ条件で改善したのは15件。指定資料の旧提案法より時間は4.63%長かった。]
#cap[表1　共有・半分の効果　／　同じ配置・投入順のGCなしが基準]
#tab((1.57fr,.97fr,.96fr,1.02fr,.82fr,.9fr,.78fr),("モデル / 実装","L2差 (pt)","読出減","時間短縮","短縮数","3指標","差≥1"),data.summary,highlight:(1,2,3,5),sz:9.25pt,dy:7.5pt,dx:3pt)
#note[橙は平均で3指標が改善した設定。「3指標」はL2上昇・DRAM読出減・時間短縮が揃った条件数。「差≥1」はL2が1ポイント以上上がり、読み出しと時間が各1%以上減った件数。削減率・短縮率の負値は増加を示す。]
#cap[図1　CT2の24条件におけるGPU時間の幾何平均　／　短いほど速い]
#stripe(data.bars,.17)
#note[GrCUDAは今回の共有・半分と同じ配置でGCを使わない規則。旧提案法は指定資料で提案されていた配置とSM数の同時探索。対象は公開CUDAカーネルによる確率変換と正解の採点で、推論全体は未測定。]
#note[全7設定では、3指標が改善したのは #data.all.triple 条件。GCなしより時間が1.37%長く、全実装に共通する高速化は確認できなかった。]

#part("02","実験設計　／　前回の比較条件を再現")
#heading(level:1)[GCの効果を何と比べるか]
#cap[表2　参照入力と実装　／　各モデルの先頭256位置を採点]
#tab((1.45fr,1.55fr,.82fr,1.3fr),("モデル","データ","語彙数","実装"),(("Whisper tiny.en","LibriSpeech 音声9件","51,864","CT2"),("OPUS-MT en-de","Multi30K 英独15組","58,101","CT2 / Marian"),("SmolLM2-135M","WikiText-2","49,152","CT2 / GGML"),("Qwen2.5-0.5B","WikiText-2","151,936","GGML")),sz:9.5pt)
#note[CT2は1,024スレッド。Marianは標準512と変更版1,024を分けた。llama.cppのGGMLは小がSmolLM2、大がQwen2.5。いずれも公開関数本体を抽出し、共通の採点関数と実験用の起動処理を組み合わせた。]
#sub[今回の基準はGrCUDA規則の配置]
指定資料の「同配置GCなし」は旧提案法に合わせた配置である。今回の共有・半分とは配置が異なる場合がある。全56条件で共有・半分と同じ所属・投入順になることを照合したGrCUDA規則を主な対照とした。
#call[例　分割Cは128行・64行・64行の3本][
共有・半分は128行を通常側に置き、64行の2本で同じ56 SMを共有する。GCなしでは3本とも通常ストリームで処理する。一方、旧提案法のWhisperでは128行を32 SMに置き、残り2本は同じ82 SMのストリームで順に処理する。]
#sub[配分の決定]
依存グラフの幅に応じて2〜5本のストリームを使用する。補助側は8 SM単位で全体の半分を切り下げ、8 × floor(114 ÷ 8 ÷ 2) ＝ 56 SMに固定。通常側は全114 SMを利用でき、GCの範囲とも重なる。各補助が56 SMずつ確保する仕組みではない。
#note[共有・半分の決定には行数・最大常駐ブロック数・計測値を使わない。旧提案法などの再現に必要な行数と常駐上限は、それぞれの元の規則だけに渡した。]

#call[補助が2〜4本で実際にGCを共有する分割C〜F][CT2では #data.multi.faster 条件で速く、時間が #data.multi.time 短縮した。L2は #data.multi.delta ポイント上がったが、DRAM読出減は #data.multi.dram にとどまった。3指標が揃ったのは #data.multi.triple 条件。]

#part("03","具体例　／　分割Hの追加確認")
#heading(level:1)[160行＋96行で同じ傾向が繰り返し出るか]
160行の確率変換と採点を通常ストリームで、96行を補助ストリームで実行。元の入力のまま全設定を再測定した。この分割では補助は1本なので、複数の補助が同じGCを使う効果は切り分けられない。
#cap[表3　主実験の分割H　／　同じ配置のGCなし → 共有・半分]
#tab((1.53fr,1.52fr,1.7fr,1.68fr,.94fr,.64fr),("設定","L2 (%)","読出 (MB)","時間 (ms)","短縮率","一致"),data.H,highlight:(1,2,3,5),sz:8.75pt,dy:7pt,dx:1.9pt)
#note[橙は3指標の中央値が改善した設定。「一致」は3組のNsight Compute計測で同じ回のL2上昇と読出減が揃った回数。時間はプロファイラを外した101回の中央値。]
#cap[表4　分割Hだけを別プロセスで5回再測定　／　主実験とは別集計]
#tab((1.55fr,1fr,1fr,1.05fr,.87fr,.86fr),("設定","L2差 (pt)","読出減","時間短縮","3指標","差≥1"),data.follow,sz:9.4pt,dy:6.5pt)
#note[主実験の途中で注目したHを追加測定した。同一データ、同一GPU上で2方式に絞り、各回で時間101試行とカウンタ3回を計測。表は各回の変化量の中央値と改善した回数。未知の入力に対する検証とは区別する。]
#call[5回とも3指標が改善した設定][
OPUS-MTのCT2版とMarian 1024版、SmolLM2のCT2版で5回とも改善した。Whisperでは読み出し量の変化にばらつきがあり、3回にとどまった。]

#part("04","手法間比較　／　指定資料の全方式と一括処理")
#heading(level:1)[どの比較法より短時間で完了したか]
#cap[表5　各行を基準とした共有・半分の時間短縮率 (%)　／　各設定8分割]
#tab((1.5fr,1fr,1fr,1fr,1fr,1fr,1fr,1fr,1fr),("基準","音声","翻訳","文章","M512","M1024","G小","G大","CT2計"),data.matrix,highlight:(3,14),sz:8.8pt,dy:6.7pt,dx:2pt)
#note[音声・翻訳・文章はCT2のWhisper、OPUS-MT、SmolLM2。MはMarian、GはGGML。右端はCT2の24条件。橙は同じ配置のGCなしと旧提案法。負値は共有・半分のほうが遅い。]
#sub[2つの比較は違う問いに答える]
CT2では同じ配置のGCなしより6.13%短縮した。旧提案法と比べると4.63%長く、個別の24条件で上回ったのは4件だった。旧提案法はストリーム数・担当・SM数を同時に変えられる。CT2での時間は旧提案法が優位だった。
#v(4pt)
全56条件の幾何平均では共有・半分が旧提案法より5.77%速い。短縮したのは26件で、L2上昇と読み出し減少も伴ったのは2件に限られた。平均L2は7.93ポイント下がり、読み出し量は23.50%増えた。
#note[元資料で比較したルールを同じ実装で再実行した。GrCUDA、CPA、HEFT、LPTなどは対象の独立な処理列に適用した比較規則で、論文の実装や各ランタイム全体を実行した結果とは異なる。]

#part("05","要因の確認　／　CT2の24条件")
#heading(level:1)[L2が改善した比較と、時間だけが縮んだ比較]
#cap[表6　各方式に対する共有・半分の変化　／　CT2の3モデルを集計]
#tab((1.5fr,1.01fr,.97fr,1fr,1fr,.9fr,.9fr),("基準","基準 ms","差 (pt)","読出減","時間短縮","短縮数","3指標"),data.ct2,highlight:(3,14),sz:8.95pt,dy:6.2pt,dx:2.2pt)
#note[基準の時間は各条件の中央値の幾何平均。差はL2ヒット率の変化。参考値としてH100上の同一実行区間で全方式のカウンタを取り直した。]
#sub[どこまで主張できるか]
CT2の確率変換では、最大値、指数の和、正規化のために同じ行を繰り返し読む。補助側で同時に触れる行を制限すると、再読込までデータがL2に残るという仮説と整合する。GCなしに対して3指標が改善したのは15件。時間が短縮した21件全てで読み出しが減ったわけではない。
#v(4pt)
HEFTと比べた場合、時間は5.02%短縮しても平均L2は2.67ポイント低下した。カウンタは区間全体の値であり、短縮時間の何割をL2に帰属できるかは特定できない。

#part("06","全測定値　／　CT2の24条件")
#heading(level:1)[音声認識・英独翻訳・次トークン予測]
#let series(item,dy:5pt,sz:9pt) = {
 cap(item.title)
 tab((.41fr,1.53fr,1.66fr,1.72fr,.88fr,.63fr,.73fr),("ID","L2 (%)","読出 (MB)","時間 (ms)","短縮率","一致","勝数"),item.rows,highlight:item.marks,sz:sz,dy:dy,dx:2pt)
}
#note[左からGCなし → 共有・半分。橙は差≥1を満たした条件。「一致」は3組のカウンタでL2上昇と読出減が同時に生じた回数。「勝数」は同じラウンドで共有・半分が速かった回数（101回中）。]
#for item in data.details.slice(0,3){series(item,dy:4.25pt,sz:9.2pt)}
#note[行分割の内訳は8ページに記載。判定は全て丸め前の値で行った。]

#part("07","全測定値　／　MarianとGGMLの32条件")
#heading(level:1)[同じ公開モデルでも実装ごとに効果が異なる]
#note[表の読み方は6ページと同じ。上からOPUS-MT標準、OPUS-MT変更版、SmolLM2、Qwen2.5。]
#for item in data.details.slice(3){series(item,dy:2.8pt,sz:8.7pt)}

#part("08","分割と検証方法　／　再現に必要な情報")
#heading(level:1)[同じ入力を8通りに分け、全実装で照合した]
#cap[表7　同じ配置のGCなしに対する共有・半分の時間短縮率 (%) ]
#tab((.36fr,1.7fr,.84fr,.84fr,.84fr,.84fr,.84fr,.84fr,.84fr),("ID","行数","音声","翻訳","文章","M512","M1024","G小","G大"),data.layout,sz:8.4pt,dy:6pt,dx:1.5pt,highlight:(8,))
#note[Hは追加で5回確認した分割。GではCT2の3設定全てで時間が伸びた。各モデルで同じ256行の分割を変えたため、56個の独立なデータセットではない。]
#sub[測定の再現と整合性]
H100 PCIe、CUDA 13.1、Nsight Compute 2025.4.1を使用。上流35ファイルのハッシュと抽出したCUDA関数、4モデルの入力を照合した。元の14方式の全784計画で、行数・ストリーム所属・投入順・SM配分などが元の記録に一致した。
#v(4pt)
共有・半分と一括処理を加えた896計画のうち、等しい実行内容をまとめた567通りで全出力を分割前と照合した。各方式10回の準備実行後、順序を入れ替えながら101回測定し、開始から最終完了までのCUDAイベント時間の中央値を用いた。GC作成・破棄、計画の計算、転送、モデル推論は除外した。
#v(4pt)
別にapp-rangeで各3回、計1,701区間を計測。L2はヒットセクタ数をヒットとミスの合計で割った率、DRAMは読み出しバイト数を100万で割ったMB。各指標の中央値を求め、L2差は算術平均、削減率は比較元に対する比の幾何平均を1から引いた百分率とした。
#note[実験記録と再現手順は gc_l2_study/applications/pdf_comparison/ に格納。公開モデル、入力、カーネルの固定版と出典は上位の applications/README.md に記載。]
