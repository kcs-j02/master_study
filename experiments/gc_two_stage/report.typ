#let data = json(bytes(sys.inputs.tables))
#let ink = rgb("#142f46")
#let blue = rgb("#466f8d")
#let sea = rgb("#006966")
#let orange = rgb("#ae440d")
#let pale = rgb("#fff0df")
#let grey = rgb("#465e72")
#let wash = rgb("#f1f6f8")
#set document(title: "GCによる高速化と配置アルゴリズムの比較", description: "事前計測を使わずに配分を決め、H100 PCIeでGC自体の効果とスケジューリング手法の差を分析する。")
#set text(font: ("Noto Sans CJK JP", "DejaVu Sans"),lang:"ja",size:12.3pt,fill:ink)
#set par(leading:.88em,spacing:.83em,justify:false)
#set page(paper:"a4",margin:(x:18mm,top:23mm,bottom:21mm),
 header:context [
  #set text(size:8.3pt,fill:grey)
  #text(weight:"bold",fill:sea)[単一GPUの静的スケジューリング] #h(6pt) / #h(6pt) 二段階の検証 #h(1fr) H100 PCIe #h(5pt) ・ #h(5pt) 事前計測なし
  #v(3pt)
  #line(length:100%,stroke:0.65pt+rgb("#bed0db"))
 ], footer:context [
  #line(length:100%,stroke:0.6pt+rgb("#bed0db"))
  #v(3pt)
  #text(size:8.4pt,fill:grey)[Green Contexts　 /　 全対象の比較実験] #h(1fr)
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
#part("01","結論")
#heading(level:1)[GCで速くなるか。どの配置が有効か。]
#call[第1段階　同一配置に共有GCを加えると7.36%短縮][
H100 PCIeで63条件中59条件が短縮した。うち42条件でL2ヒット率上昇、DRAM読み出し量減少、時間短縮が同時に起きた。平均L2は3.39ポイント上昇し、読み出し量は8.67%減った。]
#cap[表1　提案配置を固定し、補助ストリームを合計56 SMに制限]
#tab((1.6fr,.8fr,.83fr,.87fr,.81fr,.8fr),("対象","L2差 (pt)","読出減","時間短縮","短縮数","3指標"),data.overview,highlight:(9,),sz:9.4pt,dy:6pt)
#note[時間比と読み出し量比は幾何平均、L2差は算術平均。3指標は同時に改善した件数。負の短縮率は延長。63条件中48条件がCTranslate2（CT2）で、全体の値はこの構成に依存する。]
#call[第2段階　GC使用時の有力な比較対象はHLFNET][
56 SMで、提案法はHLFNETより前処理＋NCCで2.71%、再帰ガウシアンで18.97%速かった。一方、全体では2勝、57同一計画、4敗。時間短縮率は0.37%にとどまった。]
#note[Web・疎行列7件でのHLFNET比は56 SMで0.10%延長、48 SMで1.56%短縮。配分に左右される。7件に同じ共有判定を加えたHLFNETは提案と一致した。]

#cap[主結果に適した例　／　前処理＋NCC]
#tab((1.2fr,1fr,1fr),("GPU時間 (ms)","GCなし","共有56 SM"),(("HLFNET","0.9592","0.8157"),("提案","0.9558","0.7936")),highlight:(2,),dy:5pt)
#note[提案の行で横に比べるとGCで16.97%短縮。右の列で縦に比べると配置変更で2.71%短縮。分母が異なるので両値は加算しない。]

#part("02","手法")
#heading(level:1)[残り段数と依存辺で処理列を決める]
#sub[①　依存関係から重要度と配置を決定]
各終端タスクの重要度を1とし、親の重要度は子の最大値に1を加える。各段のタスク数の最大値と5の小さい方をストリーム数とする。各計画段で実行可能なタスクと空き列の組を選ぶ。

最優先は直前の段でその列に置いたタスクから直接辺がある組。次に重要度の高い順、タスクID、列番号で選ぶ。直前に生成した中間結果を早く使う機会を増やす。実行時に段ごとの一括同期は入れない。
#sub[②　登録済みの共有入力があれば投入順を調整]
Web・疎行列の4タスクでは A → C → D と B → D が依存関係となる。A、C、Dを通常側、BをGC側に配置する。読み取り専用の入力範囲を登録し、共通部分のバイト数を S とする。
#tab((1.35fr,1.58fr,1fr),("入力","判定","投入順"),(
("Web 2件・大気","S(A,B) ＜ S(B,C)","A → B → C → D"),
("対称行列4件","S(A,B) ＝ S(B,C) ＞ 0","B → A → C → D")),sz:9.5pt,dy:7pt)
#note[一般の判定は S(A,B) が正で S(B,C) 以上ならB先行。それ以外はA先行。実行順の保証はない。Web・疎行列以外は共有判定を使わず①で決めた順で投入する。]
#sub[③　補助側のSM数を固定]
stream 0は全114 SMを使える通常ストリーム。残りの1〜4本は1個のGCを共有する。主比較は8 × floor(114 ÷ 2 ÷ 8) ＝ 56 SM。以前の実験と照合するため48 SMも試した。L2は共有される。
#note[実行前の時間、L2カウンタ、占有率、行数で配分を選ばない。①は依存関係だけを使い、②の入力範囲はCUDA呼び出し側で取得した。DAGだけで共有領域を復元できるとは仮定しない。]

