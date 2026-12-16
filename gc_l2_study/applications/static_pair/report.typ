#let data = json(bytes(sys.inputs.tables))
#let ink = rgb("#142f46")
#let blue = rgb("#466f8d")
#let sea = rgb("#006966")
#let orange = rgb("#ae440d")
#let pale = rgb("#fff0df")
#let grey = rgb("#465e72")
#let wash = rgb("#f1f6f8")
#set document(title: "GPUスケジューラ単体と共有GCの比較", description: "事前計測を使わずに配分を決め、H100 PCIeでGC自体の効果とスケジューリング手法の差を分析する。")
#set text(font: ("Noto Sans CJK JP", "DejaVu Sans"),lang:"ja",size:12.3pt,fill:ink)
#set par(leading:.88em,spacing:.83em,justify:false)
#set page(paper:"a4",margin:(x:18mm,top:23mm,bottom:21mm),
 header:context [
  #set text(size:8.3pt,fill:grey)
  #text(weight:"bold",fill:sea)[単一GPUの静的スケジューリング] #h(6pt) / #h(6pt) 追加実験 #h(1fr) H100 PCIe #h(5pt) ・ #h(5pt) 事前計測なし
  #v(3pt)
  #line(length:100%,stroke:0.65pt+rgb("#bed0db"))
 ], footer:context [
  #line(length:100%,stroke:0.6pt+rgb("#bed0db"))
  #v(3pt)
  #text(size:8.4pt,fill:grey)[Green Contexts　 /　 既存配置と共有GCの比較] #h(1fr)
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
#let tab(cols,headers,rows,aligns:auto,highlight:(),sz:9.7pt,dy:7pt,dx:4pt,negative:false,losses:false,fastest:false) = {
 set text(size:sz)
 set par(leading:.58em)
 let n=cols.len()
 let pos=if aligns==auto { (left,) + (right,)*(n - 1) } else {aligns}
 table(columns:cols,align:pos.map(a=>a+horizon),inset:(x:dx,y:dy),stroke:(rest:none,bottom:.48pt+border),
 fill:(x,y)=>if y==0 {ink} else if highlight.contains(y){pale} else if calc.even(y){wash} else {white},
 ..headers.map(a=>text(fill:white,weight:"bold",a)),
 ..rows.enumerate().map(((i,r))=>r.enumerate().map(((j,a))=>{
  if fastest and j>0 and float(a)==calc.min(..r.slice(1).map(float)){bold(a,c:sea)}
  else if ((negative and j==n - 1) or (losses and j>0)) and str(a).starts-with("−"){text(fill:rgb("#9a2f31"),weight:"bold",a)}
  else if highlight.contains(i+1){bold(a,c:orange)} else {a}
 })).flatten())
}
#let bar(v,denom,hot:false)=grid(columns:(1fr,58pt),gutter:7pt,align:(left+horizon,right+horizon),
 block(height:10pt,width:100%,fill:wash)[#block(height:10pt,width:(float(v)/denom)*100%,fill:if hot{orange}else{blue})],
 text(size:9pt,weight:"bold",fill:if hot{orange}else{ink})[#v ms])
#part("01","主要結果")
#heading(level:1)[共有GCの追加でGPU時間は短くなるか]
既存のGPUスケジューラが決めたタスク配置と投入順を固定した。補助ストリームにだけ Green Context（GC）を適用し、まとめて56 SMに制限した。
#call[CTranslate2（CT2）の出力処理で #data.CT2.speed 短縮][
48条件の平均でL2ヒット率は #data.CT2.l2 ポイント上昇し、DRAM読み出し量は #data.CT2.dram 減った。3指標が同時に改善したのは #data.CT2.three 条件。画像処理・機械学習・光フローでは、いずれもGPU時間が延びた。]
#cap[表1　スケジューラ単体（A）から共有GC追加（B）への変化]
#tab((1.33fr,.88fr,.88fr,.88fr,.94fr,1fr),("対象","A (ms)","B (ms)","L2差 (pt)","読出減","時間短縮"),data.summary,highlight:(1,),negative:true,sz:9.6pt,dy:7pt)
#note[全7設定はCT2の3設定を含む出力処理112条件。時間と読出量は幾何平均、L2は算術平均。短縮率が負のときは低速化。GC作成・破棄を除いた、全ストリーム完了までの時間を示す。]
#cap[図1　CT2のGPU時間　／　各16分割の幾何平均、短いほど速い]
#let limit=calc.max(..data.bars.map(r=>float(r.at(1))))*1.07
#for row in data.bars {
  grid(columns:(95pt,1fr),gutter:8pt,align:horizon,text(size:10pt,weight:"bold",row.at(0)),[
   #bar(row.at(1),limit)
   #v(3pt)
   #bar(row.at(2),limit,hot:true)])
  v(6pt)
}
#note[#bold[■ 単体（A）] #h(14pt) #bold(c:orange)[■ 共有GC（B）]　全て同じゼロ起点。モデル推論のうち確率変換と採点だけを測った。推論全体の短縮率は未測定。]

#call[全設定ではわずかに低速化][
全112条件中59条件で時間が短くなった一方、GGMLの2設定では全32条件で延びた。全体ではL2が1.68ポイント上昇しても、時間は0.60%延びた。]

#part("02","アルゴリズムと対照条件")
#heading(level:1)[配置を固定し、SM制限だけを変える]
#sub[1　既存スケジューラで処理列を作る]
各段のタスク数の最大値をストリーム数とし、上限を5本とする。実行可能なタスクをID順に選び、親のないタスクは順番に各ストリームへ割り当てる。子は最小IDの親を引き継ぐ。別ストリームにある親の完了はイベントで待つ。
#sub[2　通常ストリームの担当と共有SM数を決める]
各タスクの残り段数を、終端で1、それ以外で「子の最大値＋1」とする。各処理列の最大値を重要度とし、最長の列と通常側の列の番号だけを交換する。同点は元の番号が小さい列を優先する。
#call[H100 PCIe　／　総数114 SM、指定単位8 SM][
補助側のSM数は #bold[8 × floor(114 ÷ 2 ÷ 8) = 56]。stream 1以降は1個のGCを共有する。stream 0は引き続き全114 SMを使える。両者の実行範囲は重なり、通常側への58 SMの専有保証はない。]
#cap[表2　重要度による担当変更とGC追加を切り分ける4方式]
#tab((1.05fr,1.5fr,1.5fr),("方式","stream 0の担当","補助ストリーム"),
(("A　単体","既存の処理列0","全て通常"),("B　GC追加","既存の処理列0","合計56 SMを共有"),("C　担当変更","残り段数が最大の列","全て通常"),("D　両方","残り段数が最大の列","合計56 SMを共有")),highlight:(2,),sz:10pt)
#note[AとB、CとDの各組で配置・投入順・依存待ちが一致する。BとDの差は通常側を選ぶ規則の効果。CはGCなしで番号交換だけの影響を見る対照。CUDAの実行優先度は変更しない。]
#sub[配分前に必要な情報]
タスクIDと依存辺、デバイスの総SM数と指定単位だけを参照する。行数、語彙数、最大常駐ブロック数、事前の時間計測、L2カウンタは使わない。

#call[例　画像処理の3列][
残り段数が順に3、6、4のとき、Bは列0を通常側に置き、列1と2で56 SMを共有する。Dは列1を通常側に置き、列0と2で56 SMを共有する。]

