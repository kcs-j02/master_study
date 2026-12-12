# 公開GPUカーネルと実データを用いた依存タスクの検証

[スライド](../../paper/research_explainer_slides.md) p.34〜37 の再現用。単一のH100 PCIeで、重要度に基づくストリーム割当てとGreen Context（GC）の組合せを比較した。公開GPUカーネル本体を使用し、データ前処理、4タスクの組合せ、呼出しと同期は本研究で設計した。研究の対象はこのGPU区間であり、推薦精度、画像品質、アプリケーション全体の所要時間は評価していない。

## 結果

[主実験の集計](../../results/public_priority/summary.csv)では、全対象でID順より時間が短くなった。逐次実行を上回り、かつID順から平均L2ヒット率も上がったのはweb-Googleのリンク集計のみだった。

| 対象 | 逐次 | ID順 | 重要度順＋GC | 逐次比の時間変化 | ID順比の時間変化 | L2の差（重要度順 − ID順） | DRAM読出量の変化（ID順比） |
|---|---:|---:|---:|---:|---:|---:|---:|
| web-Google | 3.736 ms | 5.449 ms | **3.514 ms** | −6.0% | −35.5% | +2.51ポイント | −29.2% |
| MovieLens | **0.226 ms** | 0.248 ms | 0.239 ms | +6.0% | −3.7% | −0.37ポイント | +2.8% |
| DIV2K | **0.210 ms** | 0.280 ms | 0.212 ms | +1.1% | −24.3% | −0.03ポイント | +0.1% |

[入力別の測定値](../../results/public_priority/paired_inputs.csv)を使うと、投入順のみ変える比較もできる。重要度順の配置に固定し、B先からA先に変更すると、web-Googleは3.737 → 3.514 ms、L2は89.26 → 91.62%、DRAM読み出しは81.33 → 58.76 MBとなった。8反復すべてで3指標が改善した。MovieLensは5.6%、DIV2Kは3.9%時間が延びた。

[追加実験の集計](../../results/public_priority/controls/summary.csv)では重要度順も再測定した。下表は同じ投入順でGCを有効にしたときの変化。両方とも2ストリームでタスクと論理ストリーム番号の対応を固定した。

| 対象 | 通常2本 | 通常＋GC 48 SM | 時間変化 | L2ヒット率 | DRAM読出量の変化 |
|---|---:|---:|---:|---:|---:|
| web-Google | 3.748 ms | **3.517 ms** | −6.2% | 89.56 → 91.69% | −26.2% |
| MovieLens | **0.224 ms** | 0.239 ms | +7.0% | 83.58 → 83.48% | +4.1% |
| DIV2K | **0.200 ms** | 0.212 ms | +6.0% | 49.86 → 49.77% | +0.3% |

web-Googleでは追加実験の逐次実行と比べても、3.737 → 3.517 ms、L2は89.72 → 91.69%だった。AとBの実行先だけを入れ替えた対照では4.207 msを要した。各比較で他の設定を固定したため、各差を加算して総短縮時間の内訳にすることはできない。

## データと計算

