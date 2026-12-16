#let data = json(bytes(sys.inputs.tables))
#let ink = rgb("#142f46")
#let blue = rgb("#466f8d")
#let sea = rgb("#006966")
#let orange = rgb("#ae440d")
#let pale = rgb("#fff0df")
#let grey = rgb("#465e72")
#let wash = rgb("#f1f6f8")
#set document(title: "通常ストリームとGreen Contextsの併用 ── SM配分と解放の実測", description: "H100 PCIe上の公開CUDAカーネルで、GC自体の効果とスケジューリング手法の差を分析する。")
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
  #text(size:8.4pt,fill:grey)[Green Contexts　 /　 SM配分と解放の実測] #h(1fr)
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
#let legend = align(center)[#text(size:9pt)[#bold[● GCなし]　#bold(c:orange)[○ 事前決定]　#bold(c:sea)[● 最速]　#bold(c:rgb("#6e49a4"))[● L2最高]　#bold(c:blue)[● その他]]]
#part("01","通常ストリームとGreen Contextsの併用")
#heading(level:1)[補助処理が終わると、空いたSMを再利用できる]
stream 0を通常の非ブロッキングストリームとし、stream 1以降に個別のGreen Context（GC）を作成した。最後のタスクが完了したストリームから順にGCを解放し、stream 0の処理を継続した。
#call[H100 PCIeの実測　／　1本のカーネルの途中で使用SM数が増えた][
補助処理が16 SMを使い切っている間、stream 0のブロックは98 SMで動いた。補助処理の完了後は同じカーネルの後続ブロックが114 SMを使った。GCの破棄を最後まで遅らせても同じ結果だった。]
#cap[図1　stream 0のブロックが実際に動いたSM数　／　補助4本の診断実験]
#let countbar(label,n) = {
 grid(columns:(117pt,1fr,55pt),gutter:8pt,align:(left+horizon,left+horizon,right+horizon),
 text(size:10pt,label),block(width:100%,height:16pt,fill:wash)[#block(width:n/114*100%,height:16pt,fill:if n==114 {sea} else {blue})],text(size:10pt,weight:"bold")[#n SM])
 v(7pt)
}
#countbar("補助4本が実行中",58)
#countbar("完了後・GCを保持",114)
#countbar("完了後・GCを解放",114)
#note[別々の短い診断カーネルで3状態を測定した。使用可能なSM数は3状態すべて114。GCを使う補助側には8＋16＋24＋8 SMを与えた。長いカーネルの途中での変化は次頁で確認する。]
#sub[アプリケーションでは、どちらの仕事が先に終わるかが重要]
#cap[表1　192＋64行　／　通常2本 → 補助側だけ16 SMのGCに変更]
#tab((1.15fr,1.44fr,1.6fr,.82fr,.78fr),("CT2モデル","L2ヒット率 (%)","GPU時間 (ms)","時間増加","時間順位"),data.summary,sz:9.65pt,dy:7pt)
3モデルともstream 0が先に終了した。補助側が終わる時には、空いたSMを使う仕事が残っていなかった。L2ヒット率は上昇したが、全体の時間は17.33〜20.08%長くなった。
#note[CT2はCTranslate2。音声認識、英独翻訳、文章評価のモデル出力に対し、確率変換と正解の採点を行うGPU区間を測定した。推論全体の測定は含めていない。]

#part("02","実装と検証")
#heading(level:1)[処理完了とGCの破棄を切り分ける]
#bold[1　通常ストリームを常設]　stream 0はプライマリコンテキストに作る。CUDAの暗黙のデフォルトストリームとは別の、明示的に作った非ブロッキングストリームを使う。

#bold[2　補助ストリームを個別に管理]　stream 1以降に互いに重ならないSM群を割り当てる。投入予定の最後の仕事の直後に完了イベントを記録する。後で次の仕事が届く可能性のある、一時的な空きでは解放しない。

#bold[3　完了した順に解放]　ホストが全補助イベントを順に照会し、完了済みのストリームを破棄してからGCを破棄する。stream 0の完了は待たない。補助4本の診断では4 → 3 → 2 → 1の順で解放された。
#cap[表2　stream 0で1本の長いカーネルを動かしたまま、SM番号を記録]
#tab((.72fr,.94fr,.85fr,.85fr,.93fr,1.23fr,1.21fr),("補助本数","解放時点","実行中","完了後","再利用","補助完了 ms","主完了 ms"),data.live,sz:9.3pt,dy:7pt,highlight:(1,3))
#note[各12回。実行中は全補助ブロックが同時に動く区間に収まった主ブロック、完了後は全補助終了後に開始した主ブロックのSM番号の種類数。「再利用」は補助側と完了後の主側に共通するSMの数。時間は各実行の中央値。]
#call[何が変わったか][
stream 0で新たに実行できるブロックが、補助処理を終えたSMにも配置された。stream 0が利用可能な範囲は最初から114 SMであり、GCの破棄による設定上の増分は0 SM。実行途中のブロックの移動は前提にしていない。]
#sub[診断用カーネルの条件]
各ブロックを1,024スレッドとし、1 SM当たりの常駐上限2ブロックまで補助処理を配置した。主側は20,520ブロックを投入した。各ブロックのSM番号とGPUの共通タイマーを保存し、主側の実行が途切れずに再利用できることを確認した。
#note[この診断は、SMを使い切るように構成した独立の実験。出力採点の時間やカウンタに診断処理を混ぜていない。]

