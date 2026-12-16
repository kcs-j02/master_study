"""Render the six standalone method slides. Run from the summary directory."""
from math import ceil
import base64
from PIL import Image
import slides as deck
from slides import (N, I, G, RED, L, B, T, A, LT, LA, LB, W, NEG, BODY,
                    new, box, txt, block, bullet, takeaway, table, pages)

deck.OUT = deck.OUT.with_name('gc_proposal_p7_12')
pages.clear()

def page(title, lead, notes, hardware=False):
    new('提案手法   /   単一GPU向け静的スケジューリング', '提案手法｜'+title,
        lead, notes, device='H100 PCIe   /   114 SM' if hardware else '')
    shapes=pages[-1]['shapes']
    k=next(i for i,z in enumerate(shapes) if z[:3]==('text',866,510))
    shapes[k]=(*shapes[k][:5],str(6+len(pages)),*shapes[k][6:])

def center(x,y,w,h,t,c=N,b=True):
    txt(x,y,w,h,t,BODY,c,b,'c')

def node(x,y,t,group=0,w=55,h=36):
    block(x,y,w,h,t,[B,T,N][group],W)

# P7
page('全体像',
     'ストリーム割当てとGreen Context（GC）によるSM配分を実行前に決め、全体の時間短縮を狙う。',
     '親の出力を子が読むまでの間隔と、その間に他のタスクがL2に持ち込むデータに着目します。'
     'まずタスクの割当てを決めると、補助ストリームに載るカーネルとブロック数が分かります。'
     '次に補助側のSM数を決定します。通常ストリームの使用範囲は補助側と重なります。'
     'この順序で一度ずつ決める静的手法です。依存関係だけで実際のキャッシュ再利用を保証することはできません。')
bullet(137,'親の出力を子が早く使えるようにし、その間に別のデータがL2に集中するのを抑える。')
for i,(y,c,bg,head,source,action,goal) in enumerate([
    (202,B,LB,'① ストリーム割当て','タスクの依存関係と重要度','親と子を同じストリームに続けて置く','早期の再利用を促す'),
    (325,T,LT,'② GCによるSM配分','割当て後のブロック数と常駐上限','補助ストリームのSM数を決める','並列性を保ちL2競合を抑える')]):
    block(42,y,219,93,head,c,W)
    box(261,y,657,93,bg)
    txt(280,y+10,615,32,source,BODY,c,True)
    txt(280,y+47,350,32,action,BODY,I)
    center(627,y+47,28,32,'→',c)
    txt(664,y+47,251,32,goal,BODY,c,True)
center(128,295,46,30,'↓',G)
takeaway('実行時間やL2ヒット率を事前に測定せず、実行中も割当てとSM数を変更しない。',y=445)

# P8
page('ストリーム割当て',
     '親の出力を子が使うと仮定し、親の直後に子を配置できるストリームを優先する。',
     '依存辺はデータ共有の粗い近似です。各タスクを1段として、終端から逆向きに重要度を計算します。'
     '終端の重要度は1、それ以外は子の重要度の最大値に1を足した値です。'
     '全ての親を配置済みのタスクと空きストリームの組から、直前の計画段に親がいる組、重要度の大きい順、'
     'タスクID、ストリーム番号の順に選びます。計画段の間に一括同期は設けません。'
     'Web・疎行列の7条件では登録済み入力の共有量に応じて独立した先頭2タスクの投入順を変える追加規則も使います。')
bullet(135,'同じ条件の候補が複数あれば、後続の処理が多く残る経路を先に進める。')
bullet(174,'自分を含めて終端までに通るタスク数の最大値を「重要度」とする。')
box(42,232,406,173,LB)
center(42,240,406,32,'依存関係の例（括弧内は重要度）')
node(73,301,'A (3)',2,86,40)
center(158,273,52,43,'↗',G)
center(158,327,52,43,'↘',G)
node(210,275,'B (2)',1,85,40)
node(210,330,'C (1)',0,85,40)
center(295,275,42,40,'→',G)
node(337,275,'D (1)',1,85,40)
box(466,232,452,173,LT)
center(466,240,452,32,'A の直後に置くタスクを選ぶ',T)
for j,line in enumerate(['B と C はどちらも A の出力を使う。','B の後には D が残り、C は終端である。','重要度が高い B を A の直後に置く。']):
    bullet(280+j*38,line,483,422,c=T if j==2 else I,b=j==2)
takeaway('依存関係をデータ共有の手がかりに使い、親子の連続性、次に重要度の順で配置を決める。',y=436)