#part("03","モデルの出力処理")
#heading(level:1)[7設定で見る時間短縮とL2の変化]
入力は公開モデルの出力256行。各設定で2〜5本の列に16通りに分けた。各列は確率変換と正解トークンの採点の2段で、全列が同順位になる。したがってAとC、BとDはそれぞれ同一計画である。
#cap[表3　A → B　／　各設定の平均と改善した条件数]
#tab((1.65fr,.85fr,.85fr,.77fr,.9fr,.91fr,.86fr,.83fr),("設定","A (ms)","B (ms)","L2差","読出減","短縮率","短縮数","3指標"),data.output,highlight:(8,),sz:8.6pt,dy:5.4pt,dx:2pt)
#note[L2差はポイント。3指標はL2上昇・DRAM読み出し減・時間短縮を全て満たした条件数。16分割は同じ入力を分け直したもの。独立した16データセットを意味しない。]
#cap[表4　A → B　／　L2ヒット率とDRAM読み出し量の実測値]
#tab((1.18fr,1.38fr,1.44fr),("設定","L2ヒット率","DRAM読出量 (MB)"),data.cache,highlight:(8,),sz:9.3pt,dy:5.5pt)
#note[Whisper tiny.en はLibriSpeech、OPUS-MT英独翻訳はMulti30K、SmolLM2とQwen2.5はWikiText-2を使用。Marianは英独翻訳の512・1024スレッド版、GGMLの小・大はそれぞれSmolLM2・Qwen2.5。]

