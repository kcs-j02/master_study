# 依存タスクの重要度に基づくストリーム割当てとSM配分を用いた単一GPU向け静的スケジューリング

反復実行するDAGを対象とする。入力はDAG、カーネル、入力規模、ブロック数、GPU。出力は投入順、各タスクのStream、依存辺に対応する完了待ち、GCの有無とSM数。配置を決める段階ではタスク実行時間を推定しない。SM配分を決める段階では、別の入力でDAG全体の所要時間を事前計測する。計画確定後は再探索も実行中の再配分も行わない。

## 手順

1. 逆トポロジカル順で重要度を計算する。終点の重要度は1。それ以外のタスクは後続タスクの重要度の最大値に1を加える。重要度は最長の依存経路上にあるタスク数であり、時間の推定値ではない。
2. 並列候補のStream数をDAGの同一レベルの最大タスク数と2の小さい方にする。先行タスクを配置済みの集合から重要度の高い順に選ぶ。同点は直接の後続数が多い方、さらに同点ならIDの小さい方を選ぶ。配置済み件数の最少のStreamに追加し、同数なら番号の小さい方を選ぶ。同じStreamでは順序を守り、別Streamの先行タスクとは完了イベントで同期する。
3. 2本の場合は同一配置でGCなしと、Stream 1のSM数を8から104まで8ずつ変えた13候補を比較する。H100 PCIeの114 SMが前提。Stream 0は通常Streamで、114から指定数を引いた値は配分計画上の数。物理的にその数に固定されない。L2容量も直接分割しない。
4. 事前計測した全体時間の中央値が最小の候補を選ぶ。同値ならGCなし、次いで基本方式の初期配分に近い方、最後に小さいSM数を優先する。初期配分は各Streamの重要度の総和を現在のSM数で割った値が大きい側に8 SMずつ追加して得る。2本の初期状態は通常10 SM、GC 8 SM。
5. 逐次を許す運用では1本のStreamでも事前計測し、中央値が並列候補以下なら逐次を選ぶ。重要度とSM配分の寄与を区別するため、2本固定の比較結果も保存する。入力規模、起動条件、コード、GPUを変更する場合は再選択する。

## 再現方法

リポジトリのルートで実行する。CUDA、Taskflow、Python 3を使用する。出力先は新しいディレクトリを指定する。

```bash
src=experiments/importance_static
build=$(mktemp -d)
bash "$src/build.sh" "$build"
python3 "$src/test_plan.py" "$build/driver" "$build/stg"
python3 "$src/plan.py" calibrate "$build/driver" "$build/run"
python3 "$src/plan.py" evaluate "$build/driver" "$build/run"
python3 "$src/summary.py" "$build/run"
python3 "$src/deploy.py" embedding "$build/driver" "$build/run"
```

既存STGへの適用例。既存のTaskflow実行器を使う。保存した計画を適用する際にはSTGと実行ファイルのハッシュおよび割当ての一致を確認する。反復ごとに実行器が初期化されるため、入力規模に応じて計測回数を調整する。

```bash
graph=benchmarks/benchmark_inputs/synthetic_mixed_chain_parallel.stg
python3 "$src/deploy.py" calibrate "$build/stg" "$build/plan.json" --stg "$graph" --reps 3
python3 "$src/deploy.py" apply "$build/stg" "$build/plan.json" --stg "$graph" --reps 1
```

STGの例は機能確認用。掲載した性能値は下記の埋め込み集約ドライバのものである。STG入力はこれまでの基本方式と異なり、この拡張実装では最大2本に制限している。

## 何を比較したか

- 独立2タスクはp.23の処理をそのまま使う。Aは24 MiB、Bは40 MiB。両者は重要度1でID順にAを先に配置する。この比較で分かるのは固定配置でのSM配分の効果。
- 依存4タスクはA→C→DとB→D。CはAの各成分にReLUを適用し、DはCとBの内積を履歴ごとに計算する。IDはB、A、C、Dの順に0、1、2、3とした。重要度順はA→CとB→Dに配置する。ID順はB→CとA→Dに配置する。IDの付け方が比較に影響する。AとBの投入順と配置の両方が変わるため、順序だけの効果には分解できない。
- 合成入力で各表65,536件、1件64個のID、128次元。シード0で各候補を3回暖機後21回計測し、中央値で選択。各条件に別のプロセスを使用した。準備・検算込みの並列候補の探索は1条件約6〜8秒。1回のGPU時間短縮をそのまま初回を含む利用時間の短縮とは主張できない。
- 計画を保存し、別の6シードで再評価。1シードにつき30回の平均を1観測とした。候補実行順は入れ替え、同一構成は観測を共有した。出力は同じ演算を逐次実行した最終出力と全ビット照合した。区間は対応差の探索的な95%信頼区間。プロファイラは使わず、2本が完了するまでのCUDAイベント時間で評価した。
- 最後に逐次を選べる場合を追加検証した。シード0で逐次の中央値と並列の中央値を比較し、別の6シードで保存した計画を実行した。実行条件を見て配分を途中変更することはない。

## 結果の読み方

[集計結果](../../results/importance_static/h100/summary.csv) の正のsavingは自動選択による時間短縮を表す。sharedは同じ重要度順でGCなし、initialは基本方式の重要度合計による初期配分、id_same_smはSM数をそろえたID順、id_tunedはID順に対して独立にSM数を選んだもの。serialは1本のStream。

| 4タスクの条件 | GCなし | 初期配分 | 同じSM数のID順 | 重要度順＋選択 | 逐次 |
|---|---:|---:|---:|---:|---:|
| 512ブロック | 1.333 ms | 0.953 ms | 1.141 ms | 0.929 ms（48 SM） | 0.807 ms |
| 8,192ブロック | 0.816 ms | 0.839 ms | 0.788 ms | 0.787 ms（64 SM） | 0.787 ms |

512ブロックでは2本固定でID順比18.5%、GCなし比30.3%短縮した。初期配分からの上積みは2.5%。逐次まで含めると1本が速い。8,192ブロックではID順も独自に配分を選ぶと0.784 msで、重要度順の一律の優位性は確認できない。

[並列計画](../../results/importance_static/h100/plans.json)・[事前計測](../../results/importance_static/h100/calibration.csv)・[比較試行](../../results/importance_static/h100/evaluation.csv)・[逐次を含めた計画](../../results/importance_static/h100/deployment.json)・[追加試行](../../results/importance_static/h100/deployment.csv)
