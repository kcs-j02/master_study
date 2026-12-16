#let data = json(bytes(sys.inputs.tables))
#let ink = rgb("#142f46")
#let blue = rgb("#466f8d")
#let sea = rgb("#006966")
#let orange = rgb("#ae440d")
#let pale = rgb("#fff0df")
#let grey = rgb("#465e72")
#let wash = rgb("#f1f6f8")
#set document(title: "6通りのSM配分から1方式を選ぶ", description: "H100 PCIe上の公開CUDAカーネルで、GC自体の効果とスケジューリング手法の差を分析する。")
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
  #text(size:8.4pt,fill:grey)[Green Contexts　 /　 配分方式の選別と再検証] #h(1fr)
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
#part("01","選別結果　／　CTranslate2の出力処理")
#heading(level:1)[補助側で56 SMを共有する方式を採用]
既存のGPUスケジューラが決めたタスク配置と投入順を固定し、Green Context（GC）の数とSM配分だけを変えた。H100 PCIeでは全114 SMの半分を8 SM単位に切り下げ、補助ストリーム全体で56 SMを使う。
#call[未使用の行分割でもGPU時間を短縮][
選別用の48条件ではGCなしより8.14%短縮した。方式を固定した後の42条件では、平均L2ヒット率が #data.main.before から #data.main.after に変化し、GPU時間は #data.main.time 短縮した。L2上昇・DRAM読み出し減・時間短縮が同時に生じたのは #data.main.triple 条件だった。]
#cap[表1　6方式の順位　／　CT2の選別用48条件、GCなし比]
#tab((.58fr,1.65fr,1fr,1.04fr,1.07fr,.93fr,1fr),("順位","方式","L2差 (pt)","読出減","時間短縮","3指標","基準達成"),data.rank,highlight:(1,),sz:9.5pt,dy:8pt)
#note[3指標は全てが改善した件数。基準達成はL2が1ポイント以上上昇し、読み出しと時間がそれぞれ1%以上減少した件数。「外」は少なくとも1モデルで平均改善の条件を満たさなかった方式。時間短縮が負の場合は低速化。]
#cap[図1　GCなしと主な3方式のGPU時間　／　48条件の幾何平均]
#stripe(data.bar,170)
#sub[ヒット率の上昇幅だけでは選べない]
L2が最も上がった「個別・半分」は、補助ごとに使えるSMが少なく、GPU時間が14.87%伸びた。「共有・半分」は時間短縮率と基準達成数の両方で首位だった。

#part("02","アルゴリズム　／　何を変えたか")
#heading(level:1)[個別に分ける2案と、まとめて使う4案]
stream 0は通常の非ブロッキングストリームで、全114 SMを使える。補助は最大4本。個別方式は補助ごとに別のGCを作り、共有方式は全補助を同じGCに置く。通常側の範囲はどちらのGCとも重なる。
#cap[表2　H100 PCIeで実際に指定したSM数]
#tab((1.55fr,.85fr,1fr,1.24fr,1.5fr),("方式","2本","3本","4本","5本"),data.plans,highlight:(1,),sz:10pt)
#note[本数には通常側を含む。スラッシュは別々のGCへの割当。単一の数値は補助全体が利用するSM数。入力ごとの行数やカーネル起動ブロック数には依存しない。]
#sub[配分の決め方]
#text(size:11.4pt)[
SMの指定単位は8。全体で使える組数 G は14、補助の本数を k、依存グラフの最長経路に含まれるタスク数を D とする。今回の D は全て2。\
#v(4pt)
#bold[個別・均等]　通常側を含む本数で14組を均等に割り、余りを補助側の若い番号から配る。通常側には制限を設定しない。\
#bold[個別・半分]　7組を補助だけで均等に分け、余りを若い番号から配る。\
#bold[共有・半分]　全体の半分を切り下げた7組を1つのGCに割り当てる。\
#bold[共有・合算]　個別・均等で補助に割り当てた組数の合計を1つにまとめる。\
#bold[共有・依存段数]　G × √k ÷ (√k ＋ D) を切り下げる。並列数に応じて増やし、依存が深いほど抑える。\
#bold[共有・本数補正]　7組から、補助が2本増すごとに1組ずつ減らす。]
#call[共有で期待した効果][
短い処理が終わると、残った補助は同じ範囲のSMを利用できる。全体の同時実行量を抑えながら、処理ごとの仕事量の差による遅れを軽くする狙いがある。]

