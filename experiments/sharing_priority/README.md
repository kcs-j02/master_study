# GCとタスク投入順を分離した比較

[スライド p.45〜50](../../paper/research_explainer_slides.md)の再現用。H100 PCIeで同じ入力、タスク、ストリーム配置のままGCと投入順を変えた。対象は [Webグラフ4件](../public_priority/README.md) と [疎行列6件・画像1件](../public_priority/NUMERIC.md)。結果はこの4タスクの形と入力での探索的評価である。

## 取得できる情報と実装の境界

[TaskSpec](../../benchmarks/common/task_graph_common.hpp)は配列の範囲を持たない。[現行の配置関数](../scheduler_comparison/scheduler_algorithms.hpp)が取り出す情報はIDと先行タスクだけである。例えばA → C → D、B → D はBとCが同じ入力を読むかどうかを表さない。全11入力とも同じDAGを持つ。

[compare.cu](compare.cu) の inputs は、実行前に実際の引数をタスクごとの読出し範囲に変換するアダプタである。カーネルの作成者が引数の意味と長さを明示する。未知のバイナリからの自動復元は行わない。読出しと書込みを区別し、今回の共有判定は複数のタスクに共通する入力だけを対象とする。

- グラフでは行オフセット、隣接列番号、値ベクトルを登録する。p.38のID列だけの容量とは異なる。
- 疎行列ではCSRの行オフセット、列番号、係数、値ベクトルを登録する。対称行列でMと転置が同じ実体を指すことを引数の範囲から検出する。行列名や対称性ラベルは選択に使わない。
- 画像のAとBは原画像、Cは二乗画像を参照する。異なるバッファと判定する。
- [sharing.hpp](sharing.hpp) では先頭アドレスから要素数 × 型サイズの半開区間を作る。各タスク内で区間を併合して重複を除き、2タスクの積集合の長さを合計する。測っているのは共有可能な範囲である。アクセス頻度、間接参照先、参照順序、実際のL2ヒット数は分からない。

実システムではポインタが未決定なら、確保単位のバッファID、データの版、オフセット、長さ、アクセス区分をDAG生成時に登録できる。別名参照は共通の確保IDにそろえ、同じ領域の書き換えは版を区別する。今回の配列は計測中に再確保されず、共有入力が書き変わることもない。共有情報の欠落を共有なしと扱うと誤判定になるので、未登録なら事前計測かDAGだけの方式へ切り替える。

## 静的な選択規則と対照

実行先は最長経路長で優先順位を決め、割当て済み件数が少ないストリームを選ぶ。AとCを通常側、BとDを第2ストリームに置く。AとBの順位を配置前に逆転すると実行先も入れ替わるため、ここでは配置後の投入順にだけ共有情報を使う。BはGC側の独立タスクで、CはAに依存する。

1. 共有量を S(A,B)、S(B,C) とする。S(A,B) > 0 かつ S(A,B) ≥ S(B,C) ならB先、その他はA先。先行の対称行列実験でB先が速かったことから、正の同量はB先とした。これは今回のDAGに対する仮説で、一般のDAGにおける最適性は示していない。
2. 共有情報がなければ同じ配置で両順序を各3回予熱後5回測り、中央値が小さい方に固定する。入力ごと、GC設定ごとに最初のプロセスで一度だけ選択した。選択に使った時間は評価サンプルから除外した。予熱を含む16回は追加の実行費用であり、単発実行なら元の重要度順またはHLFNETを使える。
3. 上記のどちらも実行計画は下表のrankかbfirstに帰着する。評価時の計画ごとの時間を共有し、同じ計画を別の独立試行に数えていない。事前測定で決めた選択は [decisions.csv](../../results/sharing_priority/decisions.csv) に保存した。スケジューラのCPU処理時間は含まない。

| 計画 | 投入順 | 通常Stream 0 | Stream 1 |
|---|---|---|---|
| rank | ABCD | A C | B D |
| bfirst | BACD | A C | B D |
| hlf | ABCD | A C D | B |
| scf | BACD | B C D | A |
| id | BACD | B C | A D |

Stream 1だけを通常またはGC 48 SMに変更した。Stream 0は通常で66 SMに制限していない。すべてCUDAの優先度設定は0。IDはB=0、A=1、C=2、D=3。5計画の順番を各入力・各組でシャッフルし、各条件3回予熱後30回。GC設定ごとに別プロセスを使い、通常とGCのどちらを先に測るかを8組で交互に入れ替えた。各計画の最終出力は逐次GPUと全ビット一致した。

## 主な結果と限界