#cap[依存辺優先の例　／　前処理の最初の3回の投入]
#tab((1.5fr,1fr,1fr,1fr),("通常ストリームの処理","1回目","2回目","3回目"),(("HLFNET","横ぼかし 0","横ぼかし 5","縦ぼかし 2"),("依存辺優先","横ぼかし 0","縦ぼかし 0","鮮鋭化 0")),highlight:(2,),dy:5pt)
#note[数字は画像群の番号。依存辺優先は同じ群の中間結果を続けて使う。]

#part("03","第1段階　／　GCの効果")
#heading(level:1)[配置と投入順を固定した比較]
#cap[表2　提案法のままGCなしから共有56 SMに変更]
#tab((1.83fr,.77fr,.77fr,1.33fr,.76fr,.8fr),("処理・入力","なし ms","あり ms","L2率 (%)","読出減","時間短縮"),data.detail,highlight:(8,),sz:8.6pt,dy:5.9pt,dx:2pt,negative:true)
#note[GPT-2はllm.cのSoftmax版4（1,024スレッド）または版7（512スレッド）と交差エントロピー。数字は256行の分割。末尾3行はCT2の各16条件。いずれもモデルの出力処理だけを測定した。]
#call[前処理＋NCCではメモリ指標と時間が同時に改善][
同じ配置でL2率は22.04%から65.51%に上昇し、DRAM読み出し量は63.92%減った。GPU時間は0.956 msから0.794 msに短縮した。]
#note[再帰ガウシアンの時間差は小さく、95%区間はゼロを含む。埋め込み512はGCなしの並列実行比で27.43%短縮したが、逐次の0.731 msより長い。]

#part("04","第2段階　／　スケジューラの比較")
#heading(level:1)[共有56 SMでスケジューラだけを変える]
#cap[表3　同一SM配分でのGPU時間（ms）]
#tab((1.54fr,.88fr,.8fr,.82fr,.8fr,.8fr,.8fr),("対象","親を継承","SCFNET","段数＋件数","HLFNET","依存辺","提案"),data.comp,highlight:(2,3),sz:8.45pt,dy:6pt,dx:2pt)
#note[親を継承は既存GPU向け配置。段数＋件数は重要度順で割当て済み件数の少ない列を選ぶ。依存辺はp.2の①、提案は①＋②。各方式とも使用できるストリーム数とGCが同じ。]
#cap[表4　比較対象から提案法に変更したときの時間短縮率]
#tab((1.69fr,.69fr,1.19fr,.89fr,.76fr,.83fr),("比較対象","全63","勝 / 同一 / 敗","Web・行列","NCC","再帰フィルタ"),data.compare,highlight:(4,),sz:8.6pt,dy:5.7pt,dx:2pt)
#note[同一は配置と投入順が一致した条件。CT2・GPT-2・埋め込みの54条件では全方式が同じ計画に帰着する。全体が小差になる主な理由である。]
#cap[図1　HLFNET（青）と提案（橙）　／　短いほど速い]
#for r in data.bars {
  grid(columns:(102pt,1fr),gutter:8pt,align:horizon,text(size:10pt,weight:"bold",r.first()),[
   #for i in (1,2){
     grid(columns:(1fr,61pt),gutter:6pt,align:(left+horizon,right+horizon),
      block(height:11pt,width:100%,fill:wash)[#block(height:11pt,width:float(r.at(i))/float(r.at(1))*100%,fill:if i==1{blue}else{orange})],
      text(size:9pt,weight:"bold")[#r.at(i) ms])
     v(3pt)
   }])
  v(4pt)
}
#note[各処理のHLFNETを100%とした相対長。再帰ガウシアンは、同じGCで配置を変えるとL2率が75.49%から87.81%に上がり、DRAM読み出しが71.68%減った。GCを追加した効果とは分けて解釈する。]

#part("05","配分による違い　／　Webと疎行列")
#heading(level:1)[48 SMでは共有入力による投入順変更が効く]
Webと疎行列の7件は同じ4タスクの依存関係を持つ。HLFNETは全てA先行。共有判定でB先行に替わるのは、AとBが同じ係数配列を読む対称行列4件である。
#cap[表5　HLFNET比の短縮率　／　最後の列は別の試行で再測定]
#tab((1.46fr,1fr,1fr,.94fr,.94fr,1fr),("入力","HLF 48 ms","提案48 ms","48 SM","56 SM","再測定48"),data.seven,highlight:(8,),sz:9.2pt,dy:6pt,dx:2pt)
#note[左の2列は両手法とも48 SM。0.00%は同一計画。通常側で使えるSMと補助側が重なるため、補助のSM上限は両処理の重なり方にも影響し得る。]
#call[第1段階　同じ提案配置でGCだけを追加][
7件の平均で、48 SMならL2率が5.23ポイント上がり、DRAM読み出しは29.02%減少、時間は6.51%短縮した。56 SMでもL2率は5.23ポイント上がったが、時間短縮は1.87%だった。]
#call[第2段階　GCをそろえてHLFNETから提案へ][
48 SMで1.56%短縮したとき、平均L2率は0.06ポイント低下した。したがって、投入順による上積みをL2改善では説明できない。HLFNETにも同じ共有判定を加えると7件とも提案と同一計画になった。]
#note[この7件は過去にGCが有利だった入力から選んでいる。共有判定も同じ入力で検討しており、別の行列やグラフを使った外部検証は未実施。]

