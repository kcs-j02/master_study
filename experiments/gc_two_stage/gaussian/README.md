# recursiveGaussian の追加診断

H100 PCIe、Kodak 24枚、元の proposed0 / proposed56 と同じ投入順・配置を比較した。plans.csv では同じ計画の edge0 / edge56 が実行元になる。stream 0 は通常、1〜4 は通常または共通の Green Context。CUDAのデフォルトストリームは使わない。再帰フィルタの σ は10、次数は0。事前プロファイルによる選択は行わず、SM幅の変更は原因を調べるための事後試験に限った。

## 保存済みのデータから再集計

このディレクトリで実行する。NumPyを使用。PDFとHTMLの再生成にはTypstとPyMuPDFのPythonパッケージおよびNoto Sans CJK JPが必要。報告書は実測時の固定値を使うため、新たに計測したときは report.typ の数値も照合する。

```sh
python3 analysis.py
python3 render.py
```

結果は ../../../results/gc_two_stage/gaussian/ に保存した。時間差はGCありからなしを引いた値で、負が短縮。元報告の短縮率とは符号が逆。

- run00〜11.csv と seed80720〜80731.csv はヘッダなしで job,plan,trial,ms の順。各プロセスは7条件を5組ウォームアップ後に51組測定。blocks.csv は各プロセス内の中央値の差、replication.csv は12プロセスの差の中央値と95%区間。元の試験結果は親ディレクトリの pairs.csv にある。
- ncu0〜3.csv と ops0〜3.csv は別々のカウンタ収集で、1プロセス各3反復。列名に .sum を付けたものがカウンタ名。counter_summary.csv は条件ごとに12範囲の算術平均と標本標準偏差。L2率は各範囲で hit / (hit + miss)、Long Scoreboard の比率は待ちwarp周期 / 活動warp周期。SM稼働数の換算は114 × 全SMの稼働周期合計 / 経過周期合計。NCUのリプレイは実行ごとにキャッシュやクロックが変わり得る。カウンタの差を実時間差に変換しない。
- timeline.csv と sweep_timeline.csv はCUDA起動の correlationId 順で計画に対応させた各カーネルの時刻。基準は各バッチの最初のカーネル開始。task は 24 × 段番号 + 入力番号（いずれも0始まり）。stream番号、GC使用の有無、カーネル種類、起動ブロック数を照合。各段の前後関係はストリーム内で完結する。last.csv と sweep_last.csv は最後に終わったストリームのみを分解し、開始前とカーネル間の空きを残差に含めた。critical_stream.csv は条件別の平均と標本標準偏差、streams.csv はストリーム別、stream3_tasks.csv と width_tasks.csv は個別の処理の集計。
- nsys_times.csv と sweep_times.csv はトレース中、width_times.csv はトレースなしのイベント時間。GCなしを幅0で表す。114 は全SMが使用可能なGC。追加試験は各条件101回。プロファイラを使った平均と、使わない試験の中央値を直接差し引かない。報告の14.72 µsと転置の13.94 µsは別の測定。

## H100での再計測

元実験の環境を使用する。TWO_BIN の既定値は /tmp/gctwo、SAMPLES は /tmp/edge_public。前者には親ディレクトリの build.py が生成した kodak.cu と kodak、後者にはNVIDIA公開サンプルと kodak.bin が必要。元バイナリとデータのハッシュは親結果の fixed.sha256 で確認する。ビルド環境が変わればバイナリのハッシュが変わる場合がある。記録を保持するため別の作業コピーで、結果の gaussian ディレクトリを空にしてから行う。repeat、shuffle、counters は既存CSVをスキップする。Nsight Systemsの中間ファイルは /tmp/ga_trace と /tmp/ga_sweep の名前で上書きする。

```sh
python3 repeat.py
python3 shuffle.py build
python3 shuffle.py
python3 counters.py
python3 counters.py ops
bash trace.sh
python3 timeline.py
bash widths.sh build
bash widths.sh
python3 timeline.py sweep
python3 analysis.py
```

Nsight Compute 2025.4.1、Nsight Systems 2025.5.2。カウンタ解釈の参考は [NVIDIA Profiling Guide](https://docs.nvidia.com/nsight-compute/ProfilingGuide/index.html)。
