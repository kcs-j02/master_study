# 課題1　HLFNETのタスク配置を固定したSM配分の評価

[提案手法と評価例 P6〜14](../../../paper/gc_sm_overview.pdf) ／ [スライドP6〜23](../../../paper/gc_sm_frontier.pdf) ／ [4方式と各入力の最速配分](../../../results/gc_two_stage/frontier/comparison.csv) ／ [全1,008通りの実測値](../../../results/gc_two_stage/frontier/measurements.csv) ／ [集計](../../../results/gc_two_stage/frontier/summary.csv)

## 何を比較したか

NVIDIA H100 PCIe（114 SM、L2 50 MiB）上で、逐次実行、HLFNET単体、HLFNET＋56 SM固定、HLFNET＋提案配分を比較した。各条件のタスクと入力は共通。HLFNETでは終端までの段数を優先し、GCの有無や配分を変えてもストリームと投入順を変えない。通常側は114 SMを使え、補助側は最大4本で1つのGCを共有する。両側のSMは重なり得る。コピーの再現実験では別々のGCを使う。

- [提案規則](../block_validation/revised.cuh)は、DAGの段と1 SM当たりの最大常駐ブロック数 r ごとに、補助側と全体で何回分の常駐枠が必要かを求める。各組で大きい値を取り、全組の合計が56 SMより少ないときだけ64 SMを選ぶ。48 SMの推定値は56 SM以下には改善しない。実行時間や性能カウンタを選択に使わない。
- [配分決定記録](../../../results/gc_two_stage/frontier/choices.csv)の guard_sm が提案の決定。計測前に[ブロック構成](../../../results/gc_two_stage/frontier/layers.csv)と[全投入順](../../../results/gc_two_stage/frontier/plans.csv)を固定し、以前の決定との一致も確認した。入力63条件のうち48条件はCTranslate2の3モデル各16分割。モデルは出力処理のみ。規則の開発に使った入力を再測定しており、未知の入力への汎化は検証していない。
- 評価用に8〜112 SMを8基刻みで全14通り測った。ここでの最速は各入力でGPU時間中央値が最小の共有GC。逐次とGCなし、異なるタスク配分、複数GCや余りのSM群を使った割当ては探索に含めない。[分割テスト](../../../results/gc_two_stage/frontier/probe.csv)で112 SMの明示指定はエラー915になったため、その条件に限り cuDevSmResourceSplitByCount を使った。全配分で接続したストリームのSM数を照合した。
- 63 × 16 ＝ 1,008通りで参照出力を照合した。固定と提案が同じなら同じ測定値を使う。5回の準備後、方式順を毎回入れ替えて51回測定した。GPU時間はCUDAイベントによる開始から最後のストリーム完了までの中央値。GC作成・破棄、計画、入出力転送を含まない。
- Nsight Compute 2025.4.1のapp-rangeで3回ずつ別計測し、各指標の中央値を採用した。アプリは読み書きを含む全検索セクタのヒット数をヒット数とミス数の和で割った。DRAMは dram__bytes_read.sum を10⁶で割った読出量（MB）。キャッシュをフラッシュせず、クロック固定なし。入力別の比は幾何平均、L2ポイント差は算術平均。表の平均MBと比の幾何平均で分母が異なる。
- *_time.csv は入力名、実行方式、ラウンド番号、時間（ms）。*_profile.csv は入力名、実行方式、ラウンド番号、L2ヒット数、L2ミス数、DRAM読出バイト数。serial0 は逐次、hlf0 はGCなし、hlf数字 は補助側のSM数を示す。

## 結果

| 方式 | 逐次比 | 平均L2 | 平均DRAM読出 | 14配分中の最短との時間差 |
|---|---:|---:|---:|---:|
| 逐次 | 1.000倍 | 58.71% | 130.20 MB | +14.44% |
| HLFNET | 1.036倍 | 57.25% | 150.50 MB | +10.49% |
| HLFNET＋固定56 SM | 1.121倍 | 61.26% | 118.40 MB | +2.09% |
| HLFNET＋提案配分 | 1.130倍 | 61.24% | 118.48 MB | +1.30% |
| 参考　各入力の実測最速 | 1.144倍 | 61.44% | 116.91 MB | 0% |