#call[Marian 512ではメモリ指標と時間が逆方向に変化][
L2率が1.34ポイント上昇し、DRAM読み出しが6.39%減ったが、時間は3.71%延びた。SM制限による並列度の低下が候補だが、この比較だけでは原因を特定できない。]

#part("04","残り段数が異なる3件")
#heading(level:1)[最長の処理列を通常側に置く効果]
画像処理と機械学習はKESCOのCUDA実装と生成入力を使用した。HSOpticalFlowはNVIDIAのサンプル画像2枚から動きを推定する。全ての方式で同じ依存関係を守り、参照実行との出力一致を確認した。
#cap[表5　元のストリーム番号順の重要度とグラフの規模]
#tab((1.28fr,1.91fr,.56fr,.65fr,.65fr),("対象","各列の最大残り段数","列数","タスク","列間辺"),data.branches,sz:9.4pt,dy:5.4pt)
#note[3件とも列1が最長なので、CとDでは列1をstream 0に移す。残り段数には合流後も含め、各タスクの計算量の差は考慮しない。]
#cap[表6　4方式のGPU時間（ms）　／　各行の最短時間を緑字で表示]
#tab((1.26fr,1fr,1fr,1fr,1fr),("対象","A 単体","B GC","C 担当変更","D 両方"),data.dag,fastest:true,sz:9.6pt,dy:5.4pt)
#cap[表7　比較元を変えて求めた時間短縮率]
#tab((1.35fr,1fr,1fr,1.18fr),("比較","画像処理","機械学習","HSOpticalFlow"),data.compare,highlight:(1,),sz:9.5pt,dy:5.4pt)
#cap[表8　既存配置にGCを加えたときのメモリ指標]
#tab((1.18fr,1.27fr,1.55fr,.77fr),("対象","L2率 A → B","読出量 A → B (MB)","時間短縮"),data.detail,negative:true,sz:9.1pt,dy:5.4pt)
#note[画像処理はBからDに替えると改善するがAには届かない。機械学習では担当変更がさらに時間を延ばす。最長の依存列を選ぶだけでは、SM制限でどの列の完了が遅れるかを予測できない。]

#note[光フローのDRAM読出量はAで19,712バイト、Bで27,904バイト。測定3回の範囲はAで7,680〜23,296バイト、Bで17,152〜125,184バイト。小さい値でばらつきが大きく、表1の増加率だけから低速化の原因は判断できない。]
#note[機械学習のA → Bは短縮率−0.64%で、95%区間はゼロを含む。明確な低速化は確認できない。一方、A → Dでは3.11%延び、区間全体が負になった（表11）。]

