#let data = json(bytes(sys.inputs.tables))
#let ink = rgb("#142f46")
#let blue = rgb("#466f8d")
#let sea = rgb("#006966")
#let orange = rgb("#ae440d")
#let pale = rgb("#fff0df")
#let grey = rgb("#465e72")
#let wash = rgb("#f1f6f8")
#set document(title: "GPUスケジューラ単体と静的SM配分の比較", description: "H100 PCIe上の公開CUDAカーネルで、GC自体の効果とスケジューリング手法の差を分析する。")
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
  #text(size:8.4pt,fill:grey)[Green Contexts　 /　 静的SM配分とGCの再利用] #h(1fr)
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
#part("01","比較実験　／　結論")
#heading(level:1)[GPUスケジューラにSM配分を加える効果]
GPU向けの既存スケジューラが決定したタスク配置と投入順を固定し、補助ストリームのSM数だけを変更した。各入力の配分は計測前に一つに決めた。Green Context（GC）は最初に作成し、同じ形状の処理を繰り返す間は保持した。
#call[効果はカーネル実装と再利用回数に依存する][
CTranslate2（CT2）は24条件中18条件でGPU時間が短縮し、時間比の幾何平均から求めた短縮率は4.93%。作成・破棄を含めると、1回だけでは13.03%遅く、100回使い回すと3.37%速かった。全56条件では23条件で短縮し、全体のGPU時間は10.19%増加した。]
#cap[図1　192＋64行のGPU完了時間　／　短いほど速い]
#grid(columns:(1fr,1fr),align:center,
 text(size:9pt,fill:blue,weight:"bold")[■ 既存スケジューラ単体],
 text(size:9pt,fill:orange,weight:"bold")[■ 同じ配置＋静的SM配分])
#v(6pt)
#for row in data.bars {
 bar(row.at(0),row.at(1),.18)
 v(3pt)
 bar("",row.at(2),.18,hot:true)
 v(6pt)
}
#cap[表1　スケジューラ単体に対する短縮率　／　負値は遅延]
#tab((1.3fr,.89fr,1fr,1fr,1.1fr,1.1fr),("モデル・実装","時間短縮","3指標改善","GPU時間","1回で破棄","100回で破棄"),data.summary,sz:9.3pt,dy:5.6pt,dx:3pt,highlight:(8,9))
#note[3指標改善はL2ヒット率上昇・DRAM読み出し量減少・GPU時間短縮が揃った条件数。右2列は補助資源などの作成と破棄を含むホスト計測の1回あたり。先頭3行がCT2。対象は出力の確率変換と採点で、モデル推論全体の時間は含まない。]

#part("02","配分を一つに決める方法")
#heading(level:1)[入力形状とハードウェア情報から直接決定]
#sub[1　既存スケジューラでタスクの実行先を固定する]
確率変換と正解トークンの採点を1本の鎖とし、2〜5本の鎖を用意した。プロジェクトの existing_method を呼び、最大階層幅を上限5本で制限した。独立な根を番号順に各ストリームへ置き、後続の採点は親のストリームを引き継ぐ。

