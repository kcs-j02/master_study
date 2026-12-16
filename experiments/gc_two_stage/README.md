# H100でのGC効果と静的スケジューラの二段階評価

## 通常実行と修正版の評価

[スライド](../../paper/gc_summary_slides.pdf#page=11) ／ [実装](../../gc_l2_study/applications/shared_gc/revised.cuh) ／ [配分の検証](block_validation/README.md) ／ [計測結果](../../results/gc_two_stage/block_validation/report.md) ／ [再集計](summary/revised.py)

通常の `proposed`、`hlf`、`edge` 等では、担当を決めた後にCUDA Graphで起動情報だけを取得する。各タスクは1カーネルとし、実行はしない。DAGの段と1 SMあたりの最大常駐ブロック数 r でまとめ、補助側のブロック数 A と全体のブロック数 B を集計する。各組の max(ceil(A/(r×S)), ceil(B/(r×114))) の総和を使い、56 SMより少ない回数になる場合だけ64 SMを選ぶ。単独時の常駐上限は実際の並行実行数を保証しない。時間、L2の計測値、比較用の実験結果は参照しない。通常側の114 SMと補助側のGCは重なる。

ビルドと動作確認は下記の入力を用意してこのディレクトリで実行する。通常実行時の標準出力はジョブ、方式、GPU時間（ms）で、SM数は標準エラーに表示する。末尾に `-plan` を付けると実行せずにSM数と計画を出力する。

```bash
export TWO_BIN=/tmp/gctwo MODEL=/tmp/gcapps
python3 build.py
bash ../../gc_l2_study/applications/hybrid/build.sh "$MODEL"
"$TWO_BIN/ncc" pipeline proposed-plan
"$TWO_BIN/ncc" pipeline proposed
"$TWO_BIN/ncc" pipeline proposed-half
"$TWO_BIN/ct" wh_g proposed "$MODEL"
"$MODEL/hybrid" wh_g hybrid-plan "$MODEL"
python3 check_default.py "$TWO_BIN" "$MODEL/hybrid"
```

P32は[主試験の配置比較](../../results/gc_two_stage/adopted/placement.csv)と別の[8方式の追加試験](../../results/gc_two_stage/adopted/comparison.csv)。各入力でHLFNETが選んだ幅を全方式に適用した。8方式×63条件から同じ投入順・担当・SM数をまとめ、95通りを参照出力と照合した。5回の準備後、順序を変えながら各51回測定した。再測定は空のディレクトリを指定する。

```bash
python3 compare_revised.py "$(mktemp -d)" "$(mktemp -d)"
```

## 旧56 SM固定の測定記録

[報告書（7ページ）](../../paper/gc_two_stage.pdf) ／ [ブラウザ版](../../paper/gc_two_stage.html) ／ [実装](policy.hpp) ／ [全入力の集計](../../results/gc_two_stage/aggregate.csv) ／ [条件別比較](../../results/gc_two_stage/pairs.csv) ／ [追加実験](../../results/gc_two_stage/extra/aggregate.csv)

**同じ配置でのGC追加により、提案法のGPU時間は共有56 SMで7.36%短縮した。** 同じ56 SMでHLFNETから提案へ替えた効果は0.37%だった。最も主張を整理しやすいのは、前処理＋正規化相互相関（NCC）。合成画像での実験である。

| 前処理＋NCCの時間 | GCなし | 共有56 SM |
|---|---:|---:|
| HLFNET | 0.9592 ms | 0.8157 ms |
| 提案 | 0.9558 ms | 0.7936 ms |

提案の配置を固定してGCを追加すると16.97%短縮。L2は22.04%から65.51%に上がり、DRAM読出量は63.92%減った。GCを56 SMで固定し、HLFNETから提案に替えると2.71%短縮。こちらのL2は63.82%から65.51%に上がり、DRAM読出量は0.87%減った。前者と後者の短縮率は分母が異なる。

## 選択する方式

- **配置の基準はHLFNET**。各処理を1単位として残り段数を求め、最早の空き枠に置く。実行時間を事前に知らない条件で、比較した従来規則の中で全63条件の時間比が良く、強い対照になる。入力別の最速を保証しない。
- **共有情報がないときは依存辺優先（edge）と共有56 SM**。主実験の63条件ではGCなし比7.37%短縮、HLFNET比0.38%短縮、2勝61同一。DAGだけを使う。CT2は同一計画であり、改善をスケジューラ固有の効果に数えない。
- **共有入力の登録が可能な場合の拡張（proposed）**。同じ依存辺優先に下記の共有判定を加える。全条件で56 SM固定ならHLFNET比2勝57同一4敗。追加実験の48 SM固定では6勝57同一で0.59%短縮し、同じ共有判定を加えたHLFNET比では2勝61同一、0.41%短縮した。48 SMはWeb・疎行列で使った既存の配分。全条件共通の56 SMを主比較にした。入力単位の測定値から速い配分に切り替える処理はない。
- 48 SMを全対象に適用すると、追加実験内で同じ提案の56 SM比で0.56%延長した。既存手法に対する改善幅と、絶対時間の短さは区別する。Web・疎行列だけなら48 SMでGCなし比6.53%短縮、HLFNET比1.59%短縮。共有判定を同じように加えたHLFNETと7件全てが同一計画である。

## 比較法と共有情報の範囲

全方式でトポロジカル順のタスクIDと先行関係を使う。各段の最大幅と5の小さい方を物理ストリーム本数とする。stream 0は通常のまま全114 SMを利用可能。残りは1個のGCにまとめる。56は 8 × floor(114 ÷ 2 ÷ 8)。ドライバから実際の割当てを読み、[共通実行部](../../gc_l2_study/applications/hybrid/streams.cuh)で照合した。L2は共有する。

| 識別子 | 規則 |
|---|---|
| serial | 1列にID順。共通の開始・終了イベントを使うため未使用列も開始待ちと終了通知のみ行う |
| parent | [既存GPU配置](../../existing_method/task_assignment.hpp)の根の巡回割当てと最小ID親の列の継承 |
| nimble | [NimbleのAlgorithm 1](https://proceedings.neurips.cc/paper_files/paper/2020/file/5f0ad4db43d8723d18169b2e4817a160-Paper.pdf)に基づく[ストリーム割当て](nimble.hpp)。推移簡約と最大マッチングでパスを作り、上限を超えたパスは巡回割当てする。単一GPU向けの対照で、フレームワークの再現は含まない |
| hlf / scf | [Adamらの比較研究](https://authors.library.caltech.edu/records/376rf-v3s31)をもとにした[プロジェクトのGPU向け規則](../scheduler_comparison/scheduler_algorithms.hpp)を同じ単位コストで実装。終点までの段数降順／始点からの段数昇順、同点ならID順で、親の完了後の最早空き枠に配置 |
| rank | 残り段数、子の数、IDで順位を決め、割当て済み件数が最小の列を選ぶ |
| aux_first | HLFNETの配置で、最初の独立な2根の段数が異なるとき補助側を先に投入する対照 |
| edge | [依存辺優先](../../gc_l2_study/edge/scheduler.hpp)。直前段の同じ列に親がいる組、残り段数、ID、列番号の順で選ぶ。実行時の段間バリアは設けない |
| hlf_shared | HLFNETの配置に提案と同じ共有判定を追加した情報量を合わせた対照 |
| proposed | edgeに共有判定を追加。情報がない場合はedgeと一致 |

[共有入力の登録](sparse.cu)は4タスク A→C→D、B→D のWeb・疎行列だけに適用。IDはB、A、C、Dの順で0〜3。[読出範囲の積集合](../sharing_priority/sharing.hpp)から S(A,B) と S(B,C) を計算する。S(A,B)が正で後者以上なら、列への割当てを保ちBをAより先に投入する。両方に共通する入力の量を使うため、実行時刻、カーネル計測、プロファイラ、行数による処理量推定は不要。ポインタと要素数をアダプタで明示する必要がある。同じDAGに対し、依存辺だけでは対称行列と非対称行列を識別できない。

## 入力、区間、解釈

- [Webグラフ2件](../public_priority/README.md)と[疎行列5件](../public_priority/NUMERIC.md)は過去に有利と分かっていた7入力である。元の4タスクを固定。疎行列では残差先行で行列積を1回省く別計算法がさらに速い。
- [前処理＋NCC](../../gc_l2_study/edge/README.md)は合成1,024枚・29タスク、[再帰ガウシアン](../../gc_l2_study/public_apps/README.md)はKodak 24枚・96タスク。以前の2列や5個の個別GCとは異なり、今回は両者とも5列・補助4列で1個のGCを共有する。
- [GPT-2](../../gc_l2_study/additional_apps/README.md)の版4は192/64、128/64/64、255/1の1,024スレッド、版7は255/1の512スレッド。[CT2](../../gc_l2_study/applications/static_pair/README.md)はWhisper、OPUS-MT、SmolLM2の各16分割。確率変換と採点のみ。[EmbeddingBag](../gc_l2/README.md)は24/40 MiB・履歴長64の合成2表を512または8,192ブロックで集約。
- 63条件のうち48条件がCT2の同じ3入力の再分割。入力やSM数を過去の記録から選んでおり、未知の入力への一般化は未確認。NCCと再帰ガウシアンは主実験でHLFNETより速かったが、後者はGC自体の効果が明確でなかった。56 SMで埋め込み512はGCあり並列でも逐次より24.90%長い。
- 各条件で計画を事前保存し、同一の配置・投入順・SM設定を1回分にまとめた。候補選択の事前プロファイルはしない。反復前に逐次または分割前の参照版と全出力を照合。各方式5回の準備後51ラウンド、方式順を毎回シャッフルした。時間はCUDAイベントで開始から全列完了までの中央値。入力準備、CPU計画、GCの作成・破棄を除く。
- 主実験は56 SMとGCなしに加えて7件では一部の方式に48 SMも測定。追加実験は乱数シードを変え、全方式でGCなし、48 SM、56 SMを測定。主実験と追加実験の値は別々に集計した。Nimble式は追加実験のみ。Nsight Compute 2025.4.1のapp-rangeは各3回、クロック・キャッシュ制御なし。主実験はhlf、edge、hlf_shared、proposedの比較に必要な149通り、追加実験はこの4方式のGCなし・48 SMの138通りを測定した。非計測欄は空欄。
- L2率は検索ヒットセクタ数÷（ヒット＋ミスのセクタ数）、DRAM読み出しは10⁶バイト単位。それぞれ3回の中央値。時間短縮率は 100 × (1 − 比較先時間 / 比較元時間)。複数条件では時間比・読み出し量比は幾何平均、L2差は算術平均。lo、hi はラウンド内の対を保って5,000回復元抽出した短縮率の95%区間。多重比較は未補正。勝敗は中央値の大小で、統計的有意性を示す件数ではない。L2率の変化だけから時間短縮への寄与率は推定しない。

## 再現

このディレクトリで実行する。保存データの検証と再集計はPython 3とNumPy、報告書生成はさらにtypst、pymupdf、Noto Sans CJK JPを使う。

```bash
sha256sum --quiet -c records.sha256
python3 check.py
python3 check.py extra
python3 analysis.py
python3 analysis.py extra
python3 report.py
python3 preview.py
```

再測定は上記リンク先で各入力を準備し、空のTWO_OUTを指定する。CUDA 13.1、H100 PCIe、Nsight ComputeのGPUカウンタ権限を使用。build.pyが元のカーネルと入出力検査を再利用して実験用ランナーに接続する。supplement.py は最初に生成したソースを読み、実行方式を増やした別バイナリを作成する。

```bash
export WEB=/tmp/public_gpu_eval NUM=/tmp/num_priority MODEL=/tmp/gcapps
export SAMPLES=/tmp/edge_public TWO_BIN=/tmp/gctwo
export TWO_OUT="$(mktemp -d)"
python3 build.py
python3 run.py plan time profile
python3 supplement.py
python3 run.py extra plan time profile
python3 check.py
python3 check.py extra
python3 analysis.py
python3 analysis.py extra
```

上記の `time`、`plan`、`profile` は旧比較表を再現する測定モード。現在の通常実行は冒頭の手順を使う。旧比較時の実装は [archive/bench.cuh](archive/bench.cuh) に保存している。
