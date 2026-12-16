# 56 SMを共有する方式の予備検証

[旧版の生成元](report.py) ／ [6方式の選別と別分割での検証](../sm_select/README.md) ／ [個別の条件](pairs.csv) ／ [集計](aggregate.csv)

前回の個別GCと、補助全体で1つのGCを共有する方式を比較した。H100 PCIeの114 SMを8 SM単位で半分に切り下げ、56 SMを共有する。通常のstream 0には上限を設定しない。既存の分割を使った予備測定をもとに共有幅を固定し、8組の新しい行分割を巡回させた。CT2では3設定各28条件、さらに別の4設定各14条件を測定した。CT2の84条件ではGCなしよりGPU時間が7.53%短縮し、L2ヒット率が5.02ポイント上がった。全7設定共通の98条件ではGPU時間が6.14%伸びた。CT2での個別GC比ではL2が2.28ポイント下がり、時間は7.82%短縮した。

後続の選別では、このうち48条件で全候補を再測定し、選別に使っていない別の分割で再検証した。2つの実験の件数は重複するため合算しない。

[上位の手順](../README.md)で入力を準備し、このディレクトリで実行する。

```bash
bash ../hybrid/build.sh "$root"
"$root/hybrid" wh_x2 hybrid-pool-plan "$root"
GC_REPEAT=100 "$root/hybrid" wh_x2 hybrid-pool-run "$root"
sha256sum -c fixed.sha256
python3 summarize.py
python3 report.py
```

再測定には raw が空の作業コピーで python3 measure.py "$root" plan time profile life を使う。測定時の起動処理のソースは archive に保存した。実行条件と実装の出典は上位のREADMEを参照。