#part("03","事前決定と全候補の比較")
#heading(level:1)[16 SMを事前に選び、27通りを測定した]
192行の処理を通常のstream 0に、64行をGCのstream 1に置く。前回の静的計画で選んだ補助側のSM数だけを引き継いだ。CT2は48＋16 SMの計画から、主側の上限を外して補助側を16 SMに固定した。測定後の再選択は行っていない。
#cap[表3　stream 1のSM数による違い　／　各ストリームの時刻は事前案の中央値]
#tab((1.08fr,.87fr,.87fr,.96fr,.9fr,1fr,.94fr),("モデル","主 ms","補助 ms","L2最高 SM","最高 (%)","最速 SM","最短 ms"),data.sub,sz:9pt,dx:3pt,dy:7pt)
#note[最速とL2最高は全候補測定後に分かった参考値。Whisperの40 SMと48 SMはGPU時間の中央値が同じ。GPU時間は2本の完了時刻の大きい方を試行ごとに求め、その中央値を取る。]
#cap[図2　Whisper　／　横軸はL2ヒット率、縦軸はGPU完了時間]
#image(bytes(data.mixed),format:"svg",width:100%)
#legend
#sub[前回の配分をそのまま使うと、短い側が遅れる]
Whisperの16 SMでは、補助側の64行に対して常駐できるのは最大32行。主側は上限が外れ、192行を一度に収容できるだけの枠がある。主側と補助側が同じSMを使う可能性もある。このため、両方に専用のSM群を与える前提で選んだ配分は、今回の実行方式で最速にならなかった。
#note[図は軸の表示範囲をデータに合わせた。この実機の標準設定では、8〜104 SMの明示指定13通り、10〜106 SMの残余13通り、分割しない114 SMのGC 1通りを比較した。通常ストリームだけの対照は順位から除外した。]

#call[作成・破棄を含むと、いずれの配分も通常実行より遅い][
3モデルともホスト計測が最短の補助配分は40 SMだった。Whisperは167.88 µs、OPUS-MTは193.48 µs、SmolLM2は159.81 µs。GCなしではそれぞれ157.65、186.24、153.09 µsだった。]

#part("04","全候補の実測値")
#heading(level:1)[補助ストリームのSM数別に比較する]
#note[192＋64行。各モデルの3列はL2ヒット率（%）、GPU時間（ms）、時間順位。橙色はプロファイルを使わずに決めた16 SM。各行のSM数は補助側を表し、主側は常に通常ストリーム。]
#tab((1fr,1.13fr,1.05fr,.68fr,1fr,1.05fr,.68fr,1fr,1.05fr,.68fr),("補助SM","音声 L2","ms","順位","翻訳 L2","ms","順位","文章 L2","ms","順位"),data.full,sz:9.1pt,dx:3pt,dy:4.65pt,highlight:(4,))
#note[音声はWhisper、翻訳はOPUS-MT、文章はSmolLM2。L2は3回、GPU時間は101回の中央値。同順位は丸め前の中央値が等しい配分。順位は小さいほど速い。]
#part("05","分割と完了順の関係")
#heading(level:1)[主側に仕事が残る条件を調べる]
#cap[表4　通常ストリームだけの場合に対するGPU時間短縮率と、主の終了前にGCを解放した回数]
#tab((.45fr,1.61fr,1fr,.66fr,1fr,.66fr,1fr,.66fr),("ID","行分割","Whisper","回数","OPUS","回数","SmolLM2","回数"),data.across,sz:9pt,dy:5pt,dx:3pt,highlight:(5,))
#note[各101回。負の短縮率は遅延。Cは鎖3本をストリーム2本、Dは4本を3本、Eは5本を4本に配置する。Eでは補助側の少なくとも1本を毎回、主側の終了前に破棄できた。]
#sub[複数の補助ストリームを使う場合]
Dでは主側に48＋32行を置き、補助側に112行と64行を32・16 SMで割り当てる。Eでは主側に48＋32行を置き、補助側の16行、96行、64行に順に34・24・16 SMを割り当てた。補助側の34 SMはドライバが返した残余群である。
#cap[表5　通常のみ → 補助側にGC　／　事前に決定した配分]
#tab((1.19fr,1.27fr,1.42fr,.71fr,.59fr,1.24fr),("モデル・ID","L2 (%)","GPU時間 (ms)","短縮率","回数","ホスト計測 (µs)"),data.multi,sz:8.6pt,dy:6pt,dx:2.4pt,highlight:(2,4,6))
#note[ホスト計測は、補助ストリームとGCの作成を開始してから全タスク完了・補助資源の解放を確認するまで。主側のストリームとイベントは再利用した。スケジューラ探索やモデル推論は含めていない。]
#call[早期解放だけによる速度差は小さい][
EのWhisperでは、完了順に解放すると0.12928 ms、主の終了まで破棄を遅らせると0.12912 ms。通常のみと比べたGPU時間の短縮を、早期解放の効果に帰すことはできない。D・Eの6条件すべてで、作成と破棄を含む所要時間は増加した。]

