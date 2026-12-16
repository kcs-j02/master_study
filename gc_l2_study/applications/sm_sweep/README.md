# タスク配置を固定して全ストリームにGCを使う比較実験

[事前計画](fixed.csv) ／ [順位・最速・最高L2](summary.csv) ／ [全9,425配分とGCなし28件](allocations.csv) ／ [通常のstream 0とGCを併用する実装](../hybrid/README.md)

[前回のスケジューラ](../../methods/policy.hpp) でストリームとSM数を静的に決定した。全56計画を保存し、192＋64行の7設定とCT2の残り各7分割に対して実行した。選択済みのストリーム所属と投入順を固定し、SM数だけを変更した。時間やカウンタを計画に戻す処理はない。

- [実機照会](check.cu)では標準8 SM単位で明示指定できる合計は104 SM、残余10 SM。[出力](hardware.txt) の列は指定数、戻り値、更新されたパラメータ、明示群、残余群の順。最終行は112 SMの指定が失敗し、出力欄は無効。
- 使用しない残余を許す場合は、各群が8以上の8の倍数で合計104以下。114 SMを全て使う場合は1群だけドライバが返す残余群。他の群が8以上の8の倍数で合計104以下。2本で78＋26＝104通り、3本で286＋234＝520通り、4本で715＋1,144＝1,859通り。ストリームの左右を区別した。SM物理番号や別の分割粒度の全探索は行っていない。
- Bは10回準備後101回、それ以外は21回測定。最大20計画のグループ内で試行ごとに順をシャッフルした。各配置で出力全要素と損失を分割前のものと照合した。CUPTI User RangeでGPU区間のL2ヒット・ミスセクタとDRAM読み出しバイト数を3回取得した。複数パスで同じ範囲を再実行し、範囲名と件数を照合した。カウンタと時間は別実行。
- raw の時間は job, sm, trial, ms、プロファイルは job, sm, repeat, passes, hits, misses, read_bytes の順。事前案が静的評価値を最小にすること、全候補の漏れ・重複、測定回数は [summarize.py](summarize.py) が独立に確認する。集計は中央値。GCなしは順位外。

[公開モデルの入力](../README.md) を用意し、H100 PCIeとCUDA 13.1、CUPTI samples/commonを使用する。ここでの root は入力作成先。保存済みの結果から再集計するには最終行だけを実行。再計測は raw を空にした別の作業コピーで行う。

```bash
bash build.sh "$root"
nvcc -arch=sm_90 -L/usr/local/cuda/lib64/stubs -lcuda check.cu -o "$root/check"
"$root/check" > hardware.txt
bash run.sh "$root" plan
bash run.sh "$root" both {wh,tm,tl}_{a,b,c,d,e,f,g,h} {mt,mx,lm,qw}_b
python3 summarize.py
```
