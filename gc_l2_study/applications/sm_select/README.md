# 6方式からSM配分を選び、別の行分割で再検証する

[全16方式の測定記録](../pdf_comparison/README.md)

[旧版の生成元](report.py) ／ [実装](policy.hpp) ／ [順位](screen/ranking.csv) ／ [再検証の集計](confirm/aggregate.csv) ／ [条件別の指標](confirm/results.csv)

## 採用方式

CTranslate2（CT2）の出力変換・採点向けに **共有・半分（half）** を選んだ。現在の通常実行は[行数と最大常駐ブロック数による配分](../wave_validation/README.md)に変更した。比較用の hybrid-half-plan と hybrid-half-run は [選別済みの方式](selected.hpp) を全入力に共通で使用する。実行時にプロファイリングも候補探索も行わない。入力行数、起動グリッド、常駐可能ブロック数、カーネル名、測定値は配分に使わない。

[既存のGPUスケジューラ](../../../existing_method/task_assignment.hpp)が決めた所属と投入順を維持する。stream 0は通常の非ブロッキングストリームで全SMにアクセスできる。補助側は最大4本のストリームが1個のGCを共有する。全SM数を指定単位で割って半分に切り下げる。H100 PCIeでは 8 × floor(114 / 8 / 2) ＝ 56 SM。各補助に56 SMずつ予約する機能はない。GCは全反復が終わってから破棄する。処理列をまたぐ依存待ちが必要なグラフは対象外。

|方式|仕組み|2本|3本|4本|5本|
|---|---|---:|---:|---:|---:|
|fair 個別・均等|通常側も含めて均等に分ける|56|40/40|32/32/24|24/24/24/24|
|half 共有・半分|全体の半分を補助間で共有|56|56|56|56|
|merge 共有・合算|fairの補助合計を1つのGCにまとめる|56|80|88|96|
|split 個別・半分|半分を補助だけで均等分割|56|32/24|24/16/16|16/16/16/8|
|depth 共有・依存段数|全体に √k / (√k ＋ D) を掛けて切り下げる|32|40|48|56|
|reserve 共有・本数補正|半分から補助2本ごとに1組減らす|56|48|48|40|

表の本数は通常側込み、数値は各GCのSM数。k は補助数、D は依存グラフの最長経路上のタスク数。今回のDは常に2で、段数が異なる場合の有効性は未確認。個別方式で余った単位は番号の小さい補助から配る。

## 選別と検証の区別

1. 3モデル各16分割の48条件でGCなしと6方式を再測定。各モデルでL2ヒット率上昇、DRAM読み出し量減少、時間短縮が平均で全て成立する方式を残した。その中で、L2差が1ポイント以上、読み出し削減率と時間短縮率が各1%以上の件数が多い順に選んだ。同数なら改善幅の下限を外した3指標改善件数、さらに同数なら時間短縮率を使用した。[事前基準](criterion.py)は選別用の計画と一緒にハッシュを保存した。
2. half は48件中21件で基準達成、30件で3指標が改善し、時間は8.14%短縮。個別・半分はL2が8.87ポイント上がったが14.87%遅かった。選別用の分割は[予備検証](../shared_gc/README.md)の一部であり、予備検証のデータは今回の集計に加算していない。
3. 方式を固定してから、[未使用の分割](splits.hpp)を巡回し、各設定14条件ずつで確認した。CT2の42条件ではGCなしより平均L2が4.50ポイント上がり、読み出し量が4.21%減り、GPU時間が7.31%短縮した。全42条件で時間が短く、40条件でL2も改善したが、3指標改善は20件、基準達成は9件。前回の個別・均等はそれぞれ25件、12件で、この指標での首位は再現しなかった。
4. CT2の個別・均等から共有・半分に変更すると、時間は6.28%短縮した一方、L2は2.52ポイント下がり読み出し量は1.32%増えた。したがって、個別方式からの追加短縮をL2向上だけで説明できない。全7設定98条件ではGCなしより7.23%遅い。採用対象はCT2の出力区間に限る。新たな文書や音声、推論全体、他機種での効果は未検証。

[入力と公開カーネルの出典](../README.md) ／ [測定方法](measure.py) ／ [集計と選別](analyze.py) ／ [選別用生データ](screen/raw) ／ [再検証用生データ](confirm/raw)

## 再現方法

このディレクトリで実行する。保存済み計測の再集計は以下の通り。PDF生成にはPythonのtypstとNoto Sans CJK JPが必要。

```bash
python3 analyze.py screen
python3 analyze.py confirm
python3 report.py
```

[上位の手順](../README.md) で作成した入力の作業先を root とし、比較用の実行と単体テストを行う。

```bash
bash ../hybrid/build.sh "$root"
"$root/hybrid" wh_z42 hybrid-half-plan "$root"
GC_REPEAT=100 "$root/hybrid" wh_z42 hybrid-half-run "$root"
nvcc -std=c++17 -arch=sm_90 -O2 test_policy.cu -o "$root/test_select"
"$root/test_select"
```

新規測定は screen、confirm、winner.txt がない別の作業コピーで行う。当時の起動処理を再現するため、その作業コピー内に限り、以下のコマンドの前に `cp ../app_half.cu ../app.cu` を実行する。選別で決まった方式を selected.hpp に出力し、再ビルドしてから再検証する。実行時は選別用のCSVを読まない。

```bash
bash ../hybrid/build.sh "$root"
cp "$root/hybrid" "$root/screen"
python3 measure.py "$root" screen plan time profile
python3 analyze.py screen --lock
bash ../hybrid/build.sh "$root"
python3 measure.py "$root" confirm plan time profile life
python3 analyze.py confirm
```

同じ配置とSM数のときはsource列の同一試行を参照した。全出力を未分割の結果と照合し、各10回の準備後に方式順を毎回変えて101回測定。CUDAイベントの全処理完了までの時間の中央値を使用。Nsight Computeのapp-rangeで別に3回、L2ヒットセクタ数をヒットとミスの合計で割った率とDRAM読み出し量の中央値を取得した。L2差は算術平均、削減率は1から条件別比の幾何平均を引いた百分率。再検証のCT2ではGCの作成・破棄込みのホスト時間も1回実行を21試行、100回反復を7試行測定した。
