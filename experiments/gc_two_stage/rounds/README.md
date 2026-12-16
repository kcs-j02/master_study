# 静的SM配分の比較実験

[配分決定](../../../results/gc_two_stage/rounds/selection.csv) ／ [実測結果](../../../results/gc_two_stage/rounds/by_input.csv) ／ [全体集計](../../../results/gc_two_stage/rounds/summary.csv) ／ [方式間の差](../../../results/gc_two_stage/rounds/contrasts.csv) ／ [共有時のRoundsと提案の入力別比較](../../../results/gc_two_stage/rounds/rounds_vs_proposed.csv)

## H100 PCIeでの結果

[検証結果のPDF](../../../paper/gc_rounds_comparison.pdf) ／ [全1,827構成の時間と417構成のカウンタ](../../../results/gc_two_stage/rounds/measurements.csv)

- 共有時、提案はHLFNET単体に比べて時間が7.40%短縮し、L2は3.28ポイント上昇、DRAM読み出しは7.37%減少した。3つの改善がそろったのは37/63件。
- 同じ共有構成でRoundsから提案に変えると時間は1.09%短縮、L2は0.17ポイント上昇、読み出しは0.48%減少した。19件短縮、37件同一配分、7件延長。変更した26件では時間は2.63%短縮した。Even比では時間は0.78%短縮したが、L2は約0.006ポイント低かった。
- 64から56 SMに変えた11件では11件で短縮し、10件で3指標が改善した。56から64 SMに変えた10件では8件で短縮し、3指標改善は1件。24または48から56にした5件では5件で延長した。変更幅で分けた分析は事後の探索的な結果である。
- 排他条件で提案が選んだ幅を使うとRoundsから時間が0.84%延長した。主側のSMが減る条件では同じ規則を推奨できない。排他Roundsから共有Roundsへの変更だけで6.69%短縮し、排他Roundsから共有提案では7.71%短縮した。後者には実行構成の差が含まれる。
- [同点の扱い](../../../results/gc_two_stage/rounds/ties.csv)を実数上の均等（57）から丸めた均等（56）への距離に変更し、同距離なら小さい幅を選ぶと、8件でRoundsの幅が変化した。提案の共有時の短縮率は0.59%（12件短縮、14件延長）、排他時は0.70%延長。時間の平均と勝ち数の両方を確認する必要がある。

## 比較の目的

同一の依存タスク群について、HLFNETによるストリーム割当てと投入順を固定し、実行前に決めたSM数と、実行中に各群が使用できるSMの範囲を分けて比較する。計測中に配分は変えない。

