# L2ヒット率が上昇しても遅くなる条件をH100 PCIeで調べる

[旧版の生成元](report.py) ／ [前回の実験](../wave_validation/README.md) ／ [同じSM総数での比較を含む集計](groups.csv) ／ [各条件の差](comparisons.csv)

## 結果

- CT2の4・5ストリーム全18条件で、提案方式と同じ通常側の担当・投入順・補助側のSM総数を維持し、補助側で1つのGCを共有する対照を新たに測った。個別GCに固定すると全18件でL2上昇と低速化が同時に起きた。L2は平均6.14ポイント上昇、DRAM読み出しは2.77%減少、GPU時間は6.77%増加した。元の配置のGCなしと比べると同じ提案方式で3.84%短縮している。
- 個別分割ではL1のグローバルロードのヒット率が18件全てで低下し、平均34.17%から14.58%に下がった。TEX由来のL2読み出しヒットは平均194万から300万セクタに増え、同ミスは176万から170万にわずかに減った。L2全体の率だけでは、上位キャッシュから流れた要求と、DRAMアクセスの削減とを区別できない。
- L1の影響確認用にグローバルロードのキャッシュ設定を変えた。L1ヒット率が全て0%でも個別分割は5.94%遅かった。ビルドと計測は別々のため、通常との差をL1による短縮分とは扱えない。
- Whisper 64行×4本で、通常側の担当・補助合計56 SMを保ち、共有を24/16/16 SMの個別GCに変更。最終完了は130.88から140.10 µs。Nsight Systemsで4番目の確率変換を調べると、開始が56.83から12.80 µsに早まっても終了は126.30から130.62 µsへ遅れた。個別分割時に、別の補助のSMが空いても残りの補助が使える範囲は広がらない。SMごとの同時処理の集中と各処理に使えるSMの制限が重なる。SM不足・各種待ち・GCの内部処理の時間寄与率までは分離していない。
- 4比較の前回の逆転条件52件と、CT2の4・5本全条件、Whisperの高速化例の和集合54件を測定した。比較の母集団が異なるため54件の勝率は指標にしていない。元のGCなし基準で前回該当20件中18件が再現した。MarianやGGMLの例には1%未満の差も含む。全モデルで共通の原因とは言えない。

## 比較方法

元の手順と同じCT2、Marian、GGMLの公開関数と出力採点処理を用いた。[通常実行のコード](../app.cu)は変更していない。[診断用ビルド](build.py)では一時ファイルで既存の各完了イベントの値を保存し、同じSessionと[測定用の制御](bench.cuh)を使う。補助側の間で割り当てるSMを比較し、通常側は全114 SMを使用できる。全555計画で未分割の計算と出力を照合。計画が同じ方式は source の実測を共用する。

|方式|通常側の担当|補助側|
|---|---|---|
|off|元の配置|GCなし|
|matched|提案と同一|GCなし|
|old|元の配置|旧配分式による個別GC|
|half|元の配置|56 SM共有|
|swap|提案と同一|56 SM共有|
|pool|提案と同一|提案と同じ合計SMを1個のGCで共有|
|new|提案|提案式で個別GC|
|plusN / minusN|提案と同一|補助Nだけ8 SM増減。許容範囲内の時間測定のみ|

- [計画](plans.csv) ／ [方式別の測定値](results.csv) ／ [ストリーム別完了時刻](lanes.csv) ／ [生データ](raw/)。時間CSVは条件、測定元、試行番号、最終完了µs、各ストリーム完了µsの順。準備10回、方式順を入れ替え101回の中央値。GPU時間にGC作成・破棄やモデル本体を含めない。
- [Nsight Computeの指標](metrics.txt)をapp-rangeで各3回計測し中央値を採用。L2はセクタのヒット数をヒットとミスの合計で割った率、DRAMは10進MB。Long ScoreboardはL1TEXの結果に依存する待ちの累積warpサイクルを実行warp命令数で割った値。区間の実時間には換算しない。増減率は条件別比の幾何平均から1を引いた百分率。ヒット率の差は算術平均。
- [階層別の追加計測](hierarchy.csv) ／ [18条件の算術平均](hierarchy_ct2.csv) ／ [キャッシュ指定を変更した対照](cg/results.csv)。L1はグローバルロード、L2の経路別指標はTEXから来た読み出しだけを集計する。全体のL2率には書き込み等も入る。計測ごとに揺らぎがあるため別計測の値は混ぜない。
- [Nsight Systemsの記録](raw/nsys.csv) ／ [時刻の集計](trace.csv)。7条件で、カーネルの投入順、グリッド、親子のストリームと時刻を照合した。先頭の確率変換の開始からの時間。準備10回を除外した21回の中央値。task=-1は全体で、end_usは最後の確率変換終了、after_usはその時点から最後の採点終了まで。異なる計測の時間は直接引き算しない。

## 再現

本ディレクトリで実行する。PDFの解説・図中の数値は今回の記録に対応する。Pythonのtypst 0.15.2とNoto Sans CJK JPを使用した。

```bash
sha256sum -c --quiet fixed.sha256
sha256sum -c --quiet measurements.sha256
python3 analyze.py
python3 hierarchy.py
python3 cg_summary.py
python3 trace.py
python3 report.py
```

再測定には raw と cg が空の作業コピーを使う。[入力の準備](../README.md)後、root に入力先の絶対パスを設定する。CUDA 13.1、Nsight Compute 2025.4.1、Nsight Systems 2025.5.2とカウンタ権限を使用した。ハードウェアカウンタと時刻測定の同時実行は避ける。

```bash
python3 build.py "$root"
python3 measure.py "$root" plan timing profile
python3 cache.py "$root"
out=$(mktemp -d)
nsys profile --sample=none --cpuctxsw=none --trace=cuda --export=sqlite -o "$out/run" "$root/diagnose" "$root" wh_f trace wh_e trace wh_g trace mt_o trace mx_f trace qw_k trace lm_b trace > "$out/trace.log" 2>&1
python3 trace.py "$out/trace.log" "$out/run.sqlite"
python3 bypass.py "$root" build run
python3 analyze.py
python3 hierarchy.py
python3 cg_summary.py
```
