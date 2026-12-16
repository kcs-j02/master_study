# H100で同時に行う2本の行列加算

[スライドP6〜10](../../../paper/gc_sm_experiments.pdf) ／ [追加実験14条件の集計](../../../results/gc_two_stage/matrix_add/boundary/summary.csv) ／ [実行時間](../../../results/gc_two_stage/matrix_add/boundary/time.csv) ／ [開始時刻の差](../../../results/gc_two_stage/matrix_add/boundary/trace.csv) ／ [カウンタ](../../../results/gc_two_stage/matrix_add/boundary/counters.csv)

## P8〜10の実験

H100 PCIeで2,048 × 2,048の独立したFP32行列加算を実行した。各スレッドは同じ入力の読み出し、加算、出力の上書きを32回繰り返す。1ブロックは256スレッドで、CUDAの占有率APIが返す上限は1 SMあたり8ブロック。Aは通常ストリームで全114 SMを使え、Bと同じSMも使える。両者のデータは共有しない。共通イベントで待機を解除し、各カーネルの開始から終了までと、先に始まった方の開始から両方の終了までを測った。

- P8ではA単独を基準にAの時間を比較した。各512ブロックのAとBを並行実行すると、Bを64 SMに制限した場合に、GCなしより全体で10.29%短縮した。L2の指標は両方を合わせた範囲。追い出し自体の回数や高速化への寄与率は分離していない。
- P9では64 SMから8 SMに減らすと、L2ヒット率は16.41ポイント上がったが、全体の時間は86.71%延びた。Bの同時常駐上限は512個から64個に減った。全52組で8 SMの方が遅かった。
- P10ではAを外し、Bを56 SMに固定した。総加算数を保ってBを440、448、449、456、512ブロックに分けた。448個と449個を比べると、最初と最後のブロックの開始時刻の差は0.64 µsから999.70 µsに変わり、Bの時間は17.48%延びた。512個ではL2ヒット率が73.24%となり、Bの時間は最短の653.74 µsだった。ブロック数によって各スレッドの担当要素やアクセス順序も変わる。常駐上限から求めた回数だけで時間を予測することはできない。
- 対照としてAも動かした5条件では、448個から449個で全体時間が6.47%延びた。A先行で12.29%、B先行で0.46%と差があり、L2の値も変わった。B単独と同じ遅延を仮定しない。

通常時間は52試行の中央値。6回の準備実行後に測定し、各ラウンドで条件の順番をシャッフルした。2本を動かす場合はAとBの投入順を交互に変えた。各条件の出力をCPUの加算結果と照合した。計測前には別領域128 MiBを上書きした。入力転送、GC作成・破棄、開始前の待機はGPU時間に含めていない。

開始時刻は別測定24試行の中央値。Bの各ブロックの先頭スレッドがglobaltimerを読み、ブロック内同期の後に処理する。最後にも同期して終了時刻を記録する。start_span_usは開始時刻の最大値と最小値の差であり、キューでの待ち時間とは異なる。lateはBの最初のブロックが終了した後に開始したBのブロック数。診断用でも常駐上限は8個。A単独ではBの診断を行わない。

Nsight Computeのapp-rangeは別測定6試行の中央値。l2_pctは全検索セクタ、read_l2_pctは読出検索セクタのヒット率。read_missesは読出ミスセクタ数。read_MBはDRAM読み出し量を10⁶バイトで割った値。max_cyclesとmax_blocksは1 SMの稼働サイクル数と累計ブロック数の各試行内最大値を集計した。実行時間とカウンタは別試行なので、同一時点のアクセス集中度は算出していない。

## 追加実験を再現する手順

プロジェクト直下から実行する。保存済みログの集計だけなら、引数なしで analyze_boundary.py を実行する。

~~~bash
set -eu
out=$(mktemp -d)
src=experiments/gc_two_stage/matrix_add
nvcc -O3 -arch=sm_90 -std=c++17 "$src/boundary.cu" -L/usr/local/cuda/lib64/stubs -lcuda -o "$out/boundary"
"$out/boundary" time > "$out/time.csv" 2> "$out/time.log"
"$out/boundary" trace > "$out/trace.csv" 2> "$out/trace.log"
ncu --replay-mode app-range --clock-control none --cache-control none --csv --page raw --print-units base --metrics sm__cycles_active.sum,sm__inst_executed.sum,sm__ctas_launched.sum,lts__t_sectors_lookup_hit.sum,lts__t_sectors_lookup_miss.sum,lts__t_sectors_op_read_lookup_hit.sum,lts__t_sectors_op_read_lookup_miss.sum,dram__bytes_read.sum,dram__bytes_write.sum,gpu__time_duration.sum \
    "$out/boundary" profile > "$out/ncu.log" 2> "$out/profile.log"
python3 "$src/analyze_boundary.py" "$out"
echo "$out"
~~~

## 初回のサイズ・反復数の比較実験

以下は別の計測で、P8〜10の追加実験とは集計を分けている。

[全32条件](../../../results/gc_two_stage/matrix_add/summary.csv) ／ [通常実行の各試行](../../../results/gc_two_stage/matrix_add/time.csv) ／ [カウンタの各試行](../../../results/gc_two_stage/matrix_add/counters.csv)

## 何を確かめたか

独立した2本の加算AとBを同時に起動し、BのSM数だけを制限した。見るのは両方の完了までの時間である。L2の再利用が増える反面、Bが少数のSMに集中して全体が遅れる条件があるかを調べた。依存タスクの配置や提案配分と他方式の優劣はこの実験単独では検証していない。既存の63条件とは別集計である。