#part("06","比較対象　両側をGCに固定")
#heading(level:1)[両側にGCを使うときの104配分を比較]
こちらはstream 0にもGCを設定した独立の実験。192＋64行の配置、投入順、入出力を固定し、余りのSMを使う配分と使わない配分を測った。GCなしは順位に含めていない。
#cap[表6　両側GCの事前決定と全104通りの順位]
#tab((1.19fr,.92fr,.73fr,.72fr,.95fr,.8fr,.94fr,.83fr),("モデル","選択SM","L2 (%)","L2順位","時間 ms","時間順位","最速SM","最短 ms"),data.comp,sz:8.8pt,dy:6pt,dx:2.5pt,highlight:(1,2,3))
#note[先頭3行はCT2、Marian 512と1024はOPUS-MT、GGML 小と大はそれぞれSmolLM2とQwen2.5。SM数は192行側 / 64行側。実測最速は各配分のGPU時間中央値で比較した。]
#cap[図3　Whisper　／　横軸はL2ヒット率、縦軸はGPU完了時間]
#image(bytes(data.static),format:"svg",width:100%)
#legend
#cap[表7　L2最高と時間最短の比較]
#tab((1.2fr,1.06fr,1fr,1.1fr,1.18fr,1.06fr),("モデル","L2最高SM","最高 (%)","その時間 ms","最速時L2 (%)","事前案の差"),data.ranking,sz:8.85pt,dx:3pt,dy:6pt)
#note[事前案の差は、最短GPU時間に対する事前決定の時間超過率。CT2では48＋16 SMの時間は最短から1.85〜2.84%以内に収まったが、L2ヒット率もGPU時間も1位ではなかった。]
#bold[解釈]　同時に読む量を抑えることで再利用しやすくなっても、必要な処理回数が増えると時間が延びる。L2最高と時間最短は個別に評価する必要がある。図2と図3の軸範囲は異なる。

#part("07","検証範囲と再現性")
#heading(level:1)[事前決定と事後の順位を分ける]
#cap[表8　通常のstream 0と補助GC　／　192＋64行の全7設定]
#tab((1.25fr,.66fr,1.39fr,.84fr,1.52fr,.86fr,.87fr),("モデル","補助SM","L2 (%)","L2順位","GPU時間 (ms)","時間順位","最速SM"),data.programs,sz:8.75pt,dx:2.5pt,dy:6pt,highlight:(1,2,3))
#note[各値は通常のみ → 事前決定案。両側をGCにした場合と補助側だけの場合では、計測器と同時に保持するコンテキスト数も異なる。異なる実験間の絶対値を直接引き算せず、各実験内で対照と比べた。]
#sub[決定規則と候補集合]
依存する確率変換と採点を同じ鎖にまとめ、各群の同時処理行数をSM数と常駐上限の積から見積もる。各回の推定入出力量をDₜ、L2容量をCとし、Σₜ max(1, Dₜ / C) ＋ max(0, maxₜ Dₜ / C − 1) を最小化した。今回の補助GC方式はその計画から主側の制限を外した。通常ストリームとの競合を予測し直す項は含まれていない。

全7設定のBと、CT2の残り7分割を測定した。両側GCは2・3・4本で各104・520・1,859通り、計9,425配分を実行した。補助GC方式は2本構成の22条件で各27通り。3・4本構成のD・EはCT2の事前案だけを検証した。配置の変更やSMの物理番号の全置換は対象外である。
#sub[計測の条件]
H100 PCIe、CUDA 13.1。GPU時間はプロファイラを外し10回の準備後に101回測定した。両側GCのB以外は21回。両側GCは最大20配分ごと、補助GCは各条件内で試行順をシャッフルした。順位は観測した中央値による。僅差での優劣を統計的に保証しない。

L2ヒット率は全区間のヒットセクタ数をヒットとミスの合計で割った値。補助GCはNsight ComputeのApplication Range Replay、両側GCはCUPTIのUser Rangeを用い、各3回の中央値を採用した。分割前の同一カーネルと全出力・損失の一致を確認した。
#note[参照　#linktext("https://docs.nvidia.com/cuda/cuda-programming-guide/04-special-topics/green-contexts.html","NVIDIA Green Contexts")　/　#linktext("https://docs.nvidia.com/cuda/cuda-driver-api/group__CUDA__GREEN__CONTEXTS.html","Driver API")　/　gc_l2_study/applications/hybrid と sm_sweep の実装・測定CSV。モデル・データセットの詳細は前報 gc_applications_report.pdf を参照。]