#cap[7件の時間比較が示すこと]
#note[3つの非対称入力では投入順が一致する。対称行列4件では、48 SMでB先行が有利でも56 SMではA先行が有利だった。共有量だけで常に適切な投入順を予測できるとはいえない。]

#part("06","追加実験　／　全対象で同じ配分を使用")
#heading(level:1)[全63条件に48 SMを適用して再測定]
#cap[表6　同じ提案配置でのGC効果と、48 SM固定時の方式間比較]
#tab((1.52fr,1fr,.86fr,1.02fr,1.03fr,1.02fr),("対象","GCなし比","L2差 pt","56 SM比","HLFNET比","Nimble比"),data.rep,highlight:(9,),sz:9.1pt,dy:6pt,dx:2pt)
#note[比較先は全て提案48 SM。L2差は提案のGCなし比。56 SM比は提案の配分だけを変更した時間短縮率。各列は追加実験内で計算し、主実験とは混ぜていない。]
#cap[表7　同じSM数での提案の短縮率と勝敗　／　全63条件]
#tab((1.69fr,.84fr,1.13fr,.84fr,1.13fr),("比較対象","48 SM","勝 / 同一 / 敗","56 SM","勝 / 同一 / 敗"),data.confirm,highlight:(5,),sz:9.1pt,dy:6pt,dx:2pt)
#note[Nimbleは最大マッチングによるストリーム割当てを再実装。5本を超えるパスは番号順に5本へ巡回配置する。フレームワーク全体の性能比較は含まない。]
#call[同じ配分でどこまで改善したか][
48 SMでHLFNET比6勝57同一、平均0.59%短縮。共有判定付きHLFNET比は2勝61同一、平均0.41%短縮。56 SMから48 SMへの一律変更では全体で0.56%延びた。]

#part("07","検証範囲と再現性")
#heading(level:1)[比較方法と結果の限界]
#sub[入力と測定対象]
SNAPのWebグラフ2件ではリンクを集計した。SuiteSparseの行列5件では、CUBとThrustで最小二乗の勾配を計算した。行列積を3回から2回に減らした別の計算法は、過去の測定でさらに速かった。

画像は合成128×128画素1,024枚の前処理と正規化相互相関（NCC）、Kodak 24枚の再帰ガウシアン。EmbeddingBagは合成の2表に対する集約で、512と8,192ブロックの2条件を測った。

GPT-2は公開検証データ、WhisperはLibriSpeech小規模版、OPUS-MTはMulti30K、SmolLM2はWikiText-2。CT2の各16条件は同じ256行を分割し直した。
#cap[表8　主実験の時間短縮率と95%区間（%）]
#tab((1.39fr,.77fr,1.37fr,.84fr,1.31fr),("条件","GC効果","95%区間","HLFNET比","95%区間"),data.interval,sz:8.8pt,dy:5pt,dx:2pt)
#note[wh_g、tl_gはWhisper、SmolLM2の224＋32行。各入力で方式の順番をシャッフルし、5回の準備後51回の中央値を比較。ラウンド単位の対応を保ち5,000回復元抽出した区間。多重比較の補正はしていない。]
#sub[測った時間と計画の検証]
CUDAイベントで開始から全列の完了までを測った。入力準備、GC作成・破棄、CPUの計画時間を除く。全固有計画で参照出力と一致した。Nsight Computeは別実行で各3回の中央値。L2率はヒットセクタ数を全検索セクタ数で割った。配分決定には使っていない。
#note[比較手法と再現手順は experiments/gc_two_stage/README.md に記載。主実験は271通り、追加実験は357通りを時間測定し、重複する方式名に同一の結果を割り当てた。]
