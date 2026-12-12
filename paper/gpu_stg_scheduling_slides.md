---
marp: true
theme: default
paginate: true
style: |
  section { font-size: 21px; padding: 28px 48px 28px 48px; }
  section h1 { font-size: 32px; margin-bottom: 12px; }
  section h2 { font-size: 25px; margin-bottom: 8px; }
  section h3 { font-size: 21px; margin-bottom: 6px; }
  section p { margin: 0.35em 0; }
  section ul, section ol { margin-top: 0.25em; margin-bottom: 0.25em; }
  section li { margin: 0.18em 0; }
  section pre { font-size: 16px; line-height: 1.2; margin: 0.3em 0; }
  section table { font-size: 17px; }
  section th, section td { padding: 5px 9px; }
  section img { max-height: 360px; max-width: 94%; object-fit: contain; }
  div.figure-slide { width: 100%; height: 620px; margin: 0; padding: 0; text-align: center; }
  div.figure-slide img { display: block; width: 100%; height: 620px; max-width: none; max-height: none; margin: 0 auto; object-fit: contain; }
  div.compare-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 22px; align-items: start; }
  div.compare-card { text-align: center; }
  div.compare-card img { width: 100%; height: 350px; max-height: 350px; object-fit: contain; }
  section .claim { color: #c00000; font-weight: 700; }
  section .best { color: #c00000; font-weight: 700; }
  section .note { color: #555555; font-size: 0.9em; }
---

# 単一GPU上のSTG実行

## CUDA Stream配置とSM資源配分

実カーネルの依存関係・代表処理時間・SMプロファイルを用いた二段階ヒューリスティック

**評価対象**  
合成STG / KESCO由来アプリケーション6種類

<span class="claim">主張：GPU makespanでは、Stream並列性の効果と非均等SM配分の限界を分けて評価する必要がある。</span>

---

# 1. 背景

GPUアプリケーションは、複数のCUDAカーネルを依存関係付きで実行する。

- 独立したタスクは複数Streamで並列実行できる
- 後続タスクは先行タスクの完了を待つ
- 複数Streamは同じGPUのSMを共有する
- カーネルごとにSM数への性能特性が異なる

```text
実行時間
  = DAGの並列性
  + クリティカルパス
  + SM競合
  + タスク投入・同期・Green Contextのコスト
```

---

# 2. 研究目的

## 検証する問い

1. 複数Streamによるタスク並列性は有効か
2. bottom levelによる重要度付けは追加効果を持つか
3. 実測SMプロファイルによる資源配分は有効か
4. DAG構造によって効果が変わる理由は何か

## 仮説

独立分岐が多いDAGではStream配置の効果が現れやすい。  
一方、長い分岐が合流するDAGでは、遅い分岐と合流待ちが性能を支配する。

---

# 2-A. 本来解きたい同時最適化問題

タスク`i`の開始時刻を`t_i`、Stream割当を`σ(i)`、Stream `s`のSM数を`x_s`とする。

```text
minimize  Cmax = max_i { t_i + p_hat_i(x_{σ(i)}) }

subject to
  t_i >= t_j + p_hat_j(x_{σ(j)})     for every dependency j -> i
  t_i >= finish(previous task)       in the same Stream
  sum_s x_s = 114
  x_s follows Green Context partition granularity
  1 <= number of Streams <= 5
```

配置`σ`を変えるとStream内順序が変わり、SM配分`x`を変えると処理時間も変わる。

<span class="claim">Stream配置とSM配分は、本来は相互依存する組合せ最適化問題である。</span>

---

# 2-B. 提案手法が行う問題分解

```text
本来：配置 σ、順序 π、Stream数 K、SM配分 x を同時最適化

提案：
  1. 基準時間 p_i で (K, σ, π) を構成
  2. (σ, π) を固定
  3. SM依存時間 p_hat_i(x_s) で x を探索
  4. K = 1,...,5 の予測makespanを比較
```

**利点**：探索空間を小さくできる。  
**近似による弱点**：SM配分後に有利になる別の配置を見逃す可能性がある。

この弱点は、Deep Learningで`No SM allocation`がFullより短い結果を説明する候補になる。

---

# 2-C. 検証仮説

| 仮説 | 内容 | 検証方法 |
|---|---|---|
| H1 | 複数Stream配置はmakespanを短縮する | No Stream placement |
| H2 | bottom level優先は追加効果を持つ | No importance |
| H3 | 非均等SM配分は追加効果を持つ | No SM allocation |
| H4 | 効果はDAG構造に依存する | `W/CP`、幅、Stream数感度 |
| H5 | SM使用率最大とmakespan最小は同値でない | Nsight値とCUDA Event時間 |

<span class="claim">「提案手法が速いか」だけでなく、どの構成要素が、どの条件で効くかを検証する。</span>

---

# 3. 用語：タスクとカーネル

## タスク

スケジューラが順序と実行先を決める処理単位。  
本研究では、1タスクが1つのCUDAカーネル、または1回のカーネル起動に対応する。

## CUDAカーネル

GPU上の多数のスレッドで実行される関数。  
例：`conv2d`、`gaussian_blur`、`sobel`、`concat`。

## `proc_time`

各タスクの代表処理時間。STGの重みとして、重要度計算と初期配置に利用する。

---

# 4. 用語：STG・DAG・依存関係

## DAG（Directed Acyclic Graph）

有向辺を持ち、循環しないグラフ。ノードはタスク、矢印は先行完了を要求する制約を表す。

## STG（Static Task Graph）

実行前にタスクと依存関係を固定した静的タスクグラフ。  
本研究ではtask ID、`proc_time`、先行タスクIDを入力として使用する。

## readyタスク

すべての先行タスクが完了し、実行可能になったタスク。

<span class="claim">重要：依存関係を守ることが、正しい並列実行の前提である。</span>

---

# 5. 用語：Stream・SM・Green Context

## CUDA Stream

GPUへ投入する処理の順序を管理する実行列。異なるStreamは条件が整えば同時実行される。

## SM（Streaming Multiprocessor）

CUDAカーネルを実行するGPU内の計算資源。複数Streamは同じSMを共有する。

## Green Context

実行単位が利用できるGPU資源を制限する仕組み。本研究では比較対象として扱う。

---

# 5-A. CPUとGPUのハードウェア構造

```text
CPU：latency重視                         GPU：throughput重視
┌────────────────────┐                 ┌──────────────────────────┐
│ core 0  core 1 ... core n │ launch  │ SM 0   SM 1  ... SM M-1 │
│ 分岐予測・OoO・大きいcache │ ──────▶ │ warps  warps      warps │
│        shared cache        │         │ L2 cache / device memory │
└────────────────────┘                 └──────────────────────────┘
```

| CPU | GPU |
|---|---|
| OS threadを少数の高機能coreへ割り当てる | kernel gridをblockへ分け、blockをSMへ割り当てる |
| 単一threadの実行遅延を短くする設計 | 多数warpを切り替えて総throughputを高める設計 |
| coreは独立した命令列を実行しやすい | SM内の多数threadがSIMT方式で実行される |

<span class="claim">CPU coreとGPU SMは、単純に同じ「processor」として置換できない。</span>

---

# 5-B. ハードウェアとソフトウェアを分ける

```text
┌──────────────────────────────────────────────┐
│ Algorithm: bottom level / EFT / SM allocation │  ← 計画を決める
├──────────────────────────────────────────────┤
│ Application runtime: Taskflow / Stream / Event│  ← 依存・投入・同期
├──────────────────────────────────────────────┤
│ System software: CUDA Runtime/Driver / MPS    │  ← APIをdevice命令へ変換
│                  Green Context API             │  ← 資源集合を指定
├──────────────────────────────────────────────┤
│ Hardware/firmware: CPU core / GPU SM / memory │  ← 実際に計算
│                    MIG partition               │
└──────────────────────────────────────────────┘
```

- **MPS**：複数processを多重化するsoftware service
- **Green Context**：SM資源集合を指定するCUDA interface
- **MIG**：hardware/firmware支援を伴うGPU instance分割

---

# 6. 実カーネルからSTGへ

```text
CUDA実装の確認
      ↓
task IDとカーネルの対応付け
      ↓
入出力バッファから依存関係を定義
      ↓
実カーネルを測定して proc_time を決定
      ↓
8〜64 SMでSM依存時間を測定
      ↓
STGを入力として実GPUで検証
```

> STGは実行トレースから自動抽出したものではない。  
> 実装上のタスク対応、データ依存関係、測定値を静的入力へ整理したものである。

---

# 7. STGと実カーネルの対応

<div class="figure-slide">

<img src="./evidence_figures/kernel_measurement_mapping.png" alt="実カーネルの代表処理時間">

</div>

---

# 8. 図7の読み方

- STGのtask IDは、ランチャ・SMプロファイル・検証処理で共通
- `proc_time`は実カーネルの代表測定時間
- カーネル名はCUDAランチャ側のtask ID対応で管理
- 最終性能はSTG上の予測値ではなく、実GPU実行時間で評価

---

# 9. 提案手法の全体像

提案手法は、**Stream配置**と**SM配分**を分けて決定する。

```text
入力：STG、proc_time、実カーネルのSMプロファイル
  ↓
Stage 1：依存関係・level・後続関係を構築
  ↓
Stage 2：bottom levelでreadyタスクを優先順位付け
  ↓
Stage 3：Stream配置を固定し、SM配分を探索
  ↓
出力：各タスクのStreamと各StreamのSM数
```

配置を先に決めることで、Stream配置とSM配分の探索を分離する。

---

# 10. Stage 1：STG解析

各タスクについて次を構築する。

- 先行タスク集合 `P_i`
- 後続タスク集合 `S_i`
- 未完了先行数 `indegree`
- トポロジカルな `level`
- `proc_time` に基づくタスク重み

実行前に以下を検出する。

- 未知の先行タスクID
- 重複したタスクID
- 負の値や不正な入力
- level化できない循環依存

**目的：**  
不正なDAGをGPU実行前に排除し、後段の配置処理へ正しい依存関係を渡す。

---

# 11. Stage 2：タスク重要度

タスク `i` のbottom levelを、後続経路の長さとして定義する。

```text
b_i = p_i                              if S_i is empty
      p_i + max(b_j for j in S_i)      otherwise
```

- `p_i`：タスク `i` の代表処理時間
- `S_i`：タスク `i` の後続タスク集合
- `b_i`：タスク `i` から末端までの推定残り時間

ready状態のタスクから、次の順で選択する。

1. `b_i` が大きいタスク
2. `proc_time` が大きいタスク
3. task IDが小さいタスク

---

# 12. Stage 3：Stream配置

タスク `i` をStream `s`へ置く候補を評価する。

```text
r_i = max(f_j for j in P_i)
f(i, s) = e(i, s) + p_i
```

- `r_i`：先行タスク完了後のready時刻
- `e(i, s)`：Stream `s`の既配置区間を考慮した開始時刻
- `f(i, s)`：配置候補の終了時刻

各readyタスクを、**予測終了時刻が最小となるStream**へ配置する。

この段階では、まだSM配分を変更しない。

---

# 13. Stage 4：実測SMモデル

各実カーネルを、固定条件でSM数別に測定する。

```text
SM数：8, 16, 24, 32, 40, 48, 56, 64

g_i(x) = task i の x SMにおける測定時間
p_hat_i(x) = g_i(x)
```

- 測定点の間は線形補間
- 64 SMを超える候補は64 SMの値で飽和
- タスクごとに異なるSM依存性を保持

したがって、SM配分は一様な「タスク数分割」ではなく、実カーネルの測定値に基づく。ただし、測定値に基づく非均等配分が、均等配分を常に上回るわけではない。

---

# 13-A. SM数を減らしたときの実測slowdown

<div class="figure-slide">

<img src="../results/method_comparison_figures/kesco_sm_scaling/kesco_benchmark_sm_slowdown.png" alt="入力別SMスケーリング">

</div>

---

# 13-B. SMスケーリングから分かること

- Black–Scholes：8 SMで64 SM時の約7.45倍
- Image Processing：8 SMで約2.09倍
- Machine Learning / Deep Learning：SM減少に対して緩やかに悪化
- Vector Square / HITS：8〜64 SMでほとんど変化しない

したがって、同じ8 SMを追加しても短縮効果はカーネルごとに異なる。

<span class="claim">SM配分には「重要度」だけでなく、追加SMに対する限界短縮量が必要。</span>

均等配分も、重要タスクへの単純集中も、カーネルごとの非線形性を表現できない。

---

# 14. SM配分の目的

Stream配置`σ`とStream内順序`π`を固定し、各SM候補について開始・終了時刻を再計算する。

```text
start_i = max(
  finish of all predecessor tasks,
  finish of previous task in the same Stream
)

finish_i = start_i + p_hat_i(x_{sigma(i)})
C_hat(x, sigma, pi) = max_i finish_i
```

実装は次の二段階で8-SMチャンクを探索する。

1. 初期poolを各Stream最低8 SMとして全配分し、最良配分を固定
2. Stream 0へ端数2 SMを加え、残る余剰チャンクを全配分

<span class="claim">各段階内は全候補を評価するが、114 SM全体の単一大域探索ではない。</span>

---

# 14-A. 予測値と実測値を混同しない

代表構成の予測と実測：

| 入力 | 選択構成 | 予測 | 実測 | 過小予測率 |
|---|---|---:|---:|---:|
| Image Processing | 4 Streams `[10,64,24,16]` | 48.87 ms | 64.32 ms | 24.0% |
| Deep Learning | 2 Streams `[34,80]` | 119.06 ms | 131.24 ms | 9.3% |
| Black–Scholes | 4 Streams `[34,32,24,24]` | 1.58 ms | 2.18 ms | 27.5% |

`C_hat`が表現し切れないもの：

- 同時実行時の性能変化
- カーネル投入・同期コスト
- Green Contextの生成・解放コスト

<span class="claim">予測は候補選択用。性能主張には実GPUの`gpu_kernel_ms`を使う。</span>

---

# 14-B. カーネル時間モデルの整合性

<div class="figure-slide">

<img src="../results/method_comparison_figures/kesco_sm_scaling/stage4_revised_prediction_vs_measured.png" alt="カーネル別予測と測定">

</div>

---

# 14-C. この一致が意味する範囲

- 改訂モデルは、8〜64 SMの測定点と線形補間にほぼ一致
- これは**モデル構築に用いた同じ測定系列上の整合性**
- 未知入力や別GPUに対する外部検証ではない
- 単独カーネルの一致は、複数Stream同時実行時の帯域・キャッシュ競合を保証しない

代表例：

```text
Image Processing
  Stage 4 prediction : 48.87 ms
  measured makespan  : 64.32 ms
```

<span class="claim">カーネルモデルの一致と、アプリ全体makespanの一致は別問題。</span>

---

# 15. 構造指標と解釈

```text
Cmax >= max(W / K, CP)
parallelism bound = W / CP
```

- `W`：タスク処理量の総和
- `K`：同能力と理想化した実行資源数
- `CP`：クリティカルパス長

これは、固定処理時間・同能力資源を仮定した**理想化モデル**である。

本研究ではSM数により処理時間が変わるため、実GPU時間の厳密下界としては使わない。  
`W/CP`をDAG間の構造的な並列余地を比較する指標として用いる。

---

# 16. 関連研究は四層に分ける

```text
DAG G, kernel model p_i(x)
          │
          ▼
[Algorithm]  (stream assignment σ, order π, SM allocation x)
          │
          ▼
[Application runtime / system software]
  dependencies, API, resource descriptors
          │
          ▼
[GPU hardware]  execute blocks on SMs
```

| 層 | 問い | 本研究で使うもの |
|---|---|---|
| アルゴリズム | どこへ、何順で、何SMを割り当てるか | BL + insertion EFT + SM探索 |
| application runtime | 依存・投入・同期をどう実行するか | Taskflow + Stream/Event |
| system software | API要求と資源制約をどうdeviceへ渡すか | CUDA Driver + Green Context API |
| hardware/firmware | blockをどの物理資源で実行・隔離するか | SM + MIG支援機構 |

<span class="claim">アルゴリズム、API、service、物理SMを同じ「方式」として比較しない。</span>

---

# 16-A. 元のアルゴリズムはGPU専用ではない

| 提案手法の要素 | 元来の対象 | GPU概念は必要か | 本研究でのGPU向け拡張 |
|---|---|---|---|
| bottom level | 処理時間付きDAGの後続最長路 | 不要 | nodeをCUDA kernelとして解釈 |
| ready-list | 一般の先行制約付きjob scheduling | 不要 | processorを論理的なStreamへ写像 |
| insertion EFT | HEFT等の異種processor配置 | 不要 | Stream内空き区間と依存完了を評価 |
| SM配分探索 | 可変資源量のallocation | GPU固有情報を使用 | `p_i(x)`、総SM数、GC粒度を導入 |

```text
既存の一般DAG scheduling
  bottom level + ready list + insertion EFT
                         │ GPU向けに写像
                         ▼
  CUDA Stream placement + SM-time model + GC allocation
```

<span class="claim">提案全体はGPU向けだが、bottom levelとEFTをGPU向けに新規提案したわけではない。</span>

---

# 16-B. アルゴリズムベースの比較

| 方式 | 順位・先読み | 配置決定 | 提案手法との厳密な差 |
|---|---|---|---|
| HEFT | 平均時間による upward rank | 実行先別時間・通信費で insertion EFT | 提案は共通時間でStream配置後、SM依存時間で別探索 |
| CPOP | upward + downward rank | CPを一つの実行先へ固定 | 提案はCPを固定せず、EFT次第で別Streamへ置く |
| PEFT | Optimistic Cost Table | 実行先別の後続コストも評価 | 先読みは強いが、配置後のSM再配分変数を持たない |
| DLS | static level − 実行先別開始遅延 | task–processor対を同時選択 | 提案は順位・配置・SM配分を段階分離 |
| Proposed | bottom level | insertion EFT → SM探索 | 配置後に `x_s` を変え、`p_i(x_s)` を再評価 |

**限定**：bottom levelとEFT自体は既知。差分は、単一GPU内のStream配置と
カーネル別SM–時間曲線に基づく資源量選択を接続した点にある。

---

# 16-C. アルゴリズム上の位置を数式で分ける

```text
HEFT/PEFT/DLS:
  choose task-to-processor mapping under fixed processor capacity

Proposed:
  Stage 2–3: choose (σ, π) using common p_i
  Stage 4:   fix (σ, π), then choose (K, x) using p_i(x)
```

提案手法が解く近似問題：

$$
(\hat{\sigma},\hat{\pi})
= \operatorname{ListSchedule}(G,p),\qquad
(\hat K,\hat{\mathbf{x}})
= \arg\min_{K,\mathbf{x}}\widehat C(G,\hat\sigma,\hat\pi,\mathbf{x}).
$$

本来は $(K,\sigma,\pi,\mathbf{x})$ の同時最適化。したがって、前段で固定した配置が
後段の最適SM配分に適さない可能性があり、大域最適性は保証しない。

---

# 16-D. 資源管理機構：実装層を混同しない

| 機構 | 実装層 | 制御対象 | 本手法との関係 |
|---|---|---|---|
| MIG | hardware/firmware支援 | SM、memory系統等をGPU instanceへ隔離 | profile単位で粗粒度。DAG配置は決めない |
| MPS | software service + Driver | 複数CUDA processを多重化・利用量制限 | DAGを見ず、percentage制限は専有SM予約ではない |
| Green Context | CUDA Runtime/Driver API | ContextにSM集合・work queueを関連付ける | `x_s`を実現するが、良い`x_s`は決めない |

```text
Scheduling policy: 何SMが良いかを決める
Green Context:      決めたSM集合を実行時に強制する
```

<span class="claim">Green Contextの利用自体ではなく、その配分方策が研究対象。</span>

---

# 16-E. アプリケーション・ランタイムの比較

| 方式 | 提供機能 | 提案手法との相違 |
|---|---|---|
| CUDA Stream/Event | 非同期queue、順序、Stream間同期 | 配置・SM数を自動最適化しない |
| CUDA Graph | DAGの事前構築と反復launch overhead削減 | 実行表現の最適化であり、SM配分問題ではない |
| Taskflow | CPU–GPU task graph、control flow、cudaFlow | 本実装では計画を投入する共通実行基盤 |
| StarPU | task依存、性能model、異種worker配置、data移動 | device/worker間の動的配置が中心。単一GPU内SM分割とは粒度が違う |
| KeSCo | DFG解析、stream zone、barrier、priority | Stream配置は近いが、SM–時間曲線によるGC配分を扱わない |

TaskflowやCUDA Streamが正しい実行を担い、提案アルゴリズムが
`(stream, order, SM count)` を事前決定する。

---

# 17. 本研究の位置付けと比較境界

```text
Algorithm layer       BL/EFT placement + SM allocation search
                              │
Application runtime    Taskflow + CUDA Stream/Event
                              │
System software        CUDA Driver + Green Context API
                              │
Hardware               GPU SM / cache / memory
```

## 直接比較すべきもの

- 同じ `p_i(x)` を使うHEFT / PEFT / DLS適応版
- KeSCo型または既存Stream配置
- 同一配置での無制限 / 均等SM / 提案SM配分

## 機能差を説明するもの

- MIG、MPS：隔離対象・粒度が異なる
- StarPU：実行対象と決定時点が異なる

<span class="claim">配置効果、SM配分効果、実行機構の効果を分離して検証する。</span>

---

# 18. 実験設計

## 比較方式

| 方式 | 内容 |
|---|---|
| Sequential | 依存順に逐次実行 |
| Existing | 既存のStream配置 |
| Existing + GC | 既存配置 + Green Context |
| Proposed | 重要度配置 + 実測SM配分 |

## 測定条件

- 合成STG：5種類
- KESCO由来アプリ：6種類
- 各条件33回
- 最初の3回をウォームアップとして除外
- 残り30回の平均、標準偏差、中央値、95% CI
- 実アプリ24/24条件で数値検証PASS

---

# 19. 合成STG：実行時間

<div class="figure-slide">

<img src="../results/method_comparison_figures/RESULT_stg/all_stg_execution_time_comparison.png" alt="合成STGの手法比較">

</div>

---

# 20. 合成STGの読み方

観察結果：

- 5種類すべてでProposedが最短
- Fully ParallelでもProposedが147.55 msで最短
- Existing + GCは全グラフで最長またはそれに近い

<span class="claim">解釈：</span>  
合成STGでは、今回の入力・GPU・実装条件においてProposedが有効だった。ただし、実アプリケーションでは同じ傾向が再現していないため、合成STGだけで一般性を主張しない。

---

# 21. 合成STG：全結果

| グラフ | Sequential | Existing | Existing + GC | Proposed |
|---|---:|---:|---:|---:|
| Fully Parallel | 392.29 | 394.12 | 528.62 | <span class="best">147.55</span> |
| Mixed Chain + Parallel | 392.33 | 394.27 | 528.85 | <span class="best">251.30</span> |
| Multiple Long Branches | 392.27 | 394.24 | 461.02 | <span class="best">137.47</span> |
| Random DAG | 761.23 | 763.33 | 1061.25 | <span class="best">294.04</span> |
| Sequential Chain | 392.30 | 394.06 | 394.44 | <span class="best">367.33</span> |

単位：ms。各値は平均実行時間。

<span class="claim">赤字：各グラフで最短の方式。</span>

---

# 21-A. 合成STG：最短非提案方式からの削減率

| グラフ | 最短非提案方式 | Proposed | 削減率 |
|---|---:|---:|---:|
| Fully Parallel | 392.29 ms | 147.55 ms | <span class="best">62.4%</span> |
| Mixed Chain + Parallel | 392.33 ms | 251.30 ms | <span class="best">35.9%</span> |
| Multiple Long Branches | 392.27 ms | 137.47 ms | <span class="best">65.0%</span> |
| Random DAG | 761.23 ms | 294.04 ms | <span class="best">61.4%</span> |
| Sequential Chain | 392.30 ms | 367.33 ms | 6.4% |

- 並列幅を持つ4入力：35.9〜65.0%短縮
- ほぼ逐次的な入力：6.4%に留まる

<span class="claim">改善率はDAG構造に強く依存する（H4）。</span>

---

# 22. 実アプリケーション：4方式比較

<div class="figure-slide">

<img src="../results/method_comparison_figures/result_BENCHMARK/all_benchmark_execution_time_comparison.png" alt="実アプリケーションの4方式比較">

</div>

---

# 23. 実アプリケーションの読み方

主な結果：

| ベンチマーク | 最短方式 | 時間 |
|---|---|---:|
| image_processing | Proposed | 64.32 ms |
| deep_learning | Existing | 128.58 ms |
| black_scholes | Existing | 1.83 ms |
| hits | Proposed | 163.72 ms |

<span class="claim">重要な点：</span>  
提案方式は、6アプリケーションすべてで最短ではない。

---

# 24. 実アプリケーション：全結果（gpu_kernel_ms）

| ベンチマーク | Sequential | Existing | Existing + GC | Proposed |
|---|---:|---:|---:|---:|
| vector_square | 100.63 | <span class="best">68.67</span> | 68.69 | 68.70 |
| black_scholes | 2.77 | <span class="best">1.83</span> | 2.39 | 2.18 |
| machine_learning | <span class="best">460.50</span> | 461.37 | 475.77 | 460.65 |
| hits | 317.39 | 288.80 | 286.47 | <span class="best">163.72</span> |
| image_processing | 77.88 | 71.11 | 72.58 | <span class="best">64.32</span> |
| deep_learning | 233.17 | <span class="best">128.58</span> | 133.79 | 131.24 |

単位：ms。各値は平均実行時間。

<span class="claim">赤字：数値検証PASSした条件で最短の方式。</span>

---

# 24-A. 実アプリ：最短非提案方式との差

| 入力 | 最短非提案 | Proposed | Proposedの差 |
|---|---:|---:|---:|
| Vector Square | 68.665 ms | 68.700 ms | 0.05%遅い |
| Black–Scholes | 1.835 ms | 2.177 ms | 18.6%遅い |
| Machine Learning | 460.502 ms | 460.649 ms | 0.03%遅い |
| HITS | 286.475 ms | 163.716 ms | <span class="best">42.85%短い</span> |
| Image Processing | 71.109 ms | 64.317 ms | <span class="best">9.55%短い</span> |
| Deep Learning | 128.584 ms | 131.243 ms | 2.07%遅い |

<span class="claim">実アプリでProposedが最短なのはImage ProcessingとHITS。</span>

合成STGの改善を実アプリ全体へ一般化できない。

---

# 25. 厳密アブレーションの設計

提案パイプラインを固定し、一つの要素だけを無効化する。各条件を同じCUDA Event境界で再測定した。

| 条件 | 無効化する要素 |
|---|---|
| `Full` | 重要度・Stream配置・SM配分を使用 |
| `No importance` | bottom levelによる優先順位 |
| `No SM allocation` | 非均等なSM配分 |
| `No Stream placement` | 複数Stream配置 |

この比較により、4方式比較では分離できない個別要素の寄与を確認する。

---

# 26. 厳密アブレーション：結果

<div class="figure-slide">

<img src="./results_report/figures/application_ablation_execution_time.png" alt="厳密アブレーション実行時間">

</div>

---

# 27. アブレーションの数値

### GPU makespan再測定結果

最初のタスク開始から最後のタスク終了までをCUDA Eventで測定した`gpu_kernel_ms`の平均値である。

---

# 28. アブレーション：全アプリ結果

| ベンチマーク | Full | No importance | No SM allocation | No Stream placement |
|---|---:|---:|---:|---:|
| vector_square | 68.74 | 68.73 | <span class="best">68.71</span> | 100.75 |
| black_scholes | <span class="best">2.16</span> | 2.22 | 2.18 | 2.90 |
| machine_learning | <span class="best">460.14</span> | 460.87 | 469.34 | 461.00 |
| hits | <span class="best">167.48</span> | 168.32 | 167.50 | 317.62 |
| image_processing | <span class="best">64.36</span> | 66.60 | 66.18 | 78.04 |
| deep_learning | 135.94 | 133.36 | <span class="best">125.62</span> | 233.39 |

単位：ms。各値は平均実行時間。

<span class="claim">赤字：各アプリケーションで最短のアブレーション条件。</span>

---

# 28-A. アブレーション：Fullからの相対変化

<div class="figure-slide">

<img src="./results_report/figures/application_ablation_relative_change.png" alt="アブレーション相対変化">

</div>

---

# 29. アブレーションから分かること

1. `No Stream placement`：5入力で21.3〜89.7%悪化、Machine Learningは0.19%
2. `No importance`：Image Processingは3.48%悪化、Deep Learningは1.90%改善
3. `No SM allocation`：Image Processingは2.83%悪化、Deep Learningは7.60%改善
4. H1（Stream配置）は強く支持、H2・H3は入力依存

<span class="claim">結論：</span>  
Stream配置は主要な性能要因であり、重要度付けと非均等SM配分の効果はベンチマーク依存である。

「重要タスクへSMを集中したから速い」という単独要因では説明できない。

---

# 30. Stream数感度

<div class="figure-slide">

<img src="./evidence_figures/image_deep_stream_sensitivity.png" alt="Stream数感度">

</div>

---

# 31. Stream数感度の数値

`gpu_kernel_ms`で測定した平均値を示す。各点は12回実行し、最初の2回をウォームアップとして除外した10サンプルの平均である。

| Stream数 | Image Processing | Deep Learning |
|---:|---:|---:|
| 1 | 78.23 ms | 234.64 ms |
| 2 | 76.13 ms | 137.24 ms |
| 3 | 65.63 ms | 145.75 ms |
| 4 | <span class="best">63.45 ms</span> | <span class="best">127.52 ms</span> |
| 5 | 71.97 ms | 135.39 ms |

---

# 32. DAG構造による差

<div class="compare-grid">
  <div class="compare-card">
    <b>Image Processing</b><br>
    <img src="./evidence_figures/application_dags/image_processing_dag.png" alt="Image Processing DAG">
    11 tasks / roots 3 / max width 3 / W/CP = 1.257
  </div>
  <div class="compare-card">
    <b>Deep Learning</b><br>
    <img src="./evidence_figures/application_dags/deep_learning_dag.png" alt="Deep Learning DAG">
    8 tasks / roots 2 / max width 2 / W/CP = 1.126
  </div>
</div>

Image Processingは独立分岐を分散しやすい。Deep Learningは2本の長い経路の遅い側を`concat`が待つ。

<span class="claim">タスク数ではなく、経路長・幅・合流位置が有効な並列区間を決める。</span>

---

# 33. 実行時間とSM使用率

## 実アプリケーション

<div class="figure-slide">

<img src="../results/method_comparison_figures/sm_utilization/kesco_sm_active_comparison.png" alt="実アプリケーションのSM使用率比較">

</div>

---

# 33-A. 合成STGのSM使用率

<div class="figure-slide">

<img src="../results/method_comparison_figures/sm_utilization/stg_sm_active_comparison.png" alt="合成STGのSM使用率比較">

</div>

---

# 33-B. なぜ使用率だけでは説明できないか

- Image Processing：Existing 65.37% > Proposed 44.15%だが、Proposedが9.55%短い
- Vector Square：Existing 75.45% > Proposed 61.56%だが、実行時間差は0.05%
- Sequential Chain：全方式55.7〜55.9%だが、ProposedはSequentialより6.4%短い

理由：

1. 使用率は時間平均であり、どの依存経路が進んだかを表さない
2. 高使用率でも合流先が遅い分岐を待つことがある
3. 非クリティカルタスクの稼働で使用率だけが上がる場合がある

<span class="claim">H5：SM使用率最大とmakespan最小は同値ではない。</span>

---

# 34. SM使用率：全結果

| ベンチマーク | Sequential | Existing | Existing + GC | Proposed |
|---|---:|---:|---:|---:|
| vector_square | 54.55% | <span class="best">75.45%</span> | 70.95% | 61.56% |
| black_scholes | 52.89% | <span class="best">88.25%</span> | 62.65% | 81.56% |
| machine_learning | <span class="best">13.84%</span> | 13.70% | 12.36% | 12.66% |
| hits | 55.48% | <span class="best">96.25%</span> | 93.84% | 73.72% |
| image_processing | 54.96% | <span class="best">65.37%</span> | 42.28% | 44.15% |
| deep_learning | 47.92% | <span class="best">85.30%</span> | 83.62% | 61.97% |

SM使用率が高い方式が、必ずしも最短時間になるわけではない。

<span class="claim">赤字：各アプリケーションでSM使用率が最大の方式。最大化と最短時間は一致しない。</span>

---

# 34-A. 測定区間を分離する

<div class="figure-slide">

<img src="./evidence_figures/measurement_interval_comparison.png" alt="GPU時間とホスト時間の測定区間">

</div>

---

# 34-B. 主指標と補助指標

| 指標 | 開始 | 終了 | 含むもの |
|---|---|---|---|
| `gpu_kernel_ms` | 最初の対象CUDA Event | 最後の対象CUDA Event | GPU上の対象タスク区間 |
| `gpu_submit_wait_ms` | CPU投入開始 | wait・同期終了 | 投入、待機、解放、同期 |

- 方式間の主性能比較：`gpu_kernel_ms`
- ランタイムコスト分析：`gpu_submit_wait_ms`
- 予測値`C_hat`：構成選択用であり、実測値ではない

<span class="claim">異なる測定境界の値を同じmakespanとして比較しない。</span>

---

# 35. スケジューリングオーバーヘッド

スケジューリング計算時間とGPU実行時間を分離して測定した。

| アプリ | スケジューリング | GPU時間に対する割合 |
|---|---:|---:|
| black_scholes | 0.139 ms | 6.41% |
| deep_learning | 0.129 ms | 0.10% |
| hits | 0.210 ms | 0.12% |
| image_processing | 0.145 ms | 0.22% |
| machine_learning | 0.129 ms | 0.03% |
| vector_square | 0.120 ms | 0.17% |

短い処理ではオーバーヘッドが相対的に大きい。  
長時間実行または繰り返し実行されるSTGでは、配置結果の再利用が有効である。

---

# 35-A. 提案手法が効くための三条件

1. **構造的並列性**  
   readyな独立タスクがあり、`W/CP`と最大幅が1より十分大きい

2. **資源可塑性**  
   `p_hat_i(x)`がSM数に応じて変化し、追加SMに実時間上の利益がある

3. **経路整合性**  
   SMを追加するStreamが、makespanを支配する経路または合流待ちを短縮する

どれか一つが欠けると、Stream追加や非均等SM配分は効きにくい。

- Sequential Chain：構造的並列性が小さい
- Vector Square / HITS：資源可塑性が小さい
- Deep Learning：配置は効くが、現在のSM配分が経路と整合しない場合がある

---

# 36. 研究の結論

## <span class="claim">実験から言えること</span>

- 複数Streamは多くの実アプリケーションで有効
- 独立分岐が多いDAGではStream配置の効果が現れやすい
- 重要度とSM配分の追加効果は、DAGとカーネル特性に依存する
- 非均等SM配分は、均等配分や既存方式を常に上回らない
- 提案方式は条件付きで有効な二段階ヒューリスティックである

## 提案方式の位置付け

<span class="claim">すべてのケースで既存方式を上回る方式ではない。</span>  
DAG構造と実カーネルの処理特性を入力として、候補構成を構成的に決定する方式である。

---

# 37. 限界と今後の課題

現在の実験範囲では、以下は未検証である。

- 異なるGPUでの再現性
- 異なる入力サイズでのSMモデルの妥当性
- 全サイズ・全seedでの合成STG評価
- 小規模グラフでの厳密最適解との比較
- Streamごとの実測イベントによる合流待ち分析

したがって、現時点の主張は**単一GPU・固定入力・評価対象ベンチマークの範囲内**に限定する。

---

# 38. 最終主張

依存関係を持つGPUタスクグラフに対して、

1. 実カーネルの依存関係をSTGとして表現し、
2. bottom levelでStream配置の優先順位を決め、
3. 実測したSM数別時間モデルで資源配分を探索し、
4. 実GPU上のmakespanと数値検証で評価した。

その結果、<span class="claim">Stream並列性は多くのケースで有効</span>である一方、<span class="claim">非均等SM配分の追加効果は限定的で、標準的に導入すべきとは言えない</span>ことを確認した。

よって、本研究の貢献は「常に最速なスケジューラ」ではなく、<span class="claim">DAG構造と実カーネル特性に応じた有効条件と限界を明らかにした、実測ベースの二段階ヒューリスティック</span>である。

<span class="claim">実務的含意：</span>  
まずStream配置で並列性を引き出し、SM分割・非均等配分は、測定上の効果が確認できる場合に限定して適用する。
