# GPUスケジューラ単体と共有GCの同条件比較

[旧版の生成元](report.py) ／ [配分アルゴリズム](policy.hpp) ／ [固定した配置](plans.csv) ／ [集計](aggregate.csv) ／ [条件別の差](pairs.csv) ／ [方式別の値](results.csv) ／ [実測値](raw)

**スケジューラ単体に共有GCを加えると、CTranslate2の出力処理では48条件中46件で速くなった。** 平均L2ヒット率は2.67ポイント上昇し、DRAM読み出しは3.08%減少、GPU時間は7.80%短縮した。3指標がそろって改善したのは32件。全7設定では112件中59件で短縮したが、時間比の幾何平均は0.60%増加した。Marianの512スレッド版ではL2が1.34ポイント上がり、DRAM読み出しが6.39%減っても全16件で遅くなった。

## 比較の作り方

[既存スケジューラ](../../../existing_method/task_assignment.hpp)を全方式で共用した。依存グラフの最大の段幅と5の小さい方をストリーム数とする。実行可能なタスクをID順に処理し、親がなければラウンドロビン、あれば最小IDの親と同じストリームに割り当てる。処理時間は全て未設定の既定値0で、割当てに使わない。

| 記号 | 実行引数 | 通常側の担当 | 残りのストリーム |
|---|---|---|---|
| A | base | 元の列0 | 全て通常 |
| B | gc | 元の列0 | 1個のGCで合計56 SM |
| C | priority | 最長の依存列 | 全て通常 |
| D | both | 最長の依存列 | 1個のGCで合計56 SM |

- A→Bが主比較。タスク配置・投入順・ストリーム間の依存待ちを同一にした。C→Dは担当変更後の同様の比較。B→DでGC使用時の担当変更を、A→Dで2つを合わせた効果を確認する。
- 終端を1、それ以外は子の最大値に1を足して残り段数とする。列ごとの最大値が最も大きい列を通常側にし、同点なら最小列番号を使う。CとDは該当列の番号と0の交換だけを行う。タスクのグループ、投入順とCUDAストリーム優先度は変えない。段数は実行時間の予測値ではない。
- 総SM数と指定単位をドライバから取得し、補助側の幅を「指定単位 × floor(総SM数 ÷ 2 ÷ 指定単位)」とする。H100 PCIeでは114 SMと8 SMから56 SMに決まる。[実行部](../hybrid/streams.cuh)で生成後のSM数を照合する。通常側は全114 SMを使え、補助側と範囲が重なる。GCの早期解放は行わない。
- 本番用の単一方式の実行では1配分だけ作る。選択に入力サイズ、タスク時間、占有率API、L2容量、過去の測定結果は渡さない。共有・半分は以前の実験で選んだ固定規則で、今回の入力で配分探索をしない。実験はこのディレクトリに分離した。既存の hybrid-run は変更していない。

## 入力と検証

[モデル・データセット・公開カーネルの取得手順](../README.md) ／ [HSOpticalFlowの入力と出典](../../public_apps/README.md) ／ [KESCOのCUDA実装](../../../benchmarks/common/kesco_benchmark_kernels.cuh)

- 出力処理はWhisper tiny.enとLibriSpeech小規模版、OPUS-MT en-deとMulti30K、SmolLM2-135MおよびQwen2.5-0.5BとWikiText-2。CTranslate2は前の3入力、MarianはOPUS-MTで512と1024スレッド、GGMLは後ろの2入力。測る範囲は公開GPU関数による確率変換と正解トークンの採点。各モデルで同じ256行を[分割A〜H](../app.cu)と[分割I〜P](../cache_wave/splits.hpp)に分け直す。入力順が行数の降順なので元の列0が最大または同率最大になる。分割前のGPU計算と全出力・全損失の一致、CPU倍精度の採点との誤差をチェックした。
- 112条件は全列が2段でA=C、B=D。重要度による担当変更の効果は判定できない。重複計画は二重計測せず、CSVの source に実測した方式を記録した。既存の off と half の配置に一致することは計画を決めた後に検査した。
- KESCO画像処理は生成した16,000×16,000画素にぼかし、エッジ抽出、合成などを適用する。機械学習は生成した160万行、200特徴、10クラスの分類。既存STGの依存辺を使用し、記載の時間は渡さない。全最終出力を逐次実行と照合し、組み込みチェックも実施した。
- NVIDIA HSOpticalFlowはframe10.ppmとframe11.ppmの640×480画素、5階層、各3回のワープ、各500回のJacobi反復。[公開実装のDAG化](../../public_apps/flow.cu)を使用し、元のComputeFlowCUDAと全画素の速度2成分がビット一致した。
- 追加3件はいずれも列1が最長。B→Dは画像処理で1.95%短縮、機械学習で2.45%延長した。3件ともAがBとDより短い。単一入力内での差に限り、別入力への一般化やL2上昇が時間短縮を引き起こしたという因果までは主張できない。