- 共有条件ではストリーム0が通常ストリームで全114 SMを利用できる。ほかの最大4ストリームは1個のGreen Context（GC）で指定した s SMを共有する。ストリーム0の実行可能範囲と重なる。
- 排他条件ではストリーム0を114−s SMのGC、補助側をs SMの別のGCに置く。GPUを切り分けると、補助側を増やすだけで主側の上限も下がる。実行中のGC解放は行わない。
- [Adriaensら、HPCA 2012、§3.5](https://www1.ece.neu.edu/~ningfang/SimPaper/The%20Case%20for%20GPGPU%20Spatial%20Multitasking.pdf#page=9)は独立アプリケーションを排他的に分ける。ここでは依存DAGを主側と補助側の2群に置き換えた。原論文の選択規則に近い評価は排他条件。共有条件の既存方式は、排他条件で決定した補助側の幅だけを転用する。逆に排他条件の提案列は、共有向けに決めた幅を転用した診断である。同じ条件内の比較は配分規則の差、同じ規則で条件を変えた比較は実行構成の差を示す。

## 選択規則

[policies.py](policies.py)は時間や性能カウンタを参照せず、[起動情報](../block_validation/blocks.cuh)だけで幅を決める。DAGの深さと1 SMの最大常駐ブロック数 r が同じタスクをまとめ、組ごとに主側のブロック数 M と補助側のブロック数 A を得る。実行時間の予測やブロック間の同期を意味しない。以下の総和はこの組に対して取る。

| 方式 | 静的な決め方 |
|---|---|
| Even | 114 SMに対し、補助側に指定できる8の倍数で均等に最も近い56 SMを選ぶ。排他時の残りは58 SM。 |
| Smart Even | 各群が使えるSM数の上限を、その群の組別ブロック数の最大値と近似する。両群で上限を超えた余剰SMの合計を最小にし、同点なら均等に近づける。8未満の要求は最小8 SMになる。 |
| Rounds | 主側の回数 Σ⌈M / (r × (114−s))⌉ と補助側の回数 Σ⌈A / (r × s)⌉ を求める。どちらもEvenの回数を超えない候補で和を最小化し、同点なら均等に最も近い幅を選ぶ。候補は8〜104 SMの13通り。 |
| Rounds local | 候補を提案と同じ48・56・64 SMに限定した感度分析。 |
| 提案 | [既存実装](../block_validation/revised.cuh)のまま、Σ max(⌈A / (r × s)⌉, ⌈(M+A) / (114 × r)⌉) が56 SMから厳密に減るときだけ隣の幅に変える。48 SMでは減らないため56か64を選ぶ。 |
| 実測最短 | 評価用に各入力で51回の中央値が最小の幅を後から特定。共有は8〜112 SMの14通り、排他は8〜104 SMの13通り。各8刻み。主側にはドライバから返る残りを使う。112 SMの残りは2 SMで、排他の候補から除外。 |

主側にのみタスクがある段も集計する。形状や依存順の異なるカーネルを同じ重みで評価し、動作時間の違いは表現しない。DAGのまとめ方と8 SM刻みの制約は本評価で設けた。元論文の独立アプリケーションのシミュレーションとは条件が異なる。

## 計測と解釈

- NVIDIA H100 PCIe、114 SM。Webグラフ2、工学系疎行列5、NCC画像照合1、recursiveGaussian 1、EmbeddingBag 2、GPT-2の出力処理4、CTranslate2の出力処理48の合計63入力。[データ・カーネルの出典](../README.md)に従い、入力のハッシュを固定した。CTranslate2はWhisper tiny.en、OPUS-MT en-de、SmolLM2-135Mを各16分割。モデル全体の時間を表さない。規則を開発した入力を再利用している。
- [計画](../../../results/gc_two_stage/rounds/plans.csv)と[選択](../../../results/gc_two_stage/rounds/selection.csv)を計測前に確定。serial0は逐次、hlf0はHLFNETのGCなし。hlf56は共有で補助側56 SM、hlf-56は排他で補助側56 SMを示す。負号は排他条件の識別子。1入力につき2+14+13の29構成。異なる規則が同じ構成を選んだ場合、同じ測定値を使用する。
- 出力照合後、5回の準備実行を行い、構成の順を各ラウンドでシャッフルした。CUDAイベントによる開始から全ストリーム完了までの51回の中央値を採用。計画、GC作成・破棄、データ転送は含まない。実行時間とカウンタは別計測。
- Nsight Computeのapp-rangeで逐次、GCなし、各規則の選択幅および事後最短幅を各3回計測。キャッシュの強制消去とクロック固定は無効。L2は読み書きを含む検索セクタのヒット数をヒットとミスの和で割り、DRAM読み出しは dram__bytes_read.sum を10⁶で割ってMBに変換し、それぞれ中央値を使う。全幅で計測したのは時間であり、[全構成の表](../../../results/gc_two_stage/rounds/measurements.csv)で空欄のカウンタは未計測。
- 時間短縮率・読み出し削減率は「1 − 入力ごとの比の幾何平均」、L2差はポイント差の算術平均。正が改善。summaryの基準はHLFNET単体、contrastsの基準はbase列。oracle_gap_pctは同じ実行構成での最短比の超過率で小さいほどよい。異なる実行時間の入力を直接足さない。
- [時間の95%区間](../../../results/gc_two_stage/rounds/time_intervals.csv)は入力集合を固定し、同じ入力で基準と対象を対応させ51ラウンドを3,000回復元抽出した測定揺らぎの区間。未知の入力への一般化は評価していない。[分割検証](../../../results/gc_two_stage/rounds/heldout.csv)では偶数番号26回で比較用の最短幅を選び、奇数番号25回で時間差を再評価した。
- [別計測での再集計](../../../results/gc_two_stage/rounds/previous_run.csv)は前回の同じ63入力の共有GC測定ログを使う。L2の追い出し回数は直接計測していない。L2の改善と時間短縮が同時に起きても因果的な寄与率は分からない。

## 再現方法

保存済みの結果はプロジェクト直下で以下の2本を実行して検算する。PythonとNumPyを使う。

```bash
python3 experiments/gc_two_stage/rounds/check.py
python3 experiments/gc_two_stage/rounds/analyze.py
# PDFの再生成にはPythonのtypstとNoto Sans CJK JPを使用
python3 experiments/gc_two_stage/rounds/report.py
```

H100で再測定する場合は[入力の準備](../README.md)を済ませてから新しい作業先を使う。ビルド時のGC_ROUNDS指定は検証用の実行ファイルだけに適用される。

```bash
bin=$(mktemp -d)
out=$(mktemp -d)
src=experiments/gc_two_stage
GC_ROUNDS=1 GC_FRONTIER=1 python3 "$src/block_validation/build.py" "$bin"
GC_ROUNDS=1 GC_FRONTIER=1 python3 "$src/block_validation/run.py" "$bin" "$out"
python3 "$src/rounds/check.py" "$out"
python3 "$src/rounds/analyze.py" "$out"
```