- HLFNET単体比で59件短縮し、時間比の幾何平均で8.31%短縮。43件でL2上昇・DRAM読出減少・時間短縮がそろった。L2は平均3.99ポイント上昇し、DRAM読出量は比の幾何平均で8.65%減った。L2改善だけの因果的な寄与は特定していない。
- 固定配分から64 SMへ変えた10件では8件短縮、2件延長。全63件の追加短縮は0.77%、変更した10件で4.75%。全体のL2差は−0.02ポイント、DRAM読出量は約0.01%増加した。固定配分はHLFNET単体より60件で速く、短縮件数は提案より1件多い。[95%区間](../../../results/gc_two_stage/frontier/intervals.csv)は入力集合を固定し、各入力の51ラウンドを対応付けて5,000回復元抽出した。
- 提案は実測最速に15件で一致し、56件が5%以内。条件別に提案時間を最短時間で割り、幾何平均から1を引いた差が1.30%。偶数ラウンド26回だけで比較用の最速配分を選び、奇数25回で両者を比較すると差は1.17%。CTranslate2以外の15条件では全試行で最短との差が0.94%。
- P24以降は別の試験。同じ入力でも時間やカウンタ値は異なる。提案したタスク配分とSM配分を両方変えた差を、今回のSM配分単独の効果と混同しない。

## 先行研究の追試

[Elvingerら、SoCC 2025、図3](https://anakli.inf.ethz.ch/papers/gpu_interference_socc25.pdf#page=4)を参考に、独立したコピーを2本実行した。論文はH100 NVLの64 / 68 SMで各16 MBのとき対象1本が単独の2.15倍。今回は56 / 58 SMの各SMに1ブロック、1,024スレッドで各32回コピーした。Aの単独比は各8、16、28 MiBで1.21、2.80、1.30倍。3サイズの中央で最大となる傾向を確認した。ハードウェアと条件が違うため倍率の一致は主張しない。

[実測表](../../../results/gc_two_stage/frontier/copy_summary.csv)で2本全体の逐次と同時を比較すると、各16 MiBではL2読み出しヒット率が84.45%から0.47%へ下がり、DRAM読出量は89.44 MBから1,070.38 MBに増え、時間が41.79%延長した。コピーのL2は読み出しセクタのみ。P17は[別の開始時刻診断](../../copy_interference/README.md)であり、[Demouthの解説](https://developer.nvidia.com/blog/cuda-pro-tip-minimize-the-tail-effect/)を参考に、終盤に残るブロックを検討した。

## 再現

プロジェクト直下で実行する。[主実験](../README.md)と同じカーネルと入力が必要。入力は results/gc_two_stage/fixed.sha256 と照合する。出力先は新しいディレクトリを使う。集計だけの場合は最後のコマンドから出力先の引数を外すと保存済みログを読む。

```bash
bin=$(mktemp -d)
out=$(mktemp -d)
src=experiments/gc_two_stage
nvcc -O3 -std=c++17 -arch=sm_90 "$src/frontier/probe.cu" -lcuda -o "$bin/probe"
"$bin/probe" > "$out/probe.csv"
nvcc -O3 -std=c++17 -arch=sm_90 "$src/frontier/copy32.cu" -lcuda -o "$bin/copy32"
bash "$src/frontier/copy.sh" "$bin/copy32" "$out"
GC_FRONTIER=1 python3 "$src/block_validation/build.py" "$bin"
GC_FRONTIER=1 python3 "$src/block_validation/run.py" "$bin" "$out"
python3 "$src/frontier/analyze.py" "$out"
```

## NCC画像照合でSM数を絞りすぎたときの負荷

P8〜10は[行列加算の実験](../matrix_add/README.md)を用いる。以下は画像照合の追加診断である。

[SM別の集計](../../../results/gc_two_stage/frontier/ncc_activity.csv) ／ [Nsight Computeの記録](../../../results/gc_two_stage/frontier/ncc_activity.log)

元の試験と同一の実行ファイルを使い、各条件を3回ずつ追加計測した。全範囲で199,748ブロック、87,513,664命令だった。各試行でSM別の累計起動ブロック数と稼働サイクル数の最大値をそれぞれ取り、3回の中央値を表に用いた。2つの最大値を記録したSMが同じであるとは限らない。56 SMから8 SMに絞ると、最大ブロック数が3,292個から20,307個に増え、最大稼働サイクル数が1,488,605から6,559,417に増えた。少数のSMへの処理の集中と整合する。

横ぼかしの同時実行上限は起動設定から計算した理論値。L2・DRAMとGPU時間は元の全配分試験の値を使用した。追加計測でプロファイラが記録した範囲の経過時間を通常のGPU時間に含めていない。L2改善と並列性低下の寄与時間は個別には推定していない。

上記の実験でビルドした実行ファイルと出力ディレクトリを指定して再現できる。

```bash
ncu --replay-mode app-range --clock-control none --cache-control none --csv --page raw --print-units base \
    --metrics sm__cycles_active.sum,sm__cycles_elapsed.avg,sm__inst_executed.sum,sm__ctas_launched.sum,gpu__time_duration.sum,lts__t_sectors_lookup_hit.sum,lts__t_sectors_lookup_miss.sum,dram__bytes_read.sum \
    "$bin/ncc" pipeline profile > "$out/ncc_activity.log"
python3 experiments/gc_two_stage/frontier/activity.py "$out"
```