#part("03","選別方法　／　順位が基準に依存するか")
#heading(level:1)[3指標を同時に改善できた件数で選ぶ]
#sub[1　3モデル全てで平均改善を求める]
GCなしの同じ入力、同じ配置が比較基準。Whisper、OPUS-MT、SmolLM2のそれぞれで、平均L2ヒット率が上がり、DRAM読み出し量とGPU時間の比の幾何平均が両方とも1未満になることを求めた。
#sub[2　小さな変化を除いて数える]
L2が1ポイント以上上がり、DRAM読み出し量とGPU時間が各1%以上減った件数で順位を決めた。同数なら3指標が少しでも改善した件数、次に時間短縮率を優先した。この規則は選別前に固定した。統計的な有意差の判定には使っていない。
#cap[表3　改善を数える下限を変えた場合の達成件数　／　各48件中]
#tab((1.65fr,.95fr,.95fr,.95fr,.95fr),("方式","改善あり","0.5以上","1以上","2以上"),data.sensitivity,highlight:(1,),sz:10pt)
#note[単位はL2差がポイント、読み出し削減率と時間短縮率が%。「改善あり」は未丸めの値で3指標とも改善した場合。どの下限でも共有・半分が最多だった。]
#sub[3　採用方式を固定してから新しい分割で再測定]
選別にはCT2の3モデルに対して16分割ずつ、計48条件を用いた。採用した1方式、GCなし、前回の個別・均等を別の14分割ずつで再測定した。実行プログラムは計測結果を読み込まず、固定した方式で配分を決定する。
#note[2本の場合など実際の計画が同じ条件では同じ試行を参照し、比較の差をゼロとした。結果を見て入力別に勝った配分だけを集める処理は行わない。]

#part("04","再検証　／　選別に使っていないCT2の42条件")
#heading(level:1)[全件で短縮したが、3指標の達成件数は逆転]
#call[共有・半分はGCなしより平均で3指標が改善][
平均L2ヒット率は #data.main.before から #data.main.after に上昇し、読み出し量は #data.main.dram 減少した。時間が短くなったのは #data.main.wins 条件、L2と時間が両方改善したのは #data.main.both 条件だった。]
#cap[表4　GCなしに対する2方式の結果　／　各42条件]
#tab((1.45fr,.93fr,1fr,1fr,.9fr,.9fr,1fr),("方式","L2差 (pt)","読出減","時間短縮","短縮数","3指標","基準達成"),(("個別・均等","+7.02","5.45%","1.10%","27","25","12"),("共有・半分","+4.50","4.21%","7.31%","42","20","9")),highlight:(2,),sz:9.5pt)
#note[事前の基準で選んだ共有・半分を色付きで表示。個別・均等も今回の42条件では各モデルで3指標が平均改善した。基準達成数での優位性は再現しなかった。]
#cap[表5　共有・半分の並列数別の結果　／　最右列のみ個別・均等比]
#tab((.72fr,.72fr,.9fr,1fr,1fr,.8fr,.9fr,1.1fr),("本数","件数","差 (pt)","読出減","時間短縮","3指標","達成数","個別比短縮"),data.width,highlight:(5,),sz:9pt,dx:2pt)
#sub[何が高速化を説明するか]
2・3本では、GCなしより読み出し量が減って時間も短くなった。4・5本では平均L2ヒット率が上がったが、読み出し量はわずかに増えた。どちらも時間は7%以上短くなっており、L2の変化だけで全ての短縮を説明することはできない。
#note[個別・均等から共有・半分に変えた場合、平均L2は2.52ポイント低下し、時間は6.28%短縮した。補助間でSMを共有する効果や同時実行の変化が考えられるが、待ち時間の内訳までは測定していない。]