この形状では、#linktext("https://proceedings.neurips.cc/paper_files/paper/2020/file/5f0ad4db43d8723d18169b2e4817a160-Paper.pdf","Nimble の Algorithm 1") の最大マッチングで全ての鎖の辺が選ばれる。再実装と照合し、56条件すべてで既存手法と配置が一致した。測定結果は共通の1組として数えた。
#sub[2　補助ストリームに8 SM単位で配る]
stream 0は通常ストリームで、114 SMを使用可能。stream 1以降にGCを用いる。ハードウェア照会で得た明示指定可能な上限は104 SM、単位は8 SM。各補助の最大行数を n、1 SMあたりの常駐ブロック上限を b、語彙数を V とする。
#call[配分規則][
1. 入出力を1要素あたり8バイトとし、補助側の8 SM分の作業量を 8 SM × b × V × 8 バイトと見積もる。L2容量50 MiBをこの値で割り、整数部分を配分可能な単位数とする。物理上限は13単位、下限は補助本数とする。
2. 各補助にまず1単位ずつ割り当てる。最大行数が常駐枠を超える補助の中から、行数を割当SM数で割った値が最大の補助に1単位加える。同点では若い番号を優先する。
3. 全ての行が収まるか、残り単位が尽きたら終了。決まった一つの配分を使い続ける。
]
#sub[例　Whisperの192＋64行]
主の192行は通常ストリームで処理する。補助側は64行、b＝2のため、4単位の32 SMで64行が同時に収まる。前回の16 SMは両側にGCを使う計画から引き継いだ値だった。今回は補助側の必要量を直接求める。
#cap[もう一つの例　Whisperを96＋64＋48＋32＋16行に分割]
#tab((1.65fr,1fr,1fr,1fr,1fr,1fr),("処理の割当て","主 0","補助 1","補助 2","補助 3","補助 4"),(
 ("担当行数","96","64","48","32","16"),
 ("L2制限なしのSM数","共有","32","24","16","8"),
 ("事前決定のSM数","共有","24","16","8","8")
),sz:9.5pt,dy:5pt,highlight:(3,))
#note[入力と出力の概算は8 SMあたり6,638,592バイト。L2容量を基に補助側全体を7単位、計56 SMに抑えた。ここでは補助側の処理回数が増え、単体よりGPU時間が3.25%長くなった。]
#note[タスクの実行時間やプロファイラの値は入力しない。前回の実験結果を踏まえて規則を設計したうえで、同じ公開入力で再評価した。主側との競合やL2の置換はモデル化していない。L2容量は目安であり、占有量や性能の保証はない。]

#part("03","同一配置での比較")
#heading(level:1)[192＋64行で何が変わったか]
#cap[表2　単体 → SM配分あり　／　SM列は補助側だけの割当て]
#tab((1.17fr,.45fr,1.32fr,1.5fr,1.65fr,.75fr),("対象","SM","L2 (%)","読出 (MB)","GPU時間 (ms)","短縮率"),data.detail,sz:8.75pt,dy:6pt,dx:2.5pt,highlight:(1,2,3))
#note[音声はWhisper tiny.en、英独翻訳はOPUS-MT、文章予測はSmolLM2-135M。MarianはOPUS-MTを標準512と変更後1,024スレッドで処理。GGML 小はSmolLM2、大はQwen2.5-0.5Bをllama.cppの公開関数で処理した。]
#sub[作成・破棄のコストを含める]
#tab((1.2fr,1.6fr,1.6fr,.92fr),("CT2モデル","1回で破棄 (µs)","100回で破棄 (µs)","GPU短縮回数"),data.short,sz:9.6pt,dy:7pt)
#note[ホスト側で通常ストリーム・イベント・必要なGCの作成、実行と待機、破棄を計時。100回は合計を100で割った。右端は別測定の101ラウンド中、GPU時間が短くなった回数。]
Whisperでは、補助側に32 SMを配るとGPU時間は約6.9 µs短縮した。毎回GCを作成・破棄する場合はその負担が短縮量を上回る。同じ配分を100回使った場合は1回あたり148.93 µsから143.68 µsへ短縮した。
#call[何を結論にできるか][
CT2の24条件では、L2が上がり、DRAM読み出し量とGPU時間が減ったものは #data.CT2.three 条件。時間を短縮できた18条件のすべてで、読み出しが減ったわけではない。これらの測定だけでは、L2の改善が時間短縮の何割を説明するかは特定できない。]
#note[GCの手動解放は最後の計算後のみ。補助側が先に終了すると、通常ストリームの後続ブロックが空いたSMを使用できることは前報で確認した。]