# P9. Plan verified with stage::Structure::make using A,B,C,D,E in ID order.
page('ストリーム割当ての具体例',
     '同じ5タスクを2本のストリームに割り当て、同じストリームで連続する親子の数を比べる。',
     '依存辺はAからD、BからC、CからE、DからEの4本です。AとBの重要度は3、CとDは2、Eは1です。'
     'HLFNETは同じ重要度ならID順に選び、最も早く空く列に置きます。同時に空けば番号の小さい列を選びます。'
     '提案ではCをBの直後、DをAの直後に割り当てます。Eは両方の親の完了を待ち、列0に置きます。'
     '図の横軸は計画上の順序です。実行時間やL2の改善は評価で確認します。')
txt(42,152,200,35,'入力の依存関係（DAG）',18,N,1)
for x,y,t,g in [(271,129,'A',0),(379,129,'D',0),(271,184,'B',1),(379,184,'C',1),(487,156,'E',2)]:
    node(x,y,t,g)
for y,sym in [(129,'↘'),(184,'↗')]:
    center(326,y,53,36,'→',G)
    center(434,y,53,36,sym,G)
txt(580,135,337,35,'C と D は同じ重要度。ID順は C が先。',18,I)
txt(580,177,337,35,'E は C と D の完了を待つ。',18,I)
for j,(title,plan,cap) in enumerate([
        ('HLFNET　先に空くストリームを選ぶ',['ACE','BD'],'連続する依存辺　1 / 4 本'),
        ('提案　親と同じストリームを優先',['ADE','BC'],'連続する依存辺　3 / 4 本')]):
    x=42+449*j
    block(x,239,427,37,title,[N,T][j],W)
    box(x,276,427,139,[LB,LT][j])
    for k,lane in enumerate(plan):
        y=285+43*k
        txt(x+13,y,125,35,'ストリーム '+str(k),18,N,1)
        for col,t in enumerate(lane):
            if col:center(x+106+col*92,y,34,35,'→',G)
            node(x+140+col*92,y,t,0 if t in 'AD' else 1 if t in 'BC' else 2,58,35)
    center(x,373,427,37,cap,[N,T][j])
takeaway('A の直後に D、B の直後に C を置き、親の出力がL2に残っているうちに子が使えるようにする。',y=438)

# P10
page('SM配分',
     '通常ストリームは全114 SMを使える。補助ストリームは1つのGCを共有し、使えるSM数を制限する。',
     '実測条件はH100 PCIe、独立した2組の2,048×2,048要素の単精度行列加算です。'
     'AとBはそれぞれ別の入力行列2枚を足して出力に上書きする処理を32回繰り返します。'
     '1ブロック256スレッド、各512ブロックです。通常側と補助側は同じSMを使えます。'
     'GPU時間は52回の中央値、L2は別測定の全検索セクタのヒット率（6回の中央値）です。'
     '8 SMは絞りすぎの影響を示すために測定した条件です。実行前のSM数の決定には測定値を用いません。'
     'データの追い出し回数や時間への寄与率は直接測っていません。',True)
bullet(135,'補助側の同時常駐ブロック数を抑え、L2に一度に持ち込むデータ量を減らすことを狙う。')
bullet(174,'ただし、SMを絞りすぎると、同時に処理できるブロックが減り、完了が遅れる。')
rows={int(r['b_sm']):r for r in deck.read('../matrix_add/boundary/summary.csv') if r['a']=='1' and r['b_blocks']=='512'}
txt(42,231,876,32,'行列加算の実測例　通常側 A と補助側 B を同時実行（各512ブロック、32回加算）',18,N,1)
table(42,274,[181,251,193,251],['B のSM上限','B の同時常駐上限','L2ヒット率','両方の完了までの時間'],
      [[f'{s} SM',f'{s*8} ブロック',f"{float(rows[s]['l2_pct']):.2f}%",f"{float(rows[s]['total_us'])/1000:.3f} ms"] for s in (64,8)],
      rh=42,sz=18,align='crrr',accent=((1,3),(2,2)))
pt=float(rows[8]['l2_pct'])-float(rows[64]['l2_pct'])
slow=100*(float(rows[8]['total_us'])/float(rows[64]['total_us'])-1)
takeaway(f'64 SMから8 SMに絞ると、L2ヒット率は{pt:.2f}ポイント上がったが、全体の時間は{slow:.2f}%延びた。',
         'そこで、並列性をどこまで保てるかを、ブロックを何回に分けて処理するかで判断する。',y=418)

# P11
page('SM配分アルゴリズム',
     'H100の114 SMの半分を目安に、8 SM単位で指定できる56 SMと64 SMを候補にする。',
     '通常側は全114 SMを利用でき、補助側はこの一部を共有します。'
     'Sは補助側のSM数です。CUDA Graphで起動設定を取得し、カーネルを実行せずにグリッドのブロック数を読みます。'
     '1 SMあたりの単独常駐上限はCUDAの占有率APIから取得します。DAGの始点からの最長段数と常駐上限が同じタスクを集計します。'
     '補助側の容量とGPU全体の容量の両方を満たす必要があるため、大きい方の回数を使います。'
     'ブロックの実行時間の違いや実際の同時実行数は予測しません。全配分の最適性を保証する規則ではありません。',True)
