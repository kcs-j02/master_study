# GCによるSM配分がL2キャッシュの再利用とDAG実行時間に与える影響

**通常実行では[ブロック数を使う修正版](../gc_l2_study/applications/shared_gc/revised.cuh)を使用する。** 補助側のGCを56 SMから64 SMに広げて推定回数が減る場合だけ64 SMを選ぶ。H100 PCIeでは63条件中53件が56 SM、10件が64 SMとなった。提案配置ではGCなし比でGPU時間が8.43%短縮し、L2ヒット率は平均4.06ポイント上昇した。56 SM固定比の追加短縮は0.79%。実行前の時間計測は使わない。

[修正版のスライド](../paper/gc_summary_slides.pdf#page=11) ／ [全63条件の集計](../results/gc_two_stage/adopted/summary.csv) ／ [実行方法と配置比較](../experiments/gc_two_stage/README.md)

[旧56 SM固定の統合報告書・全8ページ](../paper/gc_summary.pdf) ／ [ブラウザ版](../paper/gc_summary.html) ／ [63条件の比較表](../results/gc_two_stage/summary/all63.csv) ／ [診断と再現手順](../experiments/gc_two_stage/summary/README.md)

[再帰ガウシアンの時間内訳](../paper/gc_gaussian.pdf) ／ [転置のSM別分析](../paper/gc_transpose.pdf)

[GCの高速化と既存スケジューラの比較・全63条件](../paper/gc_two_stage.pdf) ／ [ブラウザ版](../paper/gc_two_stage.html) ／ [計測方法と実装](../experiments/gc_two_stage/README.md)

## 関連実験の記録

[事前計測を使わない配分と検証結果](applications/static_pair/README.md)

[旧個別配分と全112条件の比較](applications/wave_validation/README.md)

[全16方式の測定記録](applications/pdf_comparison/README.md)

[固定配分の選別と再検証](applications/sm_select/README.md) ／ [56 SM共有の予備検証](applications/shared_gc/README.md)

[個別GCと122条件の測定結果](applications/dag_share/README.md)

[個別配分と全112条件の実測](applications/cache_wave/README.md)

[1配分の決定・GCの再利用と実測結果](applications/paired/README.md)

[実装と計測結果](applications/hybrid/README.md) ／ [両側GCの全配分比較](applications/sm_sweep/README.md)

[音声認識・英独翻訳・言語モデルの追加評価](applications/README.md) ／ [報告書（PDF）](../paper/gc_applications_report.pdf)

**同時に処理する画像の量をGCで抑えると、再利用する画素がL2に残りやすくなり、DRAMからの読み直しを減らせるか。** この仮説を検証するため、同一の画像処理DAGについて、GCの有無とSM配分だけを変えた。基準はGCなしの2ストリーム実行。逐次実行も別に測定した。

![L2ヒット率・DRAM読み出し量・DAG実行時間と画像サイズごとの速度比](gc_l2.png)

[追加実験では、DAGの依存辺をデータ依存の近似として、後続タスクの配置順とGCの効果を分けて検証した。](edge/README.md)

[公式CUDAカーネル4件と公開入力で、GCと依存辺優先の効果を分けて検証した結果](public_apps/README.md)

[最大5並列でタスク配置とSM配分を同時探索した結果と、8 SM単位の制約の実機検証](joint/README.md)

[公開版llm.cのGPT-2出力処理と画像処理2件で、GCの有無とSM配分を比較した追加実験](additional_apps/README.md)

[GC自体の効果と、CPA・HEFT・LPT・キャッシュ容量厳守法に対する提案法の効果を分けた実機評価](methods/README.md)

## 16,384画素の結果

時間はプロファイラを外した101回の中央値。L2ヒット率とDRAM読み出し量はNsight Computeで別に3回測定した中央値。SM数は照合側 / 統計量側の順。MBは10⁶バイト。

| 条件 | SM数 | L2ヒット率 | DRAM読み出し量 | DAG時間 | GCなしからの短縮率 |
|---|---:|---:|---:|---:|---:|
| 逐次 | 全114 | 12.36% | 2,201 MB | 1.242 ms | −1.41% |
| GCなし・2ストリーム | 全114を共有 | 11.35% | 2,232 MB | 1.225 ms | 基準 |
| GC・ほぼ均等 | 56 / 58 | 71.73% | 509 MB | **0.862 ms** | **29.60%** |
| GC・依存段数に比例 | 32 / 82 | **80.21%** | **424 MB** | 1.040 ms | 15.05% |
| GC・逆配分 | 82 / 32 | 48.23% | 1,244 MB | 0.876 ms | 28.44% |

GCのほぼ均等な分割ではL2ヒット率が60.38ポイント上昇し、DRAM読み出し量が77.2%減少した。実行時間の四分位範囲はGCなしで1.221〜1.228 ms、均等分割で0.858〜0.865 msだった。逐次実行に対しては1.44倍、GCなしの2ストリームに対しては1.42倍の速度となった。

## なぜ均等配分のほうが速いか

![各分岐の完了時刻](branch_timing.png)

16,384画素で両分岐の完了時刻を追加計測した。照合側は1カーネルで同じ画像に16個のテンプレートを適用する。統計量側は3カーネルだが、画素全体を読むのは平均と二乗和の2回で、最後の逆平方根は画像ごとに1回で済む。段数比例では先に終わる統計量側に82 SMを割り当てていた。

| 共通の開始時刻からの経過時間 | 段数比例 | 均等配分 |
|---|---:|---:|
| 照合完了 | 1,035.7 µs | 857.6 µs |
| 統計量完了 | 171.5 µs | 208.8 µs |
| 合流後の正規化完了 | 1,041.5 µs | 863.5 µs |

各条件101回すべてで照合側が後に完了した。照合側を32 SMから56 SMに増やすと、照合完了が178.1 µs早まり、全体も178.0 µs短縮した。統計量側は37.2 µs遅くなったが、合流時刻を左右しなかった。統計量を実行せず照合だけを測った場合も、32 SMで875.9 µs、56 SMで716.6 µsだった。照合側の並列度を確保する利点が、32 SMでの高いL2ヒット率と少ないDRAM読み出し量による利点を上回ったと解釈できる。SM内の演算とメモリ待ちの寄与は分離していない。

追加計測はCUDAイベントで各分岐の終了を記録した別の試行。カーネル起動までの待ちも含む。元の計時方法で再測定した中央値は均等0.862 ms、段数比例1.040 msだった。照合単独の測定は各DAG実行直後に行うため、キャッシュ初期状態が異なり、単独と並列の差をそのまま競合時間とは扱えない。

[分岐別の試行](branches_16384.csv) ／ [元の計時方法による再測定](baseline_check_16384.csv) ／ [描画スクリプト](branch_timing.py)

## なぜSM数を絞るとL2に残りやすいか

1. 照合カーネルは1ブロックで画像1枚を担当し、同じ画素列をテンプレートごとに計16回参照する。同時に動くブロックが多いほど、再度参照するまでに他の画像のデータがL2へ流入する。
2. 実機のL2容量は50 MiB。16,384画素のfloat画像は1枚64 KiBで、照合カーネルの同時常駐上限は1 SMあたり8ブロック。照合側で同時に扱う画像だけを数えると、全114 SMを使えた場合の上限は57 MiB、56 SMでは28 MiB、32 SMでは16 MiBとなる。これは常駐上限から求めた概算で、実測したL2占有量ではない。統計量側とテンプレートもL2を使う。
3. [CUDA Green Contexts](https://docs.nvidia.com/cuda/cuda-programming-guide/04-special-topics/green-contexts.html) は各ストリームが使えるSMを制限する。L2は両者で共有する。観測されたL2ヒット率の上昇とDRAM読み出し量の減少は、SM制限で画素の再利用が進んだという仮説を支持する。実行の重なりやメモリ帯域の使い方も変わるため、短縮時間のうちL2単独の寄与率は未分離。

## スケジューリングへの示唆

- **GCの効果**は同じストリーム、同じ依存関係、同じ起動順で比較した。16,384画素では3種類すべてのGC配分がGCなしを上回る。
- **配分規則の効果**は均等分割との比較で判断する。32 / 82ではL2ヒット率が最大になる一方、照合側のSM数が少なく、56 / 58より遅い。1段対3段という依存段数だけでは計算量や再利用量を表せない。今回のDAGではストリーム割当ては固定しているため、重要度による割当ての優位性は未検証。
- **適用範囲**も確認した。4,096画素ではGCなしでもL2ヒット率が85.50%で、均等分割にすると0.105 msから0.166 msに延びた。32,768画素の32 / 82ではヒット率が14.01%から72.81%に上がっても時間短縮は0.05%にとどまった。16,384画素は測定した11サイズから選んだ効果の大きい一例で、全サイズの結果は図とCSVに掲載した。
- 今回の各配分は固定規則で、実行時間やカウンタを割当てに使わない。新たに画像サイズなどから再利用量を見積もる場合は、既存方式にも同じ情報と選択可能な配分を与え、未使用の入力で評価する。

## 処理と実験の再現

入力は乱数種を固定した合成画像2,048枚と、平均0・ノルム1の合成テンプレート16個。画像1枚と同じ大きさのテンプレートを照合し、全32,768個の正規化相互相関を求める。公開データセットの測定や最適化済みライブラリの評価は含まない。

- ストリームAが各画像と16テンプレートの内積を計算する。
- ストリームBが画像ごとに平均、平均との差の二乗和、その平方根の逆数を順に求める。
- BがAの完了を待って内積に逆数を乗じる。テンプレートの平均が0なので分子で画像の平均を差し引く項は消える。全条件の全出力を逐次版と照合し、先頭画像の全スコアをCPU倍精度計算とも照合した。

H100 PCIe、114 SM、CUDA 13.1、Nsight Compute 2025.4.1。各サイズで10回ウォームアップ後、5条件の順序を各回シャッフル。CUDAイベントで両分岐の開始前から合流完了までを計時した。入力生成、転送、GC作成、スケジュールの決定は含まない。ウォームアップ結果は配分の選択に使わない。

[Nsight ComputeのApplication Range Replay](https://docs.nvidia.com/nsight-compute/ProfilingGuide/index.html#application-range-replay) を使用し、カーネルの並列実行を維持したままDAG全体を計測した。L2は共有資源のため、値は各GCに個別帰属させていない。L2全体は lts__t_sector_hit_rate.pct、読み出し限定は lts__t_sector_op_read_hit_rate.pct、DRAM読み出し量は dram__bytes_read.sum。キャッシュの強制消去とクロック固定は行わず、各再実行で同じウォームアップを行った。カウンタは16,384画素で3回、4,096・32,768画素で各1回取得し、その他のサイズでは時間だけを測った。

[実装](ncc.cu) ／ [集計表](summary.csv) ／ [16,384画素の全試行](time_16384.csv) ／ [カウンタ1](profiles/) ／ [カウンタ2](profiles_2/) ／ [カウンタ3](profiles_3/)

保存済み結果と分けて再測定するには、このディレクトリから次を実行する。H100、CUDA、GPUカウンタへのアクセス、Python 3を使用する。描画にはMatplotlibとNoto Sans CJK JPを使用する。

```sh
mkdir rerun && cd rerun
nvcc -O3 -arch=sm_90 -std=c++17 ../ncc.cu -L/usr/local/cuda/lib64/stubs -lcuda -o ncc
bash ../sweep.sh ./ncc
bash ../profile.sh ./ncc 32768 4096 16384
DEST=profiles_2 bash ../profile.sh ./ncc 16384
DEST=profiles_3 bash ../profile.sh ./ncc 16384
python3 ../summarize.py
python3 ../figure.py
./ncc 16384 branches > branches_16384.csv
./ncc 16384 time > baseline_check_16384.csv
python3 ../branch_timing.py
```