#part("04","SM配分規則の比較")
#heading(level:1)[GCを使う効果と配分の選び方を分ける]
#cap[表3　各方式を基準にした静的SM配分のGPU時間短縮率]
#tab((1.22fr,1fr,1.06fr,1.23fr,1.62fr),("モデル・実装","対単体","対均等配分","対L2制限なし","短縮 / 同値 / 遅延"),data.controls,sz:9.35pt,dy:6pt,dx:3pt,highlight:(8,9))
#note[最右列はL2制限なしとの比較。全く同じ配分は同じ測定値を再利用し、時間比を1とした。「均等配分」は明示指定可能な104 SMを補助側で均等に分け、余る8 SM単位を番号順に渡す。「L2制限なし」は常駐枠と物理上限だけで割り当てる。]
#call[L2容量を使う上限の優位性は未確認][
CT2ではスケジューラ単体より4.93%、補助側の均等配分より3.71%短縮した。一方、L2容量による上限を外すと、24条件で比較した静的SM配分のほうが0.50%遅い。192＋64行のCT2では上限を外しても32 SMとなる。]
#sub[2ストリームに制限した追加対照]
独立な鎖が3〜5本ある場合に、同じスケジューラの上限を2本に変えた。根は交互に配置し、採点は親のストリームを引き継ぐ。各比較内では所属先と投入順を揃えた。
#tab((1.23fr,.88fr,1fr,1.28fr,1.12fr),("モデル・実装","短縮数","対単体","100回で破棄","対均等配分"),data.cap,sz:8.85pt,dy:4.45pt,dx:3pt,highlight:(8,9))
#note[元から2本になる条件を除いた28条件。CT2では12条件中6条件でGPU時間が短くなり、時間比の幾何平均では1.84%遅延した。どの配置にも同じ効果を期待することはできない。]

#part("05","全条件の比較")
#heading(level:1)[どの分割で効果があったか]
#cap[表4　既存スケジューラ単体からのGPU時間短縮率（%）]
#tab((.4fr,1.66fr,.76fr,.76fr,.76fr,.76fr,.76fr,.76fr,.76fr),("ID","行数","音声","翻訳","文章","M512","M1024","G小","G大"),data.matrix,sz:9.15pt,dy:6pt,dx:2.5pt,highlight:(2,))
#note[最初の3列はCT2、MはMarian、Gはllama.cppのGGML。前頁までと同じ7設定。入力を分け直したもので、各列の8条件は独立したデータセットではない。]
#cap[表5　CT2の補助SM数と、各ラウンドの短縮時間の中央値（µs）]
#tab((.42fr,1.54fr,1.4fr,1.28fr,.78fr,.78fr,.78fr),("ID","行数","音声・翻訳 SM","文章 SM","音声","翻訳","文章"),data.plans,sz:9.05pt,dy:6pt,dx:2.6pt,highlight:(2,))
#note[表4は各方式の時間中央値から比を計算した。表5は同じラウンドで単体の時間から配分ありの時間を引き、その中央値を取った。補助側はstream 1から番号順に示した。]
#sub[測定方法]
H100 PCIe 1台、114 SM、CUDA 13.1。計画、入力、カーネル、ストリーム所属と投入順を固定した。GPU時間は各方式で10回準備後、順序を毎回並べ替え、101回の中央値を比較した。開始から最も遅いストリームの完了までをCUDAイベントで測定した。

ホスト計測は1回で破棄する場合を21組、100回で破棄する場合を7組測定した。各回は前の処理の完了を待つ。計画計算、モデル推論と転送は除外した。各短縮率の集計は 100 ×（1 − 時間比の幾何平均）。統計的な有意差を主張するものではない。
#note[56条件と2本制限28条件の各4方式、計336件のうち同一配分をまとめた283件を実行した。分割前の同じ関数と各出力・損失の数値一致を全件で確認した。]

#part("06","プロファイラの実測値")
#heading(level:1)[CT2の全24条件で3指標を照合]
#note[左はスケジューラ単体、右は同じスケジューラ＋静的SM配分。行分割は表4のIDを参照。橙色は本文の192＋64行。負の短縮率は時間の増加を示す。]
#tab((1.19fr,1.02fr,1.19fr,1.36fr,1.47fr,.68fr),("モデル・ID","補助 SM","L2 (%)","読出 (MB)","GPU時間 (ms)","短縮率"),data.all,sz:8.55pt,dy:5.05pt,dx:2.3pt,highlight:(4,5,6))
#note[Nsight Compute 2025.4.1のApplication Range Replayで各3回、計849区間を測定した。L2ヒット率は区間全体のヒットセクタ数をヒットとミスの合計で割る。読み出しはDRAMからの総量。各指標を別々に中央値で集計。1 MB＝10⁶バイト。]
#note[測定記録と再現手順　gc_l2_study/applications/paired/README.md。モデル・入力生成・公開カーネルの出典は前報 gc_applications_report.pdf、SM再利用の診断は gc_sm_release.pdf に記載。]
