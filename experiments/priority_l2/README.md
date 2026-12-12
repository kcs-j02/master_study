# 重要度に基づく投入順とStream配置の比較

同じGPU、入力、カーネル、依存関係、StreamごとのSM設定で、投入順と割当てを変えたときの実行時間、L2のセクタヒット率、DRAM読み出し量を比較する。4タスクとも静的配置で、A→C→DとB→Dが依存辺。B、A、C、Dに順にID 0、1、2、3を与え、終点までの経路長はAが3、BとCが2、Dが1となる。

## 比較の読み方

| 実験名 | 投入順 | 通常Stream 0 | GCのStream 1（48 SM） |
|---|---|---|---|
| id | B A C D | B → C | A → D |
| rank | A B C D | A → C | B → D |
| submit | B A C D | A → C | B → D |
| place | A B C D | B → C | A → D |

- idとrankの比較はp.26〜29の実装をそのまま使う。AとBの実行先も入れ替わるため、各タスクが使えるSM数は変わり得る。
- submitとrankの比較では全タスクのStreamを固定し、AとBの投入順だけを変える。placeとrankの比較では投入順を固定し、配置だけを変える。後者2つは効果を切り分ける対照条件である。
- idは特定の番号順による対照。CUDAのStream優先度値は変更していない。AとBはともに512ブロック、各256スレッド。GCの有無やSM数をアプリごとに選び直していない。Stream 0は通常Streamであり、66 SMだけに制限されてはいない。
- ID順と重要度順が一致する番号付けなら、この並べ替えによる差は生じない。重要度が高い経路と、同時参照量を減らすのに有利な処理が一致するかは入力や構造にも依存する。

## 評価対象

全処理は独自のCUDA実装で、候補を同一DAGにそろえて比較した。実サービスのトレースや製品全体の推論時間は使用していない。

- rec は[推薦モデルの埋め込み集約](https://developer.nvidia.com/blog/accelerating-embedding-lookups-with-cuembed/)。65,536件の履歴について2表から64行ずつ128次元ベクトルを加算し、片方にReLUを適用して内積を求める。
- graph は[異種グラフでの関係別集約](https://www.dgl.ai/dgl_docs/en/1.1.x/generated/dgl.nn.pytorch.HeteroGraphConv.html)。宛先65,536頂点に対し、各関係から64件ずつ参照元を引き、辺の重みを掛けて128次元特徴を足す。Aの出力にReLUを適用した後、Bと足して64で割る。重みと接続先は疑似乱数。実グラフのハブ構造は再現していない。
- color は[3次元の色変換表による画像補正](https://developer.nvidia.com/gpugems/gpugems2/part-iii-high-quality-rendering/chapter-24-using-lookup-tables-accelerate-color)。4,096×2,048画素の2画像に113³、137³格子の表を使い、8点から三線形補間。Aだけ各RGB成分に x/(1+x) を適用し、Bと半分ずつ混合する。入力色は画素ごとに生成したため、自然画像とは局所性が異なる。
- search は[ベクトル距離計算](https://github.com/facebookresearch/faiss/wiki/Implementation-notes)を使った画像・文章の候補再評価。65,536クエリに各64候補。128次元の画像の二乗距離と文章の内積を別に計算し、exp(−距離²/128)＋内積/128が最大の候補IDを返す。候補IDは両表で共通。スコアは本実験向けに定義した。

## 再現と検証

H100 PCIe（114 SM、L2 50 MiB）で実行した。リポジトリのルートで次のコマンドを使う。再測定時は空いているGPUと新しい出力先を使う。

```bash
bash experiments/priority_l2/reproduce.sh /tmp/priority-l2-run
python3 experiments/priority_l2/report.py results/priority_l2/validation
```

1. pilotは入力シード0の探索試行。validationでは別の8シードを用い、対照と提案で入力をそろえた。各実行で最終出力を同一カーネルの逐次実行と全ビット比較した。これはスケジュールによる結果の変化を検出する検証である。
2. timingはプロファイラなし。1シード・1条件ごとに新規プロセスで3回暖機し、30回の共通開始イベントからDの終了までの時間を平均した。入力準備とGC作成、検算は含めない。シードごとに実行する条件の順番を入れ替えた。
3. profileはNsight ComputeのApplication Range Replay。4タスクを1範囲とし、4シードずつ2回に分けて計測し、2回目は条件の順序を反転した。リプレイ回数を標本数に含めない。同じ入力の各方式で命令数とブロック数が同一であることを集計時に確認する。
4. traceはNsight Systemsの別試行。1シード・各30回のGPU上のカーネル開始・終了を取得し、AとBの重なりとCの開始待ちを算出する。二つのカーネルが同時に存在する区間は、同じキャッシュ行を競合している区間と同義ではない。
5. summary.csvの差はrank−対照。msとread_bytesは負、l2_pctは正なら改善。l2_pctは全セクタ、read_hit_pctは読み出しのみのL2ヒット率。比率は各入力の値の平均。lower、upperは8組の対応差から求めた探索的な95%信頼区間。多重比較補正を行っておらず、同じプロセス内の4範囲に共通する環境変動もあり得る。