- [SNAP web-Google](https://snap.stanford.edu/data/web-Google.html) の全875,713頂点、5,105,039有向辺を使用。行がリンク元、列がリンク先の隣接行列Gとその転置をCSR形式で保持する。出次数x、入次数yから A = Gᵀx、B = Gy、C = GA、D = C + B を計算。A、B、Cは[CCCL](https://github.com/NVIDIA/cccl)のCUB DeviceSegmentedReduce::SumとThrustのpermutation_iteratorで実行する。実験用のリンク集計であり、反復収束を含むHITSの性能とは区別する。出典はGoogle Programming Contest（2002）、J. Leskovec ほか [Community Structure in Large Networks](https://arxiv.org/abs/0810.1355)（2009）。
- [GroupLens MovieLens 20M](https://grouplens.org/datasets/movielens/20m/) のTag Genome（10,381本 × 1,128次元）と評価履歴を使用。特徴がある映画を64本以上評価した72,064人からID昇順の32,768人を選び、4,096人ずつ8組に分割。各人の直近32本の平均Aと、その前の32本の平均Bを[NVIDIA cuEmbed](https://github.com/NVIDIA/cuEmbed/blob/792db47311f4556bda205da2e9c7a00df5bbcf5b/cuembed/include/embedding_lookup.cuh)のEmbeddingForward（kMean）で計算する。C = 2A、D = C − B。評価時刻と映画IDを使い、評価点は重みに使わない。F. Maxwell Harper and Joseph A. Konstan, [The MovieLens Datasets: History and Context](https://doi.org/10.1145/2827872), 2015。[利用条件とTag Genomeの出典](https://files.grouplens.org/datasets/movielens/ml-20m-README.html)を参照。
- [DIV2K validation HR](https://data.vision.ee.ethz.ch/cvl/DIV2K/) の0801〜0808を原寸のままRGB平面に分ける。値を255で割り、平面間の混色防止とブロック境界のためゼロで埋める。[CUDA Samples convolutionSeparable](https://github.com/NVIDIA/cuda-samples/blob/0ec046d5e99d7214cc8e9fbac2cc1e66f3019878/cpp/2_Concepts_and_Techniques/convolutionSeparable/convolutionSeparable.cu)の行・列カーネルを元のブロック形状で指定ストリームへ投入。半径8、標準偏差2の正規化ガウス係数でAは横方向、Cは縦方向に処理。Bは元画像を2倍し、D = B − C で鮮鋭化する。Eirikur Agustsson and Radu Timofte, [NTIRE 2017 Challenge on Single Image Super-Resolution: Dataset and Study](https://data.vision.ee.ethz.ch/cvl/DIV2K/), 2017。
- 各タスクの出力はFP32。要素ごとの加減算にはThrust transformを使用する。実データや利用者の履歴は結果フォルダに含めない。

## スケジュールと測定

[既存の静的スケジューラ](../scheduler_comparison/scheduler_algorithms.hpp)の search_dag_structure を使用。A → C → D と B → D の単位コストの最長経路長から、重要度をA=3、B=C=2、D=1とする。同順位ならIDが小さい順に選ぶ。IDはB=0、A=1、C=2、D=3。CUDAのストリーム優先度はすべて0。Stream 0は通常ストリームで、66 SMに制限する設定は行っていない。GCはStream 1に48 SMを割り当てる。L2容量は分割していない。

| 名前 | 投入順 | Stream 0 | Stream 1 | 比較対象 |
|---|---|---|---|---|
| rank | A B C D | A C | B D、GC | 重要度順 |
| id | B A C D | B C | A D、GC | 投入順と配置を変更 |
| submit | B A C D | A C | B D、GC | 投入順のみ変更 |
| place | A B C D | B C | A D、GC | AとBの配置のみ変更 |
| nogc | A B C D | A C | B D、通常 | GCのみ解除 |
| serial | A B C D | A B C D | なし | 逐次実行 |

1. データ準備・転送・GC作成後に3回予熱し、先頭イベントからDの完了イベントまでをCUDAイベントで30回測る。各組で方式と対象の実行順をシャッフルした。30回の平均を1件とし、8件を等しく平均する。web-Googleは同じ全グラフを8回別プロセスで測ったため、グラフ間のばらつきを示さない。
2. Nsight ComputeはApplication Range Replayで4タスクを一括測定。4区間ずつ2バッチ。リプレイを標本数に加えない。キャッシュの強制クリアとクロック固定を無効にしているため、計測状態の変動は残る。L2は lts__t_sector_hit_rate.pct、読み出し専用は lts__t_sector_op_read_hit_rate.pct、DRAMは dram__bytes_read.sum。MBは10⁶バイト。全方式で同一入力の起動ブロック数が一致した。実行命令数は完全には一致していない。
3. Nsight Systemsは先頭入力で各30回。CUDA APIの発行順からタスクを同定し、ストリーム配置と依存先の完了を確認した。[タイムライン](../../paper/public_priority_graph.svg)は最初のカーネル開始を原点とする。計測負荷があるため通常計測の時間と区別する。
4. 全測定で各入力の最終出力を逐次GPU実行とビット比較した。先頭入力はCPU倍精度演算とも比較し、最大絶対誤差はリンク集計0、映画6.10×10⁻⁷未満、画像3.81×10⁻⁷未満。[照合ログ](../../results/public_priority/cpu_check.txt)を参照。
5. summary.csvのrelative_pctは100 × (重要度順の平均 − 対照の平均) / 対照の平均。時間では負値が短縮。L2のポイント差はrank_minus_baselineを使う。lowerとupperは8組の対応差についての探索的な95% t区間。多重比較補正は行っていない。プロファイルは同一プロセス内の区間を含み、反復の独立性には限界がある。

[実行履歴](../../results/public_priority/trace_summary.csv)ではweb-GoogleのBとCの重なりがID順0 ms、配置固定のB先0.905 ms、重要度順2.315 msだった。両者は同じ約20.42 MBのリンク先ID列を読むので、同じ時期に処理するとL2で再利用できる可能性がある。ヒットしたアドレスは特定していない。L2改善が短縮時間の何割を説明するか、他の入力でも同じかはこの測定からは決まらない。

## 再現

実測環境はNVIDIA H100 PCIe 114 SM、ドライバ610.43.02、CUDA 13.1.115、CUB・Thrust 3.1.4、Nsight Compute 2025.4.1、Nsight Systems 2025.5.2。Python 3、NumPy、Pillow、Taskflowヘッダー、curl、tar、OpenSSLとGPUカウンタへのアクセスが必要。各データの利用条件に従い、ローカル作業用ディレクトリと新規の結果ディレクトリを指定する。取得したファイルはSHA256SUMSで照合する。

```bash
export TASKFLOW_INC=/home/kobayashi/taskflow
bash experiments/public_priority/reproduce.sh /tmp/public_gpu_eval /tmp/public_priority_results
```

収集済みのログから表と図を再生成する場合はGPUとデータの再取得は不要。nsys exportを用いる。

```bash
python3 experiments/public_priority/report.py results/public_priority
python3 experiments/public_priority/plot.py results/public_priority paper/public_priority_graph.svg
```

## 追加検証　web-Googleに近い有向Webグラフ3件

[スライド](../../paper/research_explainer_slides.md) p.38〜40。Stanford SNAPでページを頂点、ハイパーリンクを有向辺として配布しているWebグラフを選んだ。全辺を使い、元IDを昇順で連番化し、各頂点内で入力のリンク順を保った。Googleも同じ実験内で再測定した。前回と同じバイナリ入力になったことを確認した。

| グラフ | 頂点 | 有向辺 | 逐次 | ID順 | 配置固定・B先 | 重要度順・通常2本 | 重要度順＋GC |
|---|---:|---:|---:|---:|---:|---:|---:|
| [web-Google](https://snap.stanford.edu/data/web-Google.html) | 875,713 | 5,105,039 | 3.736 | 5.452 | 3.739 | 3.747 | **3.515** |
| [web-BerkStan](https://snap.stanford.edu/data/web-BerkStan.html) | 685,230 | 7,600,595 | 3.211 | 4.590 | 3.161 | 3.201 | **3.007** |
| [web-Stanford](https://snap.stanford.edu/data/web-Stanford.html) | 281,903 | 2,312,497 | **1.028** | 1.545 | 1.048 | 1.055 | 1.149 |
| [web-NotreDame](https://snap.stanford.edu/data/web-NotreDame.html) | 325,729 | 1,497,134 | 0.907 | 1.391 | 0.902 | **0.898** | 0.984 |

時間の単位はms。1グラフにつき5条件、各条件で3回予熱後30回計測を8プロセス。表はプロファイラなしの平均値で、GCを使う条件は前回と同じ48 SM。入力、GPUカーネル、スケジューラと計測方法はp.34のリンク集計と共通。比較対象は同じグラフを反復した結果であり、BerkStanとStanfordには収集ドメインの重なりもある。データの出典は各リンク先のStanford SNAP、NotreDameはR. Albert、H. Jeong、A.-L. Barabási（1999）。

### web-BerkStanでの比較

| 比較対象 | 提案での時間短縮率 | L2ヒット率の変化 | DRAM読み出し量の変化 |
|---|---:|---:|---:|
| 逐次実行 | 6.4% | 76.45 → 81.19% | 107.62 → 75.73 MB |
| ID順＋GC | 34.5% | 75.60 → 81.19% | 109.68 → 75.73 MB |
| 配置固定・B先＋GC | 4.9% | 75.78 → 81.19% | 106.00 → 75.73 MB |
| 重要度順・GCなし | 6.1% | 76.78 → 81.19% | 105.57 → 75.73 MB |

4つの比較で、いずれも8反復すべてで時間とDRAM読み出し量が減り、L2ヒット率が上がった。特に配置とGCを固定してB先からA先にすると、A完了は1.888 → 1.107 msに早まり、同じ30.40 MBのリンク先ID列を読むBとCの重なりは0.818 → 1.976 msに増えた。Bが終わる時点でCも完了しており、Bの後に残るCの処理がなくなった。L2で同じID列を再利用できた可能性がある。区間値はNsight Systemsの30回平均で、通常実行時間やNsight Computeのカウンタとは別計測。

一方、B先からA先への変更でStanfordもBとCの重なりが0.203 → 0.687 ms、NotreDameも0.013 → 0.517 msと増えたが、時間はそれぞれ9.7%、9.1%延びた。両方とも逐次のL2ヒット率は95%以上だった。重なりが増えても高速化を保証しない。L2の改善だけが寄与した時間や、高速化が起きる規模の境界は特定できない。

[入力の特徴](../../results/web_priority/inputs.csv)・[集計表](../../results/web_priority/summary.csv)・[反復別の値](../../results/web_priority/paired_inputs.csv)・[実行履歴](../../results/web_priority/trace_summary.csv)・[比較グラフ](../../paper/web_priority.svg)・[CPUとの照合](../../results/web_priority/cpu_check.txt)。各条件の最終出力は逐次GPUと全ビット一致した。元の辺リストから計算したCPU倍精度の値と比較すると、BerkStanは最大絶対誤差2、最大相対誤差1.18×10⁻⁷未満で、残り3件は完全に一致した。

### 再現方法

上記環境に加えてグラフ描画にMatplotlibを使用。データはローカル作業用ディレクトリに取得し、WEB_SHA256SUMSで照合する。Webグラフ用の再現スクリプトは映画や画像のデータを必要としない。

```bash
bash experiments/public_priority/reproduce_web.sh /tmp/public_gpu_eval /tmp/web_priority_results
```

収集済みのログを再集計して描画する場合は次を使う。

```bash
python3 experiments/public_priority/report.py results/web_priority --web
python3 experiments/public_priority/web_plot.py results/web_priority paper/web_priority.svg
```

## 工学計算と画像処理への拡張

[大気モデル・回路・熱伝導・電磁場・移流拡散と画像の局所分散の検証](NUMERIC.md)にp.41〜44の入力、計測結果、再現手順をまとめた。
