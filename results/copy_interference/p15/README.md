# P15　コピー処理 A の末尾の遅れ

スライドの棒グラフは既存の baseline/summary.csv にある16 MiBの3条件から作成した。このディレクトリは、開始を待つブロックがあるかを調べた追加測定の記録である。

- 各16 MiBの入力を32回コピーする。1ブロック1,024スレッド。通常版と診断版の同時常駐上限はともに1 SMあたり2ブロックだった。
- plain_serial はGCなしの逐次、gc_serial と gc_parallel はAに56 SM、Bに58 SMの逐次と同時実行。通常は各114ブロック。末尾に _112 が付く対照では、コピーする総量を保ち、Aだけを112ブロックに変更した。
- a_us は元のカーネルで測定したAの実行時間（51回の中央値）。残りの時間列は別の診断用カーネルで記録した時刻に基づく11回の中央値。時刻記録には同期命令も加わるため、両者を直接足し引きしない。
- 最初のブロックの終了以降に開始したブロック数の最小・最大が late_min と late_max。last_start_us は最初と最後の開始時刻の差、trace_us は最初の開始から全ブロック完了までを表す。
- tail_only_us は先に開始したブロックがすべて終了してから、Aが完了するまでの時間。開始を待つ時間とは異なる。②では残り2ブロックだけで約169 µsを要した。112ブロックでは後から開始したブロックは0個だった。ブロック数変更に伴って各ブロックの担当範囲も変わる。
- ③では、②と同じ2個が後から開始した。L2とDRAMは baseline/summary.csv の gc_grid114_serial と gc_grid114_parallel の2処理合計値である。同時実行の遅延のうちL2ミスに起因する時間は分離できていない。

リポジトリ直下での再測定は次の手順で行う。

```bash
out=$(mktemp -d)
nvcc -std=c++17 -O3 -arch=sm_90 experiments/copy_interference/p15.cu -lcuda -L/usr/local/cuda/lib64/stubs -o "$out/p15"
"$out/p15" > "$out/timing.csv" 2> "$out/time.log"
"$out/p15" trace > "$out/blocks.csv" 2> "$out/trace.log"
python3 experiments/copy_interference/p15_summary.py "$out"
```
