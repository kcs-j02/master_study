# EmbeddingBagとSM配分の評価

[EmbeddingBagのsum演算](https://docs.pytorch.org/docs/stable/generated/torch.nn.EmbeddingBag.html)を対象に、独立した2つの埋め込み表を集約する。合成データによるカーネル評価で、モデル全体の精度や推論時間は測定していない。CUDA実装は[cuEmbedの解説](https://developer.nvidia.com/blog/accelerating-embedding-lookups-with-cuembed/)を参考にした。

## 再現手順

H100 PCIe（114 SM、L2 50 MiB）で他のGPUジョブを停止した状態で、リポジトリのルートから新しい出力先を指定する。環境にはTaskflow、CUDA、Nsight Compute、Nsight Systemsと性能カウンタへのアクセスが必要。

```bash
bash experiments/gc_l2/reproduce.sh /tmp/embedding-confirm
```

保存済みの測定結果は次のコマンドで再集計できる。

```bash
python3 experiments/gc_l2/summarize.py results/gc_l2/confirm
python3 experiments/gc_l2/timeline.py results/gc_l2/confirm
```

## 実験条件

- 実行引数はGCのSM数、A・Bの容量（MiB）、A・Bの履歴長、ブロック数、先行投入する表（0がA）、反復数。SM数0は両方とも通常Stream。GCありではBだけにSM数を指定し、Aは通常Streamに置く。反復数0はNsight Computeで1回分を囲む。SM数だけ指定すると探索用に複数条件を走らせる。
- 128次元FP32、表ごとに独立した一様な疑似乱数のID列、1ワープで1件を加算。各スレッドはfloat4で連続する4成分を読み、ループを8段展開する。各表の有効範囲を先頭行から指定する。メモリの確保と初期化は計測外。検証用に各出力の1成分をCPUで再計算する。
- mainは24・40 MiB、65,536件、64 ID、512ブロック、Bを32 SMに制限。gridは8,192ブロックに変更、tunedは8,192ブロックで64 SMに変更。reducedは表だけ12・24 MiBに変更。longは4,096件、1,024 IDに変更して総参照数を固定した。各条件で両タスクを1回ずつ起動してウォームアップする。
- summary.csvのelapsed_msは共通開始イベントから両Streamの終了イベントの遅い方まで。プロファイラを使わず30反復の平均を1観測とし、別プロセスでGCの実行順を交互に変えた6組を比較。差はGCあり−なし。lowとhighは対応差の探索的な95%信頼区間。シードを変えた入力分布の変動は含まない。
- Nsight Computeのapp-rangeで両処理を合わせたセクタヒット率とDRAM読み込み量を測定する。各条件内で同じ命令数とブロック数を確認。timeline.csvはNsight Systemsで取得したカーネルの開始・終了時刻に基づく別測定で、交差区間をoverlap_msとする。L2の競合そのものを時間に換算することはできない。

## 探索結果の扱い

results/gc_l2直下のembedding-*.csvはSM数、表サイズ、履歴長、起動順、グリッドを変えた予備試行。各行はGCのSM数、表の容量2つ、履歴長2つ、ブロック数、投入順、反復番号、開始からA終了・B終了・全体終了までのms。先頭の設定ログは除外する。sweep-*.csvは別候補のcuBLAS内積計算（search.cu）。予備試行と確認実験は分離した。32・64 SMは手動選択で、スケジューラによる自動決定ではない。