#part("05","分割ごとの結果")
#heading(level:1)[同じ入力でも分け方で効果が変わる]
#cap[表9　単体に対する共有GCの時間短縮率（%）]
#tab((.55fr,1fr,1fr,1fr,1fr,1fr,1fr,1fr),("分割","Whisper","OPUS","Smol","M 512","M 1024","GGML 小","GGML 大"),data.split,losses:true,sz:9.35pt,dy:5.9pt,dx:3pt)
#note[先頭3列はCT2、MはMarian。同一モデルの出力を16通りに分けた。赤字は共有GCを加えると遅くなる条件。]
#cap[表10　各分割の行数　／　左から順に列0、列1、… に割り当て]
#tab((.52fr,1fr,.52fr,1fr),("分割","各列の行数","分割","各列の行数"),(
 ("A","128 / 128","I","136 / 120"),("B","192 / 64","J","176 / 80"),("C","128 / 64 / 64","K","200 / 56"),("D","112 / 64 / 48 / 32","L","152 / 72 / 32"),("E","96 / 64 / 48 / 32 / 16","M","96 / 88 / 72"),("F","64 / 64 / 64 / 64","N","88 / 72 / 56 / 40"),("G","224 / 32","O","80 / 64 / 48 / 40 / 24"),("H","160 / 96","P","120 / 56 / 40 / 24 / 16")),sz:9.1pt,dy:4.8pt,aligns:(left,left,left,left))
#note[全分割とも元の入力順で先頭列が最大または同率最大。スケジューラは行数で並べ替えない。入力順を変更した場合の効果は今回の集計に含まない。]

#call[同じ4列均等分割（F）での比較][
CT2の3設定では4.7〜6.1%短縮した。同じ分割のGGML 小では53.1%延びた。分割数と依存関係が同じでも、実行するカーネルや入力により効果が変わる。]

#part("06","実験方法と解釈")
#heading(level:1)[測定の範囲と結果のばらつき]
#sub[計画を固定してから測定]
全115条件の配置を先に保存し、同一計画をまとめた236件を実行した。各ラウンド内で方式の順をシャッフルした。出力処理は10回の準備後101回、画像処理と機械学習は3回の準備後21回、光フローは3回の準備後31回を測り、各方式の中央値を用いた。
#cap[表11　段数が異なる3件の時間短縮率と95%信頼区間]
#tab((1.25fr,.72fr,.83fr,1.29fr,.86fr),("対象","比較","短縮率","95% 区間 (%)","短縮回数"),data.interval,sz:9.5pt,dy:5.4pt)
#note[同じラウンドの結果を対にして5,000回復元抽出し、中央値の比から短縮率を再計算した。区間は2.5、97.5パーセンタイル。各入力内の測定のばらつきを表す。]
#sub[GPU時間とカウンタを別に取得]
CUDAイベントで開始から全列完了までを測る。短縮率は 100 × (1 − 比較先時間 ÷ 比較元時間)。複数条件では時間比の幾何平均を使う。GC作成・破棄、計画、検証、状態の初期化は時間外とした。

Nsight Computeの範囲測定を各方式で3回行い、ヒットセクタ数をヒットとミスの合計で割ったL2率と、DRAM読み出し量の中央値を求めた。1 MBは100万バイト。これらを配分選択には使っていない。
#call[主張できる範囲][
CT2では共有GCを加えた効果を確認した。全列の段数が等しいので、重要度による担当変更の効果はここでは検証できない。L2上昇だけで時間短縮の原因や、他の処理への有効性は判断できない。]
#cap[参考　作成・破棄を含めた場合（以前の別実験）]
#note[同じCT2の48条件で、GCとストリームの作成から破棄までの時間を比較した記録では、共有GCは単発で2.24%遅く、100回再利用すると1回あたり7.45%速かった。今回の時間と分けて解釈する。出典は wave_validation/aggregate.csv の A-P、CT2、off → half。]
