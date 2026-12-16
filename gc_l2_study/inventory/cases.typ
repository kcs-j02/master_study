#let data=json(bytes(sys.inputs.data))
#let navy=rgb("#142f46")
#let sea=rgb("#006966")
#let shade=rgb("#edf5f6")
#let orange=rgb("#a5430d")
#set document(title:"GCで実行時間が短くなった処理と入力")
#set page(paper:"a4",margin:(x:14mm,y:21mm),header:[
 #set text(size:9pt,fill:sea,weight:"bold")
 単一GPUの静的スケジューリング #h(1fr) H100 PCIe　／　過去の実測結果
 #line(length:100%,stroke:.6pt+sea)
],footer:context [
 #line(length:100%,stroke:.5pt+sea)
 #set text(size:8pt,fill:navy)
 比較元のファイルは gc_l2_study/inventory/gc_cases.csv に記載 #h(1fr) #counter(page).display("1")　/　#counter(page).final().first()
])
#set text(font:("Noto Sans CJK JP","DejaVu Sans"),lang:"ja",size:10.5pt,fill:navy)
#set par(leading:.65em,justify:false)
#let section(i)={
 let item=data.at(i)
 block(above:14pt,below:7pt)[#text(weight:"bold",fill:sea,size:13pt,item.title)]
 block[
 #set text(size:9.2pt)
 #set par(leading:.43em)
 #table(columns:(1.96fr,1.93fr,.77fr,.77fr,.73fr,1.26fr,.71fr),
 align:(left+horizon,left+horizon,right+horizon,right+horizon,right+horizon,right+horizon,right+horizon),
 stroke:(rest:none,bottom:.4pt+rgb("#d5e1e6")),inset:(x:2.4pt,y:7pt),
 fill:(x,y)=>if y==0{navy}else if x==4{rgb("#fff2e5")}else if calc.even(y){shade}else{white},
 ..("処理・入力","測定条件","なし ms","あり ms","短縮率","L2率 (%)","読出減").map(t=>text(weight:"bold",fill:white,t)),
 ..item.rows.map(r=>r.enumerate().map(((j,x))=>if j==4{text(weight:"bold",fill:orange,x)}else{x})).flatten())
 ]
 block(above:7pt,below:8pt)[#text(size:10pt,item.note)]
}
#let title(t,s)=[
 #text(weight:"bold",size:18pt,t)
 #block(width:100%,inset:10pt,fill:shade,stroke:(left:2pt+sea))[#s]
]
#title("GCで実行時間が短くなった処理と入力")[同じ配置・投入順のままGreen Context（GC）によるSM制限を加えた実験を集めた。以前の「GCが効いた7件」は最初の表を指す。7件は2種類の計算で使った公開入力である。]
#section(0)
#section(1)
#pagebreak()
#title("画像処理と推薦用の埋め込み集約")[公開画像によるCUDAサンプルと、再利用や競合の影響を調べるための合成入力を分けた。効果の大きい条件を含むため、異なる表や行の数値からアプリ間の優劣は判断できない。]
#section(2)
#section(3)
#block(above:18pt,fill:shade,width:100%,inset:12pt)[
 #text(weight:"bold",fill:sea,size:12pt)[表の読み方]

 なし・ありはGC適用前後のGPU時間。短縮率は 100 × (1 − あり ÷ なし)。L2はヒット率、読出減はDRAM読み出し量の削減率。横線は当該比較に対応する値がないことを示す。GC作成・破棄を含む時間とは区別する。

 56 SM共有は通常側の使用範囲を制限せず、補助ストリーム全体を56 SMに制限する。斜線で並べたSM数は各列への配分。L2ヒット率の上昇だけで高速化の原因は特定できない。]
#pagebreak()
#title("配分や入力で結果が逆転した例")[個別条件で短縮を観測しても、別の入力・順序での再現や統計的有意性を保証しない。特に1%未満の差は測定のばらつきを含めて判断する必要がある。]
#section(4)
#section(5)
#block(above:16pt,fill:shade,width:100%,inset:11pt)[
 #text(weight:"bold",fill:sea,size:12pt)[直近の比較に限ると]

 共有56 SMではCT2の出力処理が48条件の平均で7.80%短縮した。MarianとGGMLを含む全7設定112条件では0.60%延長した。別実験でGCの作成・破棄を含めたCT2は、単発で2.24%延長し、100回再利用すると1回あたり7.45%短縮した。]