## 測定方法

[実行コード](bench.cuh) ／ [計測スクリプト](measure.py) ／ [集計方法](summarize.py)

H100 PCIe、CUDA 13.1、Nsight Compute 2025.4.1。全115条件で4方式の計画を保存してから時間とカウンタを別に測定した。重複を除いた236件で出力を検査した。各ラウンドで方式順をシャッフルし、CUDAイベントで共通の開始から最終ストリームの完了までを計時した。GC・ストリームの作成と破棄、状態のリセット、検証は時間外。出力処理は準備10回後101回、画像処理と機械学習は準備3回後21回、光フローは準備3回後31回。画像処理と機械学習では蓄積用領域を毎回リセットした。

時間は条件ごとに中央値、時間短縮率は 100 × (1 − 比較先時間 / 比較元時間)。複数条件では時間比の幾何平均を使用した。段数の異なる3件ではラウンドを対にした復元抽出を5,000回行い、中央値の比から求めた短縮率の95%区間を lo と hi に記録した。wins は各条件内で短縮したラウンド数、集計の faster は中央値が短縮した条件数。

別実行のapp-rangeで各方式3回ずつ測定し、クロック・キャッシュ制御はともにnone。L2率は 100 × ヒットセクタ数 / (ヒット＋ミスのセクタ数)、DRAM読み出しはバイト数 / 10⁶。各指標の中央値を使い、L2差はポイントの算術平均、読出削減率は読出量比の幾何平均から求めた。triple はL2上昇・DRAM読み出し減・時間短縮が同一条件で成立した件数で、統計的有意性の判定を含まない。

参考として[以前の別実験](../wave_validation/aggregate.csv)の A-P,CT2,off,half は同じ配置でGCなどの作成・破棄を含めている。単発では2.24%遅く、100回再利用で1回あたり7.45%速かった。今回のGPU時間には合算していない。

## 再現

このディレクトリで実行する。保存済みの結果から集計とPDFを再生成する場合はPython 3とtypst・pymupdfパッケージ、Noto Sans CJK JPを使用する。

```bash
sha256sum --quiet -c fixed.sha256
sha256sum --quiet -c measurements.sha256
python3 summarize.py
python3 report.py
python3 preview.py
```

実機で再測定するときはrawが空の作業コピーを使う。上の取得手順で入力を準備し、rootとpublicを各入力のディレクトリに設定する。計測用のprofileだけがGPUカウンタ権限を必要とする。

```bash
root=/tmp/gcapps
public=/tmp/edge_public
python3 build.py "$root" "$public"
nvcc -std=c++17 -O2 -arch=sm_90 test_policy.cu -o "$root/static_test"
"$root/static_test"
python3 measure.py "$root" "$public" plan time profile
python3 summarize.py
python3 report.py
python3 preview.py
```

単一方式を実行する例。引数を base、gc、priority、both のいずれかに替える。出力の時間単位はms。

```bash
"$root/static_outputs" wh_g gc "$root"
"$root/static_kesco" image both ../../../benchmarks/KESCO/BENCHMARK_image_processing/image_processing.stg
"$root/static_flow" flow both "$public/Samples/5_Domain_Specific/HSOpticalFlow/data"
```
