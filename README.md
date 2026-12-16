# 単一GPU向けタスクスケジューリング手法の評価

[発表スライド・全74枚（PowerPoint）](paper/gc_summary_slides.pptx) ／ [スライドPDF](paper/gc_summary_slides.pdf) ／ [目次](paper/gc_summary_slides.pdf#page=2) ／ [ブラウザで発表](paper/gc_summary_slides.html)

[課題1の既存手法 P7](paper/gc_summary_slides.pdf#page=7) ／ [提案手法と評価例 P6〜14](paper/gc_sm_overview.pdf) ／ [提案手法とSM配分の評価 P6〜23](paper/gc_sm_frontier.pdf) ／ [実測最速との差と4方式の比較](results/gc_two_stage/frontier/comparison.csv) ／ [全14配分の計測手順](experiments/gc_two_stage/frontier/README.md)

[手法別のグラフと表・P54〜74](paper/gc_method_cases.pdf) ／ [ブラウザ版の一覧](paper/gc_summary_slides.html#54) ／ [追加実験の条件と再現手順](experiments/gc_two_stage/method_cases/README.md)

[アプリケーション別のSpeedup（P25）](paper/gc_summary_slides.pdf#page=25) ／ [グラフ画像](paper/gc_application_times.png) ／ [同じ7例のメモリ指標と時間（P26）](paper/gc_summary_slides.pdf#page=26) ／ [全63条件の総合比較](results/gc_two_stage/adopted/scheduler_pairs.csv)

**通常実行では[ブロック数を使う修正版](gc_l2_study/applications/shared_gc/revised.cuh)を使用する。** 補助側のGCを56 SMから64 SMに広げて推定回数が減る場合だけ64 SMを選ぶ。H100 PCIeでは63条件中53件が56 SM、10件が64 SMとなった。提案配置ではGCなし比でGPU時間が8.43%短縮し、L2ヒット率は平均4.06ポイント上昇した。56 SM固定比の追加短縮は0.79%。実行前の時間計測は使わない。 [再測定結果](results/gc_two_stage/adopted/summary.csv)

[旧56 SM固定の統合報告書・全8ページ](paper/gc_summary.pdf) ／ [ブラウザ版](paper/gc_summary.html) ／ [63条件の比較表](results/gc_two_stage/summary/all63.csv) ／ [診断と再現手順](experiments/gc_two_stage/summary/README.md)

[再帰ガウシアンの時間内訳](paper/gc_gaussian.pdf) ／ [転置のSM別分析](paper/gc_transpose.pdf)

[GCの高速化と既存スケジューラの比較・全63条件](paper/gc_two_stage.pdf) ／ [ブラウザ版](paper/gc_two_stage.html) ／ [計測方法と実装](experiments/gc_two_stage/README.md)

## 関連実験の記録

[付録・再現実験（P42〜53）](paper/gc_summary_slides.pdf#page=42) ／ [ブラウザ版](paper/gc_summary_slides.html#42)

[付録・最後の2ブロックとL2の再利用（P51〜53）](paper/gc_summary_slides.pdf#page=51) ／ [全9サイズの診断結果](results/copy_interference/reuse/summary.csv)

[114・112ブロックの比較と各112ブロックの3条件（スライド45〜48）](paper/gc_summary_slides.pdf#page=45) ／ [実験記録](experiments/copy_interference/README.md) ／ [起動数変更の効果](results/copy_interference/block_compare/block_effect.csv)

[事前計測を使わない配分と検証結果](gc_l2_study/applications/static_pair/README.md)

[旧個別配分と全112条件の比較](gc_l2_study/applications/wave_validation/README.md)

[全16方式の測定記録](gc_l2_study/applications/pdf_comparison/README.md)

[固定配分の選別と再検証](gc_l2_study/applications/sm_select/README.md) ／ [56 SM共有の予備検証](gc_l2_study/applications/shared_gc/README.md)

[個別GCと122条件の測定結果](gc_l2_study/applications/dag_share/README.md)

[個別配分と全112条件の実測](gc_l2_study/applications/cache_wave/README.md)

[1配分の決定・GCの再利用と実測結果](gc_l2_study/applications/paired/README.md)

[実装と計測結果](gc_l2_study/applications/hybrid/README.md) ／ [両側GCの全配分比較](gc_l2_study/applications/sm_sweep/README.md)

音声認識・英独翻訳・言語モデルの出力処理について、[追加実験の報告書](paper/gc_applications_report.pdf)と[全56条件の測定記録・再現手順](gc_l2_study/applications/README.md)を掲載しています。

前回のGPT-2評価は[実験報告書（PDF・11ページ）](paper/gc_scheduling_report.pdf)と[測定記録・再現手順](gc_l2_study/methods/README.md)にまとめています。以下はSTGベンチマークによる別の評価です。

## 研究背景

生成AIをはじめとするGPU利用アプリケーションの普及に伴い、単一GPU上の計算資源を効率的に利用することが求められています。依存関係を持つタスクグラフでは、独立したタスクを複数のCUDA Streamへ配置することで並列実行でき、タスクグラフ全体の実行時間（makespan）を短縮できます。

一方、複数のCUDA Streamで実行されるタスクは、GPUのStreaming Multiprocessor（SM）を共有します。そのため、タスクの同時実行によるSM資源の競合によって個々のタスクの実行時間が変化し、重要な依存経路上のタスクが遅延すると、並列性を活用していてもmakespanが増加する可能性があります。CUDA Green Contextを利用すると、Contextごとに使用可能なSM数を制限でき、Stream間のSM資源配分を制御できます。

## 既存研究と課題

既存研究のKeSCoは、タスクの依存関係を考慮して複数のCUDA Streamへタスクを配置し、Stream間の同期を減らすことで並列実行を実現します。しかし、既存手法ではStreamごとのSM資源配分を明示的に行わず、全StreamがGPUのSMを共有します。そのため、SM資源の競合が重要タスクの実行を遅延させる可能性があります。

また、SM使用率が同程度であっても、タスクグラフの構造やSM配分の偏りによってmakespanには差が生じます。特に、重要度の高いタスクへSMを集中させるだけでは、各Streamの処理量が同程度で並列性の維持が重要なタスクグラフにおいて、SM数の少ないStreamがボトルネックになる場合があります。したがって、タスクの重要度、依存構造、Stream間の並列性、SM資源配分を同時に考慮して実行構成を選択する必要があります。

本リポジトリでは、逐次実行、既存のStream配置、既存配置へのGreen Context適用、およびタスク重要度に基づくStream配置とSM配分を行う提案手法を同一のSTGベンチマークで比較し、makespanとGPU資源利用状況の観点から評価します。

## 目的

本研究では、依存関係を持つStatic Task Graph（STG）を対象に、タスクの重要度を考慮したCUDA Streamへの配置と、StreamごとのSM資源配分を組み合わせる静的スケジューリング手法を評価します。重要度の高いタスクへ必要なSMを確保して依存経路の遅延を抑えながら、残りのSMで独立タスクの並列実行を維持し、STG全体のmakespanを短縮できるかを検証します。

## 結果

以下は、STGベンチマークの測定結果です。実行時間は各ベンチマークと手法の組合せを33回実行し、先頭3回のウォームアップを除いた30回の平均を示します。エラーバーは平均の95%信頼区間です。

### 実行時間

#### 実アプリケーション由来ベンチマーク

![実アプリケーション由来ベンチマークの実行時間比較](results/method_comparison_figures/result_BENCHMARK/all_benchmark_execution_time_comparison.png)

#### 合成STG

![合成STGの実行時間比較](results/method_comparison_figures/RESULT_stg/all_stg_execution_time_comparison.png)

実アプリケーション由来ベンチマークでは、Image ProcessingとHITSで提案手法が最短でした。一方、Vector Square、Black-Scholes、Deep LearningではExistingが提案手法より短く、Machine LearningではSequentialが最短でした。HITSでは、SpMVの読み取り完了前に反対分岐のdivideが同じベクトルを上書きできる不足依存を修正しました。さらに全出力要素の有限性・非負性、正規化和、authority/hub間の最大絶対差、および代表要素を検証し、4方式×33回の全実行でPASSを確認しました。合成STGでは、提案手法が5種類すべてで最短でした。Mixed Chain + Parallelは251.30 ms、Sequential Chainは367.33 msであり、GPU上の最初のタスク開始から最後のタスク終了までをCUDA Eventで測定した値です。

### SM使用率

SM使用率は、Nsight Systemsで取得した`SMs Active [%]`です。初期化カーネルを除き、対象タスクの最初のCUDAカーネル開始から最後の終了までを測定区間とし、その区間内のサンプル平均を示します。

#### 実アプリケーション由来ベンチマーク

![実アプリケーション由来ベンチマークのSM使用率比較](results/method_comparison_figures/sm_utilization/kesco_sm_active_comparison.png)

#### 合成STG

![合成STGのSM使用率比較](results/method_comparison_figures/sm_utilization/stg_sm_active_comparison.png)

合成STGでは提案手法が最短となりましたが、SM使用率の高さだけでmakespanを説明することはできません。重要な依存経路の進行、Stream間の負荷分散、SM配分を合わせて評価する必要があります。

元データは`results/benchmark_evaluation/latest-all/all_results.csv`、`results/method_comparison_figures/correctness_validation.csv`、`results/method_comparison_figures/sm_utilization/sm_active_results.csv`にあります。`status=validation_failed`の行は、正しい出力を確認できないため性能比較から除外します。これらの結果と図は評価スクリプトを再実行すると更新されます。

HITSの検証詳細を確認する場合は、`STG_VALIDATION_VERBOSE=1`を付けて実行します。正規化和、全要素の有限性・非負性、authority/hub間の最大絶対差、および代表要素の値がログへ出力されます。

```bash
STG_VALIDATION_VERBOSE=1 ./proposed_method/main \
  benchmarks/KESCO/BENCHMARK_hits/hits.stg
```

### KESCO入力のSMスケーリング

KESCO由来6入力について、Green Contextで割当SM数を8～112 SM（8 SM刻み）および114 SMへ変更し、ベンチマーク全体と個別CUDAカーネルの処理時間を測定します。各点は5回のウォームアップ後、21回のCUDA Event測定の中央値です。

```bash
cd /home/kobayashi/main/master_study/benchmarks/kesco_sm_scaling_benchmark
./run.sh
```

結果は`results/method_comparison_figures/kesco_sm_scaling/`へCSVと折れ線グラフとして出力します。

提案手法のStage 4では、KESCO由来タスクに対してこの測定のカーネル別median
時間を使用します。8～64 SMの測定点を直接参照し、中間値は線形補間、64 SM
以上は64 SM時間で飽和させます。合成STGは従来のblock-passモデルを維持します。
実測モデルは現在の固定入力・64 block構成・測定GPU専用であり、別の入力サイズや
GPUへ一般化するには再プロファイルが必要です。

## 考察

提案手法は、長い依存チェーンと並列タスクが混在する合成STGで有効でした。特にMixed Chain + Parallelでは251.30 msとなり、Existingの394.27 msより短くなりました。ただし、実アプリケーションでは同じ傾向は得られず、カーネル特性とDAG構造に依存します。

Sequential Chainでも提案手法が最短でしたが、4手法のSM使用率は約55.7～55.9%でほぼ同じでした。この結果は、SM使用率を高めることだけでなく、依存関係に沿った実行順序やスケジューリングによる待ち時間の削減もmakespanに影響することを示しています。

合成STGでは提案手法が全5種類で最短でしたが、実アプリケーションで最短となったのはImage ProcessingとHITSの2種類でした。したがって、提案手法の有効性をすべての入力へ一般化することはできません。

実アプリケーションでは、カーネルごとのSMスケーリング特性が一様ではなく、提案手法の予測と実測の差が残っています。HITSでは全要素検証を追加し、正規化された2本の出力ベクトルが全方式で有限・非負かつ整合することを確認しています。

以上から、提案手法は重要な依存経路と並列タスクが明確に分かれる構造では有効ですが、すべてのSTGに一律に適用できるとは限りません。今後は、カーネルごとのSMスケーリング特性、Streamごとの処理量、複数の重要経路、Green Contextの生成・同期コストを予測モデルへ取り込み、通常Streamを用いる既存構成も含めて実行構成を選択する必要があります。

## 比較手法

次の4手法を同じベンチマーク入力で比較します。

| フォルダ | 手法 | 概要 |
|---|---|---|
| `sequential_method/` | Sequential | 全タスクを逐次実行する基準手法 |
| `existing_method/` | Existing | INDEX順ready-listと依存元Stream継承で通常CUDA Streamへ配置 |
| `existing_method_green_context/` | Existing + GC | Existingと同じ配置にGreen Contextの均等SM配分を適用 |
| `proposed_method/` | Proposed | タスク重要度による配置と、固定配置に対するSM配分探索を実施 |

## 使用したベンチマーク

評価には、実アプリケーションをもとにした6種類のベンチマークと、タスクグラフの構造を制御した5種類の合成STGを用います。実アプリケーション由来のベンチマークでは実際の処理に近いタスク構成を、合成STGでは並列度や依存関係の違いがスケジューリング性能に与える影響を評価します。

### 実アプリケーション由来

| フォルダ | ベンチマーク |
|---|---|
| `KESCO/BENCHMARK_vector_square/` | Vector Square |
| `KESCO/BENCHMARK_black_scholes/` | Black & Scholes |
| `KESCO/BENCHMARK_machine_learning/` | Machine Learning |
| `KESCO/BENCHMARK_hits/` | HITS |
| `KESCO/BENCHMARK_image_processing/` | Image Processing |
| `KESCO/BENCHMARK_deep_learning/` | Deep Learning |

### 合成タスクグラフ

| フォルダ | 特徴 |
|---|---|
| `STG/BENCHMARK_synthetic_fully_parallel/` | 多数の独立タスクを持つ完全並列型 |
| `STG/BENCHMARK_synthetic_mixed_chain_parallel/` | 長い依存チェーンと並列タスクが混在 |
| `STG/BENCHMARK_synthetic_multiple_long_branches/` | 複数の長い依存経路を持つ |
| `STG/BENCHMARK_synthetic_random_dag/` | 依存関係と処理時間が不均一 |
| `STG/BENCHMARK_synthetic_sequential_chain/` | ほぼ逐次的な依存構造 |

以上の実行可能な11種類を4手法で評価し、手法間の実行時間を比較します。Micro-1とMicro-2は公開資料に元のDAGが含まれておらず、再現可能な入力として利用できないため、`KESCO/BENCHMARK_micro_1/unavailable.md`と`KESCO/BENCHMARK_micro_2/unavailable.md`に理由を記録し、自動評価対象から除外しています。

## 評価の実行方法

### 全ベンチマークを一括評価

一括評価コードは`benchmarks/`直下にあります。

```bash
cd /home/kobayashi/main/master_study/benchmarks
./run_all_benchmarks.sh
```

11個の実行可能なベンチマークを4手法で評価し、44組の結果を1つの統合CSVへまとめます。比較グラフは、合成STGとその他のベンチマークに分けて出力します。

既定では各組合せを33回実行し、先頭3回をウォームアップとして除外します。残り30サンプルから平均・中央値・標準偏差・95%信頼区間を集計します。実行回数は環境変数で変更できます。

```bash
RUNS=20 WARMUP_RUNS=5 ./run_all_benchmarks.sh
```

短時間の動作確認例：

```bash
RUNS=2 WARMUP_RUNS=1 ./run_all_benchmarks.sh
```

### 1つのベンチマークを評価

`KESCO/`と`STG/`以下の各`BENCHMARK_.../`フォルダに、そのベンチマークを4手法で評価する`run_evaluation.sh`があります。

例としてVector Squareを評価する場合：

```bash
cd /home/kobayashi/main/master_study/benchmarks/KESCO/BENCHMARK_vector_square
./run_evaluation.sh
```

HITSを評価する場合：

```bash
cd /home/kobayashi/main/master_study/benchmarks/KESCO/BENCHMARK_hits
RUNS=20 WARMUP_RUNS=5 ./run_evaluation.sh
```

どのベンチマークも同じ方法で実行できます。

```text
KESCO/ または STG/
└── BENCHMARK_<ベンチマーク名>/
    ├── <ベンチマーク名>.stg
    └── run_evaluation.sh
```

### 評価結果の出力先

最新の比較CSVとグラフは、毎回同じ名前で次のフォルダへ出力されます。

```text
/home/kobayashi/main/master_study/results/method_comparison_figures/
├── RESULT_stg/                           # benchmarks/STG/ の結果
│   ├── all_stg_results.csv
│   ├── all_stg_execution_time_comparison.png
│   └── <STG名>_execution_time_comparison.png
└── result_BENCHMARK/                    # その他のベンチマーク結果
    ├── all_benchmark_results.csv
    ├── all_benchmark_execution_time_comparison.png
    └── <ベンチマーク名>_execution_time_comparison.png
```

一括評価の比較グラフは、毎回次の2ファイルを更新します。

```text
/home/kobayashi/main/master_study/results/method_comparison_figures/RESULT_stg/all_stg_execution_time_comparison.png
/home/kobayashi/main/master_study/results/method_comparison_figures/result_BENCHMARK/all_benchmark_execution_time_comparison.png
```

最新のCSVとログは次のフォルダへ保存され、次回実行時に同じ場所を更新します。

```text
/home/kobayashi/main/master_study/results/benchmark_evaluation/
```

一括評価の出力：

```text
latest-all/
├── sequential_method/                   # CSVと実行ログ
├── existing_method/
├── existing_method_green_context/
├── proposed_method/
└── all_results.csv                      # 11ベンチマーク×4手法
```

個別評価の出力：

```text
latest-<ベンチマーク名>/
├── sequential_method/
├── existing_method/
├── existing_method_green_context/
├── proposed_method/
├── all_results.csv                      # 1ベンチマーク×4手法
└── <ベンチマーク名>_method_comparison.png
```

## ディレクトリ構成

```text
master_study/
├── sequential_method/                   # Sequentialのアルゴリズム
├── existing_method/                     # Existingのアルゴリズム
├── existing_method_green_context/       # Existing + GCのアルゴリズム
├── proposed_method/                     # Proposedのアルゴリズム
├── benchmarks/
│   ├── run_all_benchmarks.sh            # 全ベンチマーク一括評価
│   ├── KESCO/                            # KESCO由来ベンチマーク
│   │   ├── BENCHMARK_vector_square/
│   │   │   ├── vector_square.stg
│   │   │   └── run_evaluation.sh
│   │   ├── BENCHMARK_black_scholes/
│   │   ├── BENCHMARK_machine_learning/
│   │   ├── BENCHMARK_hits/
│   │   ├── BENCHMARK_image_processing/
│   │   ├── BENCHMARK_deep_learning/
│   │   ├── BENCHMARK_micro_1/            # DAG未公開のため説明のみ
│   │   └── BENCHMARK_micro_2/            # DAG未公開のため説明のみ
│   ├── STG/                              # 合成STGベンチマーク
│   │   ├── BENCHMARK_synthetic_fully_parallel/
│   │   ├── BENCHMARK_synthetic_mixed_chain_parallel/
│   │   ├── BENCHMARK_synthetic_multiple_long_branches/
│   │   ├── BENCHMARK_synthetic_random_dag/
│   │   └── BENCHMARK_synthetic_sequential_chain/
│   ├── benchmark_evaluation/             # 共通評価処理
│   ├── benchmark_inputs/                 # 旧パス互換リンク
│   ├── common/                           # 共通ヘッダ
│   ├── kesco_sm_scaling_benchmark/       # KESCO SMスケーリング検証
│   └── tools/                            # 補助ツール
├── results/                              # CSV・グラフ・測定結果
└── README.md
```

`benchmark_inputs/`には入力の実体を重複配置せず、以前のパスを使用するコードとの互換性を保つシンボリックリンクだけを置いています。

## 評価指標

評価コードは各実行ファイルが出力する次の値を収集します。

```text
gpu_kernel_ms
```

これは最初のタスクのCUDA Event開始から最後のタスクのCUDA Event終了までのGPU上のmakespanです。Taskflow投入やCPU側の待機時間は含めません。ウォームアップを除いた値から、次をCSVへ保存します。

- 平均実行時間
- 最小・最大実行時間
- 中央値
- 標準偏差
- 平均の95%信頼区間
- 実行回数
- ウォームアップ回数

比較グラフの棒は平均値、エラーバーは平均の95%信頼区間を表します。

KESCO由来の6入力では、公式grCUDAベンチマークのB1/B5/B6/B7/B8/B10に対応する実CUDAカーネルとデータフローを実行します。STG由来の5入力と独自STGでは、従来のLIGHT/HEAVY合成カーネルを実行します。全手法で同じ入力・カーネル・起動条件を共有し、スケジューリング手法を比較します。詳細は`benchmarks/benchmark_evaluation/README.md`を参照してください。

## 全ベンチマークの実行

`benchmarks/run_all_benchmarks.sh`を実行すると、4手法を自動的にビルドした後、11ベンチマークを順番に評価します。

```bash
cd /home/kobayashi/main/master_study/benchmarks
./run_all_benchmarks.sh
```

このスクリプトは、次の順で処理します。

1. `sequential_method`、`existing_method`、`existing_method_green_context`、
   `proposed_method`をCUDAでビルドする。
2. 各方式でKESCO由来6件と合成STG 5件を実行する。
3. 実行時間、数値検証結果、95%信頼区間を集計する。
4. 方式比較用のCSVとグラフを生成する。

既定値は33回実行、先頭3回をウォームアップとして除外します。動作確認だけを行う場合は、実行回数を減らせます。

```bash
RUNS=2 WARMUP_RUNS=1 ./run_all_benchmarks.sh
```

結果は次に保存されます。

- `results/benchmark_evaluation/latest-all/all_results.csv`
- `results/method_comparison_figures/result_BENCHMARK/`
- `results/method_comparison_figures/RESULT_stg/`
- `results/method_comparison_figures/correctness_validation.csv`

ビルド環境を変更する場合は、`NVCC`でCUDAコンパイラ、`TASKFLOW_INC`でTaskflowのincludeディレクトリを指定できます。

```bash
NVCC=/usr/local/cuda/bin/nvcc \
TASKFLOW_INC=/home/kobayashi/taskflow \
./run_all_benchmarks.sh
```

## 各手法の概要

### Sequential

依存関係の順序を守りながら、全タスクを1本の実行系列で処理する基準手法です。

### Existing

1. STGを読み込み、依存グラフを構築する。
2. タスクをレベル化する。
3. 入次数0のタスクをready-listへ追加する。
4. ready-listからタスクINDEXが小さい順に選ぶ。
5. 依存元のないタスクはINDEX順にStreamへラウンドロビン配置し、依存元が
   あるタスクは依存元と同じStreamへ配置してStream間同期を減らす。
6. TaskflowとCUDA Eventで依存制約を保って実行する。

使用するStream数は`min(最大レベル幅, 5)`です。全StreamがGPUのSMを共有し、Streamごとの専有SMは設けません。
Existingは`proc_time`、予測終了時刻、bottom levelをStream選択に使用しません。

### Existing + Green Context

Existingと同じタスク配置を使用します。その後、利用可能なSMをCUDA Green Contextの分割粒度に従って各Streamへ可能な限り均等に配分します。

タスク重要度に応じたSM再配分や、SM配分後のタスク再配置は行いません。

### Proposed

提案手法は次の5段階で処理します。

```text
Stage 1: タスクグラフ解析
    ↓
Stage 2: タスク重要度の計算
    ↓
Stage 3: CUDA Streamへのタスク配置
    ↓
Stage 4: SM配分と実行構成の選択
    ↓
Stage 5: Green Contextを用いたGPU実行
```

#### Stage 1：タスクグラフ解析

`01_task_graph_analysis.hpp`がSTGを読み込み、タスクID、処理時間、先行タスクを解析します。重複ID、存在しない先行タスク、循環依存も検出します。

#### Stage 2：タスク重要度

`02_task_importance.hpp`がbottom levelを計算します。

```text
BL(i) = p(i) + max(BL(j)),  j ∈ succ(i)
```

後続タスクがない場合は`max(BL(j)) = 0`です。値が大きいタスクほど、出口までの残り処理時間が長い重要タスクとして扱います。

#### Stage 3：Stream配置

`03_stream_scheduling.hpp`がready集合からbottom level最大のタスクを選びます。各Streamについて依存完了後の最初の空き区間を調べ、予測完了時刻が最小になるStreamへ配置します。

```text
EFT(i,s) = EST(i,s) + p(i)
```

この段階ではSM数を使用せず、タスク配置とSM配分を分離します。

#### Stage 4：SM配分

`04_execution_configuration_selection.hpp`がStage 3の配置を固定したまま、各タスクのSM数別処理時間モデルを用いて予測makespanを評価します。評価ではStreamごとの単純な処理量合計ではなく、先行タスクの完了時刻、Stream内の待ち時間、依存タスクの合流を含むDAGスケジュールを再計算します。

```text
start(i) = max(
    finish(pred(i)),
    finish(previous task on stream(i))
)
finish(i) = start(i) + p_hat(i, M_stream(i))
C_max(M) = max_i finish(i)
```

既定の複数Stream構成では、各Streamに最低8 SMを与え、8 SM単位で配分候補を探索します。1～5 Streamの候補から予測makespanが最小の構成を選び、同値の場合はStream数が少ない構成を優先します。

#### Stage 5：GPU実行

`05_green_context_execution.cuh`がStream 0をprimary context上の通常Stream、Stream 1以降をGreen Context上のStreamとして作成します。TaskflowとCUDA Eventで依存関係を保ち、処理完了後にContext、Stream、Event、GPUメモリを解放します。論文比較では全方式でGreen Contextの使用条件を固定し、短時間処理だけを特別扱いしません。

## Proposedの主な実行オプション

| 環境変数 | 内容 |
|---|---|
| `STG_MAX_STREAMS=<N>` | 評価する最大Stream数を1～5で指定 |
| `STG_DISABLE_GC=1` | Green Contextを使用せず通常Streamを使用 |
| `STG_TWO_STREAM_GC_SM=<N>` | 2 Stream構成を`[114-N, N]`へ変更 |
| `STG_STREAM_SM_COUNTS=<N0,N1,...>` | StreamごとのSM数を直接指定 |
| `STG_BACKGROUND_CHUNKS=<N>` | 背景タスクのカーネル分割数を指定 |
| `STG_DISABLE_STREAM_PLOT=1` | Stream数別グラフの生成を無効化 |

## 実行環境

- GPU：NVIDIA H100 PCIe
- GPUメモリ：約80 GiB
- CPU：AMD EPYC 7313 16-Core Processor × 2
- メモリ：125 GiB
- OS：Linux
- CUDA Toolkit：13.1
- C++ / CUDA / Taskflow / CUDA Green Context

実行にはCUDA環境、Taskflow、Python 3、Matplotlib、NumPyが必要です。

## 注意事項

- `existing_method_green_context`と`proposed_method`はCUDA Green Context APIを使用します。
- GPUによってSM数、分割粒度、最小分割サイズが異なります。
- `not enough SMs for evenly divided Green Contexts`が表示された場合は、Stream数とSM配分を確認してください。
- ログに表示されるStream別SM数は割当量であり、実際のSM稼働率そのものではありません。
- Nsight Systemsで測定する`SMs Active [%]`と、Green ContextのSM割当率は異なる指標です。

## HITSの再現可能な正確性検証

HITSでは、小規模入力を独立したCPU実装と5反復すべてで全要素比較し、さらに本番サイズを
繰り返すストレス試験を実行できます。

```bash
./experiments/hits_validation/run_hits_validation.sh
```

既定設定では8,192要素のCPU照合と、4方式それぞれ100回の本番サイズ検証を行います。
結果は`results/hits_validation/`にCSVとログとして保存されます。今回の実験ではCPU照合は
全方式でPASSし、最大絶対誤差は$5.16\times10^{-11}$、本番サイズは400/400回PASSでした。

## HEFT・PEFT・CPOPとの厳密比較

HEFT、PEFT、CPOPのGPU適応版と提案法を、同じカーネル、入力、SM時間モデル、Green Context、
出力検証、CUDA Event測定境界で比較できます。適応3方式には1～5 Streamと実行可能な全SM配分
（各1,093構成）を探索させます。4方式はブロック内で交互に実行され、先頭3ブロックを除く30組を
対応あり$t$検定し、18比較へHolm補正を適用します。

```bash
./experiments/scheduler_comparison/run.sh
```

結果は`results/scheduler_comparison/`へ保存されます。今回の全792試行は出力検証に合格しました。
提案法は一部比較で有意に短く、一部では有意に長かったため、既存アルゴリズムに対する一律な
優越性は主張しません。一方、提案法の構成探索時間は全6入力で3適応方式より短い結果でした。
