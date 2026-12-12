# リンク解析以外の検証　工学計算の疎行列と画像の局所分散

[発表資料](../../paper/research_explainer_slides.md) p.41以降。[既存の5条件と手順](README.md)で、公開の行列6件と画像1件をH100 PCIeで測定した。各分野から取り出した係数行列を使った勾配評価の比較であり、気象予測や回路シミュレータ全体の実行時間には換算できない。

## 入力と演算

行列はSuiteSparse Matrix CollectionのMatrix Marketファイル。行列と右辺はFP32へ変換し、対称行列の三角部分を展開した。列番号の昇順でCSR形式に格納し、非対称行列は転置用のCSRも作成した。ASIC_680kの明示的ゼロ1,232,776件は削除した。試行ベクトルxは各行列についてNumPy default_rng(604)で一様分布 [−1, 1) から生成した。

| 出典 | 分野 | 行数 | 非ゼロ数 | 右辺b |
|---|---|---:|---:|---|
| [Bourchtein/atmosmodd](https://sparse.tamu.edu/Bourchtein/atmosmodd) | 大気モデル | 1,270,432 | 8,814,880 | 付属の第1列 |
| [Sandia/ASIC_680k](https://sparse.tamu.edu/Sandia/ASIC_680k) | 回路 | 682,862 | 2,638,997 | 全要素1 |
| [Schmid/thermal2](https://sparse.tamu.edu/Schmid/thermal2) | 定常熱伝導 | 1,228,045 | 8,580,313 | 付属 |
| [CEMW/tmt_sym](https://sparse.tamu.edu/CEMW/tmt_sym) | 電磁場 | 726,713 | 5,080,961 | 全要素1 |
| [AMD/G3_circuit](https://sparse.tamu.edu/AMD/G3_circuit) | 回路 | 1,585,478 | 7,660,826 | 全要素1 |
| [Wissgott/parabolic_fem](https://sparse.tamu.edu/Wissgott/parabolic_fem) | 移流拡散反応 | 525,825 | 3,674,625 | 付属 |

疎行列では ½‖Mx − b‖² の勾配を計算する。A = Mx、B = Mᵀb、C = MᵀA の3回の疎行列ベクトル積を、[NVIDIA CCCL](https://github.com/NVIDIA/cccl)のCUB DeviceSegmentedReduce::Sumで処理した。各行が1区間で、係数と対応するベクトル要素の積を入力イテレータで生成する。D = C − B はThrust transform。対称行列4件を先に測定し、配置固定のB先よりA先が遅かったため、AとBで異なる配列を読む非対称行列2件を追加した。事後に選んだ探索例である。

[DIV2K](https://data.vision.ee.ethz.ch/cvl/DIV2K/) は検証用0801の原寸RGB画像1枚。各画素値を255で割り、各色平面について端を除く全3×3窓の母分散を求める。Aは画素値の二乗、Bは元画像の窓内合計、Cは二乗画像の窓内合計、DはC/9 − (B/9)²。AとDがThrust transform、BとCがCUBの区間和。出力数は8,278,356。各窓を独立の区間として計算する実装であり、共有メモリを活用した専用画像カーネルとの比較はしていない。

GPUカーネルの本体は公開ライブラリのものを用い、演算式、イテレータ、データ形式、タスク分割と実行制御は本研究で定義した。主実験では条件ごとに同じ4タスクを実行し、通常Stream 1本の逐次、ID順、配置固定でB先、重要度順でGCなし、重要度順＋GCを比較した。GCはStream 1のみ48 SM、Stream 0は通常。CUDAの優先度はすべて0。先頭イベントからD完了までを各条件3回予熱、30回測定、8プロセスで反復した。GPU時間はそれぞれ30回の平均をさらに8組で平均。入力は各対象1件の反復である。Nsight ComputeのApplication Range Replayでは1条件8区間を一括取得した。時間測定とは別で、リプレイを追加の標本に数えない。

固定した4タスクでは全条件の最終出力を逐次GPUとビット比較し、各入力の提案手法の出力全体をCPU倍精度の参照値とも照合した。疎行列の参照値はCSRに変換する前の座標データから Mᵀ(Mx − b) を計算した。ベクトルの相対誤差 ‖GPU − CPU‖₂ / ‖CPU‖₂ は最大7.17×10⁻⁸未満。係数が大きいASIC_680kでは参照値の絶対値が最大約3.42×10¹²で、絶対誤差は最大約2.13×10⁵。画像はFP64の窓ごとの分散と比較し、最大絶対誤差3.28×10⁻⁷未満。詳細は[対称行列と画像](../../results/numeric_priority/cpu_check.txt)、[非対称行列](../../results/numeric_priority/general/cpu_check.txt)を参照。

## 比較結果

表は全てms。最初の5条件は同じ4タスク。最右列は勾配を直接計算する別の実装。

| 入力 | 逐次 | ID順 | 配置固定・B先 | 重要度順・GCなし | 重要度順＋GC | 残差先・逐次 |
|---|---:|---:|---:|---:|---:|---:|
| atmosmodd | 6.927 | 9.985 | 6.871 | 6.923 | 6.607 | 4.578 |
| ASIC_680k | 3.434 | 4.963 | 3.455 | 3.394 | 3.402 | 2.268 |
| thermal2 | 6.281 | 9.060 | 5.805 | 6.276 | 5.933 | 4.184 |
| tmt_sym | 3.958 | 5.692 | 3.665 | 3.948 | 3.774 | 2.583 |
| G3_circuit | 8.450 | 12.166 | 7.827 | 8.441 | 8.059 | 5.604 |
| parabolic_fem | 2.722 | 3.917 | 2.529 | 2.703 | 2.589 | 1.794 |
| DIV2K | 25.017 | 25.011 | 29.345 | 24.995 | 29.375 | 対象外 |

### 配置とSM配分を固定した場合

| 入力 | L2ヒット率（B先 → A先） | DRAM読出量（B先 → A先、MB） | 時間変化 |
|---|---:|---:|---:|
| atmosmodd | 80.59 → 85.48% | 250.53 → 174.00 | −3.84% |
| ASIC_680k | 83.14 → 86.60% | 76.37 → 56.65 | −1.52% |
| thermal2 | 84.08 → 84.18% | 181.23 → 181.06 | +2.20% |
| tmt_sym | 83.79 → 83.93% | 100.03 → 98.82 | +2.97% |
| G3_circuit | 86.30 → 86.34% | 168.47 → 167.55 | +2.95% |
| parabolic_fem | 86.60 → 86.71% | 70.34 → 69.49 | +2.40% |
| DIV2K | 90.42 → 90.36% | 166.03 → 166.24 | +0.10% |

- 非対称行列の2件では、投入順だけを変えた場合に全8反復で時間、L2ヒット率、DRAM読み出し量が改善した。Nsight Systemsで確認したBとCの重なりはatmosmoddで1.525 → 4.160 ms、ASIC_680kで0.947 → 2.144 ms。両者が同じ転置配列の近い位置を読めばL2のデータを再利用できる可能性がある。アドレス単位の再利用は測定しておらず、L2の変化だけで短縮した時間は分離できない。
- 対称行列は元配列と転置配列を共有する。thermal2のB先ではAとBが3.795 ms重なり、A先ではBとCが3.792 ms重なった。どちらの組でも同じ行列を読む。4件ともA先でのL2ヒット率の上昇は0.15ポイント未満で、時間が延びた。
- GCの効果を切り分けると、重要度順でGCなしからGCありにした場合、atmosmoddは4.57%短縮、ASIC_680kは0.24%増加だった。DIV2KではGC側で実行するBの終了が27.149 → 31.972 msに遅れた。BとCは別々の画素配列を読み、L2ヒット率も上がらなかった。プロファイラ付きの区間は通常計測と区別する。
- 勾配だけを必要とする場合の対照として、残差 r = Mx − b を先に求めて Mᵀr を計算する方式を同じCUBとThrustで別途実装した。行列積は2回。30回 × 8プロセスの平均時間は6件全てで提案手法より29.5〜33.3%短かった。演算順序が異なるため全出力をCPU倍精度で照合し、相対誤差は7.06×10⁻⁸未満。結論は特定の4タスクを維持した場合の順序・配置・GCの比較に限定する。

[非対称行列の集計](../../results/numeric_priority/general/summary.csv)・[対称行列と画像の集計](../../results/numeric_priority/summary.csv)・[非対称の実行履歴](../../results/numeric_priority/general/trace_summary.csv)・[対称と画像の実行履歴](../../results/numeric_priority/trace_summary.csv)・[残差を先に求めた逐次実行](../../results/numeric_priority/residual.csv)・[図](../../paper/numeric_priority.svg)。

## 再現

[実験環境](README.md)に加えてNumPy、Pillow、Matplotlibを使用。ダウンロードした6行列と画像アーカイブはNUMERIC_SHA256SUMSで照合する。初回の測定では対称行列と画像用のプログラムに転置配列への対応を追加して非対称行列を実行した。再現版では同じソースを両群で使用し、対称行列ではポインタを共用する。

```bash
bash experiments/public_priority/reproduce_numeric.sh /tmp/num_priority /tmp/numeric_results
```

取得済みの計測結果を再集計する場合は次を使用する。行列積2回の対照はresidual.csvのmean_msを入力別に8行平均する。

```bash
python3 experiments/public_priority/report.py results/numeric_priority --numeric
python3 experiments/public_priority/numeric_plot.py results/numeric_priority paper/numeric_priority.svg
```