#part("05","モデル別の確認　／　利用できる範囲")
#heading(level:1)[推奨範囲はCT2の出力処理を繰り返す場合]
#cap[表6　CT2のモデルごとの平均L2とGPU時間　／　各14条件]
#tab((1.18fr,1fr,1fr,1fr,1fr,1fr),("モデル","なし L2","共有 L2","なし µs","個別 µs","共有 µs"),data.model,sz:9.8pt)
#cap[表7　共有・半分を他の公開実装にも適用した結果　／　GCなし比]
#tab((1.25fr,1fr,1fr,1fr,.8fr,.8fr,.95fr),("実装","差 (pt)","読出減","時間短縮","短縮数","3指標","達成数"),data.apps,sz:9.2pt,dy:6pt)
#note[先頭3行はCT2。MarianはOPUS-MTの512および1,024スレッド設定。GGML小はSmolLM2、大はQwen2.5。全98条件を同じ重みで集計すると短縮率は #data.all.time で、全実装共通の高速化は確認できなかった。]
#cap[表8　CT2の作成・破棄を含めた1回あたりの時間　／　42条件]
#tab((1fr,1fr,1fr,1fr,1.15fr,1.15fr),("反復","なし µs","個別 µs","共有 µs","対 なし","対 個別"),data.life,sz:9.6pt)
#note[ホスト時間の計測ごとにストリームと必要なGCを作り、全反復の終了後に破棄する。1回処理を21試行、100回処理を7試行実行した。各条件の中央値の幾何平均。入力転送、計画決定、モデル推論は含めない。]

#part("06","評価方法　／　条件と再現性")
#heading(level:1)[タスク配置、入力、計測区間をそろえた]
#sub[タスクと入力]
WhisperとLibriSpeech、OPUS-MTとMulti30K、SmolLM2・Qwen2.5とWikiText-2を使用。各モデルの256行の出力スコアに、公開CUDAカーネルで確率変換を行い、正解トークンの負の対数確率を求めた。モデル推論全体は含まない。
#v(4pt)
実験用の独立な処理列を2〜5本作り、親子を同じストリームに置いた。既存スケジューラのタスク投入順と所属を全方式で固定した。通常側とGC側の処理量を入れ替えても方式は変えない。
#cap[表9　再検証で使った行分割とWhisperの4本の例]
#note[184＋72、136＋80＋40、104＋72＋56＋24、96＋56＋48＋32＋24。それぞれを巡回し、1モデルに2＋3＋4＋5＝14分割を用いた。表はGCなし → 共有・半分。]
#tab((1.25fr,1.5fr,1.5fr,1.7fr),("行数","L2 (%)","読出 (MB)","GPU時間 (µs)"),data.example,sz:9.3pt)
#sub[計測と解釈]
全出力と損失を分割前と照合した。準備10回後に方式の順序を変えて各101回、CUDAイベントで共通開始から全ストリーム完了まで測定。別にNsight Computeで全区間のL2ヒット・ミスセクタ数とDRAM読み出しバイト数を3回取得した。
#v(4pt)
ヒット率はヒット数をヒットとミスの合計で割った値。各指標の中央値を条件別に求め、L2差は算術平均、削減率は比較対象に対する比の幾何平均を1から引いた百分率で表す。
#note[再検証は未使用の行分割に対する評価。新しい文章や音声への汎化、他のGPUでの効果は未確認。計画、選別規則、個別試行は gc_l2_study/applications/sm_select/ に収録。]