- 1要素の処理はFP32で Z[i] = X[i] + Y[i]。AとBは入力も出力も共有しない。
- 1回と32回を比較した。各カーネルは1回起動し、各スレッドが担当する領域を指定回数処理する。毎回同じ2入力を読み、同じ出力を上書きする。結果を累積せず、反復の間に全体同期は入れない。L1を経由しない命令を使い、読み書きが省かれないようにした。
- 行列は一辺1,024、1,536、2,048、3,072の正方行列。追加実験でも一辺2,048を用いた。1枚16 MiB、2本合わせて入力4枚と出力2枚が計96 MiBになる。GPUのL2は50 MiB。全行列が同時にL2に存在すると仮定していない。
- H100 PCIeの114 SMを通常ストリームAが使用できる。BはGCなし、56 SM、64 SM、8 SM。CSVの b_sm が0ならGCなし。AはBと同じSMも使用できる。各カーネルは512ブロック、1ブロック256スレッド。CUDAの占有率APIによる同時常駐上限は1 SMあたり8ブロック。
- 各条件で出力の全要素がCPUの計算結果と一致することを確認した。計測前に128 MiBの別領域を上書きし、直前の試行による影響を抑えた。各サイズと反復数の組について6回の準備実行後、4配分の実行順を毎回シャッフルした。AとBの投入順は交互に入れ替えた。
- 共通イベントの前にホスト側の待機を入れて両方をキューに登録した。共通イベントの後、各ストリームの開始・終了イベントから時間を測った。全体時間は早い方の開始から遅い方の終了までで、待機、データ転送、GC作成と破棄は含めない。2区間の重なりが通常試行とプロファイラの各再実行で正であることを確認した。個々のSMの同時稼働時間を直接測った値ではない。
- 時間は通常実行52回の中央値を使い、第1・第3四分位数も記録した。Nsight Computeのapp-rangeはAとBをひとまとめにして6回測定した。L2ヒット率は全検索セクタのヒット数をヒット数とミス数の和で割った値。読み出し限定の値も read_l2_pct に記録した。DRAM読み出し量の単位は10進MB。max_blocks と max_cycles は各試行のSM別最大値の中央値である。プロファイラは複数回再実行するので、各カウンタと通常時間は同一試行の値とは限らない。

## 主な結果

一辺2,048、32回反復での中央値を示す。

| Bの設定 | L2ヒット率 | DRAM読み出し量 | Aの時間 | Bの時間 | 全体の時間 |
|---|---:|---:|---:|---:|---:|
| GCなし | 39.00% | 1921.56 MB | 1572.74 µs | 1759.02 µs | 1772.16 µs |
| 64 SM | 45.73% | 1583.52 MB | 1337.06 µs | 1580.72 µs | 1588.24 µs |
| 56 SM | 46.41% | 1737.38 MB | 1303.73 µs | 1597.15 µs | 1598.83 µs |
| 8 SM | 58.23% | 1230.05 MB | 1128.02 µs | 2849.06 µs | 2849.06 µs |

56 SMから8 SMに絞ると、Bの同時常駐上限は448個から64個に下がる。1 SMあたりの累計ブロック数の最大値は14.5個から64個へ増え、Bの時間は約1.25 ms延びた。52組すべてで8 SMの方が全体も遅い。Aが先に終わっても、Bの完了が全体を制約する。L2やDRAMの変化が何µsに相当するかは分離していない。

1回だけの加算ではGCなし74.19 µs、56 SMで74.22 µsだった。32回でも全サイズが速くなるわけではない。例えば一辺3,072では56 SMで4,557.63 µsとなり、GCなしの4,333.20 µsを上回った。64 SMは例示した2,048の32回で4条件中の中央値が最小だった。56 SMとの中央値の差は0.66%で、全配分の最適性は主張しない。

## 初回データでの並列性の見積もり

加算Bの512ブロックを同時に置ける上限で割り、端数を切り上げる。1 SMに最大8個を置けるため、8 SMで8回分、56 SMで2回分、64 SMで1回分になる。AとBを合わせると1,024ブロックあり、114 SMの上限は912個なので全体で2回分を要する。両方の制約の大きい方を採ると、順に8、2、2回分となる。これは容量に基づく見積もりであり、加算の反復数や実測した同期回数とは異なる。

提案手法の候補は56 SMと64 SMで、同点なら56 SMを選ぶ。この条件では実測中央値が64 SMで0.66%短く、その差は見積もりから判別できない。

## 再現手順

プロジェクト直下で実行する。既存の実測値に上書きしないよう別の出力先を使う。

~~~bash
set -eu
out=$(mktemp -d)
src=experiments/gc_two_stage/matrix_add
nvcc -O3 -arch=sm_90 -std=c++17 "$src/add.cu" -L/usr/local/cuda/lib64/stubs -lcuda -o "$out/add"
"$out/add" > "$out/time.csv" 2> "$out/device.log"
ncu --replay-mode app-range --clock-control none --cache-control none --csv --page raw --print-units base \
    --metrics sm__cycles_active.sum,sm__inst_executed.sum,sm__ctas_launched.sum,lts__t_sectors_lookup_hit.sum,lts__t_sectors_lookup_miss.sum,lts__t_sectors_op_read_lookup_hit.sum,lts__t_sectors_op_read_lookup_miss.sum,dram__bytes_read.sum,dram__bytes_write.sum \
    "$out/add" profile > "$out/ncu.log" 2> "$out/profile.log"
python3 "$src/analyze.py" "$out"
echo "$out"
~~~