bullet(135,'依存グラフの段と、1 SMあたりの同時常駐上限が同じタスクをまとめる。')
bullet(174,'各グループで、ブロック数を一度に常駐できる上限で割り、端数を切り上げる。')
for j,(name,formula,c,bg) in enumerate([
        ('補助側の推定回数','補助側のブロック数 ÷（S × r）',B,LB),
        ('GPU全体の推定回数','全ブロック数 ÷（114 × r）',T,LT)]):
    x=42+449*j
    block(x,225,427,37,name,c,W)
    block(x,262,427,49,formula,bg,c)
center(42,317,876,37,'S ＝ 補助側のSM数　　r ＝ 1 SMあたりの同時常駐可能ブロック数',G,False)
bullet(371,'両方の制約を満たすため、2つの推定回数の大きい方を採り、全グループで合計する。')
takeaway('合計が減る場合だけ64 SMを選び、同じならL2への同時アクセスを抑えるため56 SMを選ぶ。',y=429)

# P12
page('SM配分の具体例',
     '独立した行列加算 A と B を同時に実行する。通常側 A のブロック数だけを変えて考える。',
     'P10と同様に行列加算Bは512ブロック、1 SMあたりの常駐上限は8ブロックとします。'
     '例1はP10のブロック構成です。例2は選択規則を説明するためにAを256ブロックと仮定した計算例です。'
     'Bだけならどちらの例も64 SMで1回分に収まります。例1は全体で2回分を必要とするため、64 SMに増やしても推定回数は減りません。'
     '例2では全体が1回分に収まり、Bを64 SMに増やすことで両方の制約を1回分で満たせます。'
     '実際の所要時間や実測最速の配分を示す表ではありません。',True)
bullet(136,'補助側 B は512ブロック。1 SMに最大8ブロック、GPU全体に最大912ブロックが常駐できる。')
bullet(176,'B は56 SMで最大448ブロックのため2回分、64 SMで最大512ブロックのため1回分となる。')
examples=[]
for a in (512,256):
    n=a+512
    u=ceil(n/912)
    vals=[max(ceil(512/(8*s)),u) for s in (56,64)]
    choice=64 if vals[1]<vals[0] else 56
    examples.append([f'{a} 個',f'{n:,} 個',f'{u} 回分',*[f'max({b}, {u}) ＝ {v}' for b,v in zip((2,1),vals)],f'{choice} SM'])
assert [z[-1] for z in examples]==['56 SM','64 SM']
txt(42,232,876,32,'配分の計算例　A が512個の行はP10の実験と同じ設定、256個の行は説明用の仮定',18,N,1)
table(42,277,[99,122,145,190,190,130],['A の個数','A ＋ B','GPU全体','56 SMの推定回数','64 SMの推定回数','選択結果'],
      examples,rh=42,sz=18,align='cccccc',accent=((1,3),(1,5),(2,4),(2,5)))
takeaway('A が512個なら、GPU全体で2回分が必要なため、B を56 SMに抑える。',
         'A が256個なら、B を64 SMに増やすと推定回数が2回から1回に減る。',y=419)

def render():
    assert len(pages)==6
    deck.render_pptx()
    doc=deck.render_pdf()
    contact=Image.new('RGB',(2*974,3*554),'#ccd7e6')
    cards=[]
    for i,p in enumerate(doc):
        img=p.get_pixmap()
        contact.paste(Image.frombytes('RGB',(960,540),img.samples),(7+974*(i%2),7+554*(i//2)))
        b64=base64.b64encode(p.get_pixmap(matrix=deck.pymupdf.Matrix(2,2)).tobytes('png')).decode()
        cards.append(f'<img id="p{i+7}" alt="{pages[i]["title"]}" src="data:image/png;base64,{b64}">')
        for z in pages[i]['shapes']:
            if z[0]=='text' and z[6]<17 and z[2]<505:print('small',i+7,z[6],z[5])
    contact.save(deck.OUT.with_suffix('.png'))
    deck.OUT.with_suffix('.html').write_text('<!doctype html><html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>提案手法 P7〜P12</title><style>body{margin:0;background:#ccd7e6}img{display:block;width:min(100vw, 1440px);margin:0 auto 12px}@media print{img{width:100%;break-after:page;margin:0}@page{size:landscape;margin:0}}</style>'+''.join(cards)+'</html>')

if __name__=='__main__':
    render()
