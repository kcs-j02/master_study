# 既存GPUスケジューラ単体と、静的SM配分を加えた場合の比較

[採用方式と再検証](../sm_select/README.md) ／ [56 SM共有の予備検証](../shared_gc/README.md)

[個別GCと122条件の測定結果](../dag_share/README.md)

[新しい配分規則と全112条件の実測](../cache_wave/README.md)

本ページは旧方式の測定記録。現在の hybrid-plan と hybrid-run は[行数と最大常駐ブロック数による配分](../wave_validation/README.md)を使う。旧方式の通常実行を再現する場合は、保存した [旧版の起動処理](../app_v1.cu) を使って以下の手順でビルドする。

[旧版の生成元](report.py) ／ [条件別の比較](pairs.csv) ／ [集計](aggregate.csv) ／ [各方式の値](results.csv) ／ [事前決定](fixed.csv)

**通常実行は1配分のみ。** [既存GPUスケジューラ](../../../existing_method/task_assignment.hpp) の割当てを確定し、[静的配分](schedule.hpp) が入力形状とハードウェア情報だけから補助側のSM数を決める。[実行部分](bench.cuh) はstream 0を通常ストリームに保ち、stream 1以降だけにGCを1回作る。[完了待ち](../hybrid/streams.cuh) は各ストリームの最終イベントを使い、同一形状の処理の間はGCを保持する。最後にまとめて解放する。

## 実測結果

CTranslate2では単体に対して24条件中18条件でGPU時間を短縮した。時間比の幾何平均による短縮率は4.93%。作成・破棄も含む場合は1回だけで13.03%遅く、100回再利用すると1回あたり3.37%速かった。L2上昇・DRAM読出減・時間短縮が揃ったのは11条件。L2上限を外した配分より0.50%遅く、上限を設けること自体の優位性は示せなかった。

7設定全体ではGPU時間を短縮したのは56条件中23件で、時間比の幾何平均では10.19%遅くなった。Marian標準とGGMLの2設定は各8条件とも単体より遅い。各モデルの入力は共通の256行を分け直したもの。モデル推論全体や未見入力での効果は未確認。前回の結果を参考に規則を設計し、同じ入力で再評価した。

## アルゴリズムと対照

- existing はプロジェクトにある既存手法を直接呼び出す。最大階層幅と5の小さい方をストリーム数とし、独立な根は番号順、子は親と同じストリームに置く。比較する両側のタスク番号・順序・所属先は同じ。今回のDAGでは[NimbleのAlgorithm 1](https://proceedings.neurips.cc/paper_files/paper/2020/file/5f0ad4db43d8723d18169b2e4817a160-Paper.pdf)の[再実装](../../../nimble_dag_compare/scheduler.py)とも全56条件で[同一配置](matching.csv)だった。Nimbleランタイム全体との比較は行っていない。
- cap2 は同じスケジューラのストリーム上限を2本に変更した追加対照。元から2本の条件は除外した。各条件でストリーム所属を固定し、配分あり・なしを再測定した。
- off はスケジューラ単体。全て通常の非ブロッキングストリームを使用する。
- selected は事前決定した配分。stream 0は通常のままにし、補助側の1単位を8 SMとする。1単位の入出力量を8 × 1 SMあたりの常駐可能ブロック数 × 語彙数 × 8バイトと見積もる。L2容量をこの値で割って切り捨て、補助本数以上、明示指定可能な13単位以下に収める。各補助に1単位ずつ与え、残った単位を担当最大行数 / 割当SM数が最大の補助へ1単位ずつ追加する。同点は若い番号を優先し、全行が同時に収まる補助は追加対象から外す。stream 0との競合は推定に含めていない。
- equal は補助に104 SMを8 SM単位でほぼ均等に分ける。no_l2 は selected からL2容量の上限だけを外す。同じ配分が選ばれた場合は source 列の同一計測を用い、差をゼロとした。計測済みの数値を選択に渡す経路はない。

## 利用方法

[前報と同じ入力作成](../README.md)を行い、このディレクトリで実行する。root は入力作成先。実機は H100 PCIe、CUDA 13.1。hybrid-plan は実行前の配分だけを表示する。hybrid-run はGC_REPEATの回数で同一形状の処理を繰り返す。既定は1回。比較用の実行を行わず、GCは処理列ごとに1回作成する。

```bash
python3 ../extract.py "$root"
nvcc -O3 -std=c++17 -arch=sm_90 -DHYBRID_GC -I"$root" -L/usr/local/cuda/lib64/stubs -lcuda ../app_v1.cu -o "$root/hybrid_v1"
"$root/hybrid_v1" wh_b hybrid-plan "$root"
GC_REPEAT=100 "$root/hybrid_v1" wh_b hybrid-run "$root"
nvcc -arch=sm_90 -std=c++17 -O2 test_schedule.cu -o "$root/test_schedule"
"$root/test_schedule"
```

## 再現方法

既存の測定結果の再集計には下記の3行で足りる。PDF生成にはPythonのtypst 0.15.2とNoto Sans CJK JPを用いた。解説文と検証用の数値はこの実験に対応する。

```bash
sha256sum -c fixed.sha256
python3 summarize.py
python3 report.py
```

新たに実機で測定する場合は測定記録を残すため、rawが空の作業コピーを使う。plan で比較条件を保存し、time と profile は固定内容のハッシュを照合する。既存の測定済みファイルは再計測時にスキップする。

```bash
python3 measure.py "$root" plan
python3 measure.py "$root" time profile
python3 summarize.py
```

[測定プログラム](measure.py) ／ [照合と集計](summarize.py) ／ [個別試行](raw)

- 各7設定で A〜H の8分割。計56条件とcap2の28条件に4方式を適用し、同一配分を除いた283件で分割前の全出力と全損失の一致を確認した。CUDAイベントで開始から最も遅いストリームの終了までの時間を取得した。warm は10回準備後の101ラウンドで方式順を毎回シャッフルし、各方式の中央値を比較した。wins は同じラウンドでGPU時間が短縮した回数。
- life1 と life100 はセッションの作成・処理・待機・破棄までをホストで計時し、1回あたりに換算した。各1回の事前準備後に21組、7組を測定。繰り返しごとに完了を待ち、入力準備・転送・計画計算は除外した。raw の time ファイルは job,scheduler,policy,phase,trial,gpu_ms,host_us の順。
- カウンタは別実行のNsight ComputeでApplication Range Replayを使用し、10回の準備後に各3回、計849区間取得。raw の profile ファイルは job,scheduler,policy,trial,hits,misses,read_bytes の順。ヒット率は全L2参照で 100 × hits / (hits + misses)。DRAM読み出しは10⁶バイトを1 MBとした。いずれも3回の中央値。実行時間との差から因果関係や寄与率は推定しない。