[前回のWeb](../../results/web_priority/summary.csv) と [対称行列・画像](../../results/numeric_priority/summary.csv)、[非対称行列](../../results/numeric_priority/general/summary.csv) でrankが通常2本よりGC 48 SMで短時間だった7件を先に区別した。今回の結果で選び直していない。7件はweb-Google、web-BerkStan、atmosmodd、thermal2、tmt_sym、G3_circuit、parabolic_fem。残りはweb-Stanford、web-NotreDame、ASIC_680k、DIV2K。

| 48 SM固定での比較 | 前回GCが効いた7件 | 全11件 |
|---|---:|---:|
| 元のA先固定のHLFNET比 | 0.024%増加 | 0.027%増加 |
| 共有情報による選択のHLFNET比 | 1.47%短縮 | 0.94%短縮 |
| 共有情報による選択のSCFNET比 | 35.18%短縮 | 29.81%短縮 |
| 共有情報による選択のA先固定比 | 1.49%短縮 | 0.96%短縮 |
| 共有情報による選択のB先固定比 | 2.11%短縮 | 0.13%増加 |
| 事前計測による選択のHLFNET比 | 1.47%短縮 | 2.54%短縮 |

- 配置を固定したA先とB先の差の絶対値は7件で通常2本なら最大2.8 μs、GCを使うと62.2〜264.5 μsだった。GCが有効な入力でも、順序によって得られる効果は異なる。[交互作用](../../results/sharing_priority/interaction.csv) は (B先 − A先) のGCありとなしの差を記録する。
- 共有版のHLFNET比は対称行列4件で2.14〜2.90%短縮、Webの2件と大気モデルは0.02〜0.03%増加した。後者3件ではHolm補正後の有意差を確認できなかった。HLFNETはDの配置だけがrankと異なるため、SCFNET比だけを根拠に優先度の新規性を主張できない。
- 事前計測が共有版と異なる順序を選んだ2件は小規模Webグラフ。全11件で共有版はB先固定を上回らない。反復できるなら事前計測で固定する方法が有力だが、GCそのものを使うかどうかは別の問題である。今回の二択に逐次やGCなしは含めていない。
- 測定中のリンク先IDや行列係数のL2への残存は直接確認していない。過去のL2測定と今回の投入順による時間差を区別する。規則を考案した入力と評価した入力は同じで、未知の入力、別のGPU、異なるDAGへの一般化は未確認。p.44の残差を先に求める計算法のほうが速いという結論も維持される。

[各組の平均](../../results/sharing_priority/paired.csv)、[入力別](../../results/sharing_priority/summary.csv)、[全体](../../results/sharing_priority/aggregate.csv)、[検定](../../results/sharing_priority/tests.csv)を参照。短縮率は 100 × (1 − 時間比の幾何平均)。検定は各入力8組の対応差の両側t検定で、11件 × 7比較にHolm補正。信頼区間は補正前の95%区間。既存入力での探索的分析である。

## 比較論文

- [Adam, Chandy, Dickson, A comparison of list schedules for parallel processing systems, 1974](https://authors.library.caltech.edu/records/376rf-v3s31)。HLFNETとSCFNETのGPU向け実装を直接比較した。単位タスクの最早空き枠を選び、同点はIDで解決する。[実装の詳細](../scheduler_comparison/README.md)。
- [Bramas, LAHeteroprio, 2019](https://doi.org/10.7717/peerj-cs.190)。データ所在と優先順位を組み合わせる関連研究。[StarPU公式チュートリアル](https://starpu.gitlabpages.inria.fr/tutorials/2024-05-Saclay/C.html)はデータハンドルとアクセス区分の登録例を示す。
- [Li, Narayana, El-Ghazawi, 2015](https://arxiv.org/abs/1511.07983)。資源の利用状況を考慮して独立カーネルの投入順を選ぶ。今回のような依存を持つDAGに適用する場合は実行可能な候補に限定する変更が必要になる。
- [Bakita, Anderson, nvtaskset, 2025](https://doi.org/10.4230/LIPIcs.ECRTS.2025.21)。GPUの空間分割を扱う。今回はLAHeteroprio、Liらのアルゴリズム、nvtaskset自体との性能比較はしていない。

## 再現

[公開カーネルの実験](../public_priority/README.md) と [数値計算の実験](../public_priority/NUMERIC.md) で用意した入力ディレクトリを指定する。過去の集計表は対象群の区別にのみ使用する。

```bash
bash experiments/sharing_priority/reproduce.sh /tmp/public_gpu_eval /tmp/num_priority /tmp/sharing_results
```

取得済みのログから再集計する場合は次を使う。

```bash
python3 experiments/sharing_priority/report.py results/sharing_priority
python3 experiments/sharing_priority/plot.py results/sharing_priority paper/sharing_priority.svg
```
