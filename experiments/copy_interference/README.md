# 共有L2を使うコピー処理の逐次実行と同時実行

[スライド42〜44](../../paper/gc_summary_slides.pdf#page=42) ／ [6条件の比較（P50）](../../paper/gc_summary_slides.pdf#page=50) ／ [集計](../../results/copy_interference/baseline/summary.csv) ／ [GPU時間](../../results/copy_interference/baseline/timing.csv) ／ [カウンタ](../../results/copy_interference/baseline/counters.csv) ／ [Nsight Computeログ](../../results/copy_interference/baseline/ncu.log)

## 追加診断　各112ブロックでL2ヒット率が低下する理由

[付録 P51〜53](../../paper/gc_summary_slides.pdf#page=51) ／ [診断結果](../../results/copy_interference/reuse/summary.csv) ／ [カウンタ](../../results/copy_interference/reuse/counters.csv) ／ [診断用カーネル](reuse.cu)

GCをAに56 SM、Bに58 SMとした同時実行が対象。既存のブロック別計時で、各114ブロックのA側で最初の1個が終了した後に始まったのは、全9サイズ、各11試行ともID 112と113だった。各16 MiBでは先行処理がすべて終わってからこの2個の最後が終わるまでの中央値は197.57 µs。2個が担当する入力は合計280 KiBで、出力を含めても560 KiB。この間は他のブロックからの競合が少ない。

P45〜46の通常測定とは別に、同じ診断用カーネルで以下の4条件を測った。Nsight Computeのapp-rangeで各5回の中央値を求めた。各16 MiBの値を示す。

| 条件 | Aの対象2個の処理 | 全体のL2読み出しヒット率 | DRAM読み出し量 |
|---|---|---:|---:|
| repeat114 | 同じ入力を32回読む | 0.959% | 1,012.89 MiB |
| fresh114 | 32回とも異なる入力アドレスを読む | 0.407% | 1,021.40 MiB |
| once114 | 1回だけコピーする補助対照 | 0.402% | 1,012.88 MiB |
| repeat112 | 各112ブロックに全データを再配分して32回コピー | 0.468% | 1,020.37 MiB |

fresh114ではAの対象2個の読み出し先だけを変える。最初の31回は別配列の重ならない領域を読み、最後は元の入力を読む。出力先、読み書きの回数、最終結果はrepeat114と同じ。once114だけは総コピー量が異なる。どの条件でも両方の出力を照合し、処理時間はこの診断カーネルから算出していない。

各16 MiBで2個が初回以降に読み直す量は280 KiB × 31 ＝ 8.48 MiB。再利用を止めたときのDRAM読み出し増加量8.51 MiBとほぼ一致した。各112ブロックの方が同じ領域を他の処理と重なる時間帯に読み、終了間際に集中していたヒットが減ったと考えられる。各12 MiBではrepeat114とrepeat112の差3.62ポイントのうち、読み出し先の変更で生じた差は0.61ポイントにとどまる。ブロック数変更でアクセスの間隔や担当範囲も変わるため、この2個だけで全サイズの差を説明できない。ヒット率は2処理を合わせた値であり、個別ブロックのヒット率は測っていない。

リポジトリ直下で再集計だけを行う場合は最後のコマンドのみ使う。再測定するとログを上書きする。

```bash
mkdir -p results/copy_interference/reuse
nvcc -O3 -std=c++17 -arch=sm_90 experiments/copy_interference/reuse.cu -lcuda -o /tmp/gc_copy_reuse
ncu --replay-mode app-range --clock-control none --cache-control none --csv --page raw --print-units base --metrics lts__t_sectors_op_read_lookup_hit.sum,lts__t_sectors_op_read_lookup_miss.sum,dram__bytes_read.sum /tmp/gc_copy_reuse > results/copy_interference/reuse/ncu.log 2> results/copy_interference/reuse/device.log
python3 experiments/copy_interference/reuse_summary.py
```

## 追加実験　各114ブロックと各112ブロックを比較（P45〜46）

[スライド](../../paper/gc_summary_slides.pdf#page=45) ／ [起動数の効果](../../results/copy_interference/block_compare/block_effect.csv) ／ [GCの効果](../../results/copy_interference/block_compare/gc_effect.csv) ／ [全条件の時間・L2・DRAM・開始時刻](../../results/copy_interference/block_compare/summary.csv) ／ [実験コード](block_compare.py)

H100 PCIeの114 SMで独立した2本のコピーを同時に実行した。P43〜44や前回のサイズ別試験とは別に9サイズを再測定した。8〜32 MiBの各サイズで、GCなし／ありと各114／112ブロックの4条件に加え、SM配分を入れ替える条件、Aのみ113または112ブロックにする条件を測った。依存タスクの主試験63条件とは別の診断実験。

### 同じGCで起動ブロック数だけを変えるとどうなるか

| 入力 / 本 | GCなし 各114 (µs) | GCあり 各114 (µs) | GCなし 各112 (µs) | GCあり 各112 (µs) | GCありの短縮率 | 短縮率の95%区間 |
|---|---:|---:|---:|---:|---:|---:|
| 8 MiB | **223.04** | 263.23 | 232.90 | 234.43 | 10.94% | 10.65〜11.28% |
| 12 MiB | 562.18 | 629.34 | 559.33 | **555.42** | 11.75% | 11.28〜12.23% |
| 14 MiB | **1,123.74** | 1,290.59 | 1,132.00 | 1,132.38 | 12.26% | 12.18〜12.35% |
| 16 MiB | **1,298.37** | 1,491.26 | 1,308.38 | 1,307.78 | 12.30% | 12.23〜12.47% |
| 20 MiB | **1,630.59** | 1,869.50 | 1,643.07 | 1,642.43 | 12.15% | 12.06〜12.24% |
| 24 MiB | **1,960.99** | 2,247.81 | 1,975.68 | 1,974.91 | 12.14% | 12.02〜12.22% |
| 26 MiB | **2,126.62** | 2,439.90 | 2,142.53 | 2,142.43 | 12.19% | 12.15〜12.24% |
| 28 MiB | **2,292.00** | 2,627.94 | 2,307.20 | 2,306.75 | 12.22% | 12.17〜12.32% |
| 32 MiB | **2,621.57** | 3,006.94 | 2,641.38 | 2,642.40 | 12.12% | 12.05〜12.20% |

太字は各行の最短時間。短縮率は同じGC配分で 100 ×（1 − 各112の中央値 ÷ 各114の中央値）。全459組で各112の方が速かった。GCなしでは、各112への変更で9サイズ中8件が遅くなった。ブロック数を減らせば常に速いとはいえない。

### L2が改善しても遅れた理由と、起動数の変更で短縮した理由

各16 MiB、各114ブロックでGCを使うと、L2読み出しヒット率は0.43%から0.98%に上がり、DRAM読み出し量は1,021.14 MiBから1,012.83 MiBに減った。Bは7.14 µs短縮したが、Aは194.53 µs延びた。両方の終了を待つため全体は1,298.37 µsから1,491.26 µsに延びた。

- **起動数とSM数の関係**　1ブロック1,024スレッドで、このカーネルの同時常駐上限は1 SM当たり2ブロック。Aの56 SMに置けるのは112個。B側58 SMに空きがあってもAは使えず、Aの残り2個は先行ブロックの終了を待った。上限値は原因調査だけに使った。
- **ブロック別の時刻**　[各16 MiBの計時ログ](../../results/copy_interference/block_compare/16/blocks.csv)で、Aの最初のブロック終了後に始まった2個のうち、早い方の開始はA開始の1,257.28 µs後、遅い方の開始は1,264.29 µs後だった。時刻はそれぞれ11試行の中央値。割当を逆にした場合はBの2個が遅れて開始した。通常の時間測定でも両配分で各459試行すべてで56 SM側が最後に終了した。
- **起動数を減らした結果**　A・Bとも112個にすると、全9サイズで遅れて始まるブロックはゼロ。各16 MiBではA終了時刻からB終了時刻を引いた差の中央値が201.34 µsから1.38 µsに縮まり、全体時間は183.49 µs短縮した。Aだけ112個に変えた場合も全体は1,304.64 µsまで短縮した。全サイズでヒット率は下がりDRAM読み出し量は増えたため、主因は最後の2個の待ちの解消と考えられる。入力と総コピー量は同じだが各スレッドの担当範囲も変わるので、待ち時間だけの厳密な寄与率は求めていない。
- **各112でGCを追加した効果**　8 MiBでは0.66%延長。12 MiBでは0.70%短縮したが、時間変化の95%区間は−1.30〜+0.09%でゼロを含む。14〜32 MiBは全7サイズで差の絶対値が0.05%未満。今回の10.94〜12.30%の短縮は、GCありのまま起動数を変えた結果である。

### 計測と再集計

各タスクは入力を同じ出力に32回コピーする。全条件で両方の出力を照合。各サイズで7条件をラウンドごとにシャッフルし、5回の準備後に各51回測った。GPUの最初の開始から最後の終了までを測り、転送やGC作成・破棄は除いた。計時用カーネルで別途11回、Nsight Computeのapp-rangeで別途3回測定し、各指標の中央値を求めた。2つのCSVの区間はラウンド51組を5,000回復元抽出した中央値比の2.5、97.5パーセンタイル。各比較についての区間で多重比較補正は行っていない。block_effect.csv は短縮を正、gc_effect.csv は延長を正とする。

リポジトリ直下から実行する。保存済みの結果から再集計する場合は2行目のみ実行する。measure は新たなGPU計測でログを上書きする。

```bash
python3 -B experiments/copy_interference/block_compare.py measure
python3 -B experiments/copy_interference/block_compare.py summary
```

## 各112ブロックの逐次・同時実行を3条件で比較（P47〜48）

[スライド](../../paper/gc_summary_slides.pdf#page=47) ／ [集計CSV](../../results/copy_interference/grid112/summary.csv) ／ [実行時間](../../results/copy_interference/grid112/timing.csv) ／ [カウンタ](../../results/copy_interference/grid112/counters.csv) ／ [計測コード](grid112.cu)

P43〜44と同じ順で①逐次・GCなし、②同時・GCなし、③同時・GCありを比較した。全条件でA・Bとも各112ブロック、1ブロック1,024スレッド、32回コピー。通常ストリームでは全114 SMを使用でき、③のみAを56 SM、Bを58 SMに制限する。P46とは別に3条件を各ラウンドでシャッフルし、全9サイズを再計測した。各条件でAとBの出力を検証した。

各16 MiBの完了時間の中央値は順に629.47、1,308.35、1,308.32 µs。②と③の差は0.03 µs。各14〜32 MiBの7サイズでは、GCの有無による同時実行の時間差は②比で最大約0.054%。各12 MiBでは③が②より0.31%速かったが、変化率の95%区間は−0.86〜+0.21%だった。各8 MiBでは③が1.18%遅かった。各112にそろえたときに一貫してGCが速くなる傾向は見られなかった。

集計CSVで primary は①→③、only_parallel は①→②、only_gc は②→③。change_pct は時間の増加率、lo と hi は51ラウンドを組にして5,000回復元抽出した95%区間。P47は各51回の中央値、P48は別に測った各3回の中央値。再集計のみなら末尾のPythonコマンドを実行する。GPU計測はログを上書きする。

```bash
mkdir -p results/copy_interference/grid112
nvcc -O3 -std=c++17 -arch=sm_90 experiments/copy_interference/grid112.cu -lcuda -o /tmp/gc_grid112
out=results/copy_interference/grid112
/tmp/gc_grid112 time > "$out/timing.csv" 2> "$out/device.log" &&
ncu --replay-mode app-range --clock-control none --cache-control none --csv --page raw --print-units base \
  --metrics lts__t_sectors_op_read_lookup_hit.sum,lts__t_sectors_op_read_lookup_miss.sum,dram__bytes_read.sum,dram__bytes_write.sum \
  /tmp/gc_grid112 profile > "$out/ncu.log" 2> "$out/profile.log"
python3 experiments/copy_interference/grid112_summary.py
```

## GCなしの逐次実行を基準にした32回コピー

AとBはそれぞれ異なる入力配列を同じ大きさの出力配列に32回コピーする。逐次ではAの終了をBが待つ。同時では両方が共通の開始イベントを待つ。GPUの最初の開始から両方の終了までを測る。GCの作成・破棄やホスト転送は含まない。

| CSVの接頭辞 | A / Bの使用可能なSM | A / Bの起動ブロック数 | 実行順 |
|---|---|---|---|
| plain | 通常ストリームで全114 SMを共有 | 114 / 114 | 逐次・同時 |
| gc | GCで56 / 58に分割 | 56 / 58 | 逐次・同時 |
| gc_grid114 | GCで56 / 58に分割 | 114 / 114 | 逐次・同時 |

通常ストリームにはGCを適用しない。試験用に作成したGCのストリームはこの間は休止する。114 SMは利用できる上限で、全SMが常時動くことを意味しない。各ブロックは1,024スレッド。同じコピーカーネルで起動ブロック数を変えると、スレッド当たりの担当範囲が変わる。入力サイズとコピーの総量は共通。

- **P42〜44の主比較**　AとBを各114ブロックに統一。①逐次・GCなし（plain_serial）、②同時・GCなし（plain_parallel）、③同時・GCあり（gc_grid114_parallel）を比べる。各16 MiBの全体時間は順に629.98、1,298.94、1,491.58 µs。①から②で106.19%延長し、②から③でさらに14.83%延長した。L2読み出しヒット率は84.15、0.40、0.96%。DRAM読み出し量は97.50、1,021.30、1,012.77 MiB。
- **9サイズの最短時間**　各12・14・16・20 MiBでは①、各8・24・26・28・32 MiBでは②が最速。③も後者の5サイズで①より短縮したが、全9サイズで②より11.36〜17.77%遅かった。
- **P50の追加条件**　右端の gc_parallel ではGCによるSM制限に加え、起動ブロック数も56 / 58に変わる。各16 MiBで1,582.24 µs。集計CSVで①→②は only_parallel、①→③は grid114、②→③は only_gc を参照。従来の primary は①→gc_parallel に対応する。
- **P49の追試**　[GC固定の別試験](../../results/copy_interference/summary.csv)を使用。先行研究と対応するA単独とA同時の比較は、AのSM数を両方で56に固定している。

各入力サイズで6条件をラウンドごとにシャッフルし、5回の準備後に時間を51回、別にNsight Computeでカウンタを3回測定。表は中央値。集計CSVの speedup は基準時間 ÷ 比較時間、change_pct は（比較時間 ÷ 基準時間 − 1）× 100。lo と hi は同じラウンドを組にして5,000回復元抽出した変化率の95%区間。L2は読み出しヒットセクタ数 ÷ 読み出し全セクタ数。これらの独立コピーの試験は依存タスクの主試験63条件に含めない。

### 再現手順

リポジトリの直下で実行する。保存データからの再集計には末尾のPythonコマンドだけを使う。GPU計測は保存データを上書きする。

```bash
out=results/copy_interference/baseline
mkdir -p "$out"
nvcc -O3 -std=c++17 -arch=sm_90 experiments/copy_interference/baseline.cu -lcuda -o /tmp/gc_copy_baseline
/tmp/gc_copy_baseline time > "$out/timing.csv" 2> "$out/device.log"
ncu --replay-mode app-range --clock-control none --cache-control none --csv --page raw --print-units base \
  --metrics lts__t_sectors_op_read_lookup_hit.sum,lts__t_sectors_op_read_lookup_miss.sum,dram__bytes_read.sum,dram__bytes_write.sum \
  /tmp/gc_copy_baseline profile > "$out/ncu.log" 2> "$out/profile.log"
python3 experiments/copy_interference/baseline_summary.py
```

## 12〜32 MiBで同時実行にGCを加えると遅れた原因

[GCの有無を比較したCSV](../../results/copy_interference/tail_sweep/comparison.csv) ／ [全56条件の診断結果](../../results/copy_interference/tail_sweep/summary.csv) ／ [計測と再集計](tail_sweep.py)

P43とは別にH100 PCIeで同時実行のみを再測定した。各入力の大きさは12、14、16、20、24、26、28、32 MiB。16 MiBの計測コードを使い、配列の対象範囲を引数にした。7条件の内容は下の16 MiBの節を参照。各サイズで各条件の時間を51回、ブロック別時刻を11回、Nsight Computeのカウンタを3回、別々に測った。各条件の代表値は中央値。各タスクのブロック数をそろえた上でGCの有無を比較した。

- 各114ブロックでは全8サイズで56 SM側の2個が先行ブロックの完了後に開始した。SM配分を逆にすると遅れる側も逆転し、両配分ともそれぞれ408試行すべてで56 SM側が最後に完了した。各112ブロックでは遅れて開始するブロックはなかった。ブロック数を変更しても総コピー量は同じだが、スレッドの担当範囲は変わる。
- 12 MiBの入出力4配列は48 MiB。各114ブロックではGCでL2読み出しヒット率が42.46%から46.29%へ上がり、Bの所要時間は35.39 µs短縮した。Aは70.46 µs延び、2本全体は564.00 µsから632.70 µsに延びた。各112ブロックでは1.24%短縮したが、ヒット率は44.20%から42.33%に下がった。
- 14〜32 MiBでは入出力4配列が合計56〜128 MiB。各114ブロックではGCを加えてもL2読み出しヒット率は最大1.40%で、全体時間は14.58〜14.93%延びた。各112ブロックでの時間差は全7サイズで0.05%未満で、各95%区間はゼロを含む。
- comparison.csv の increase_pct は100 ×（GCあり時間の中央値 ÷ GCなし時間の中央値 − 1）。lo_pct と hi_pct は同じラウンドを組にして5,000回復元抽出した変化率の95%区間。各サイズのディレクトリに元のログを収録した。

リポジトリ直下から再集計するには最後のコマンドのみ使用する。measure はGPUで再測定し、既存ログを更新する。

```bash
python3 experiments/copy_interference/tail_sweep.py build
python3 experiments/copy_interference/tail_sweep.py measure
python3 experiments/copy_interference/tail_sweep.py summary
```

## 各8 MiBでの容量とブロック開始時刻

同時実行する2本のコピーが触る配列は、入力A・出力A・入力B・出力Bの各8 MiBで合計32 MiB。32回とも同じ範囲を使う。L2の容量50 MiBを下回る。32 MiBはアクセスする配列の範囲で、実測したL2占有量ではない。読み出しの累計は512 MiBで、書き込みも512 MiB。

[追加実験7条件](../../results/copy_interference/tail8/summary.csv) ／ [ブロック別時刻](../../results/copy_interference/tail8/blocks.csv) ／ [計測ログ](../../results/copy_interference/tail8/ncu.log)

P43とは別に、下記の16 MiB試験と同じ手順でサイズを8 MiBに変えた。各114ブロックでは同時・GCなし223.07 µs、同時・GCあり262.18 µs。56 SM側でブロック2個が遅れて始まり、SM割当を交換すると遅れも反対側へ移った。Aだけ112ブロックにすると遅れて始まるブロックがなくなり、228.03 µsまで短縮した。入力と計算量は同じだが、各スレッドの担当範囲は変わる。P43の9サイズ比較とは測定回が異なる。

再集計のみなら最後のコマンドを使う。build は保存した16 MiB版から8 MiB版を生成する。run はH100で測定結果を更新する。

```bash
bash experiments/copy_interference/tail8.sh build
bash experiments/copy_interference/tail8.sh run
bash experiments/copy_interference/tail8.sh summary
```

## 追加検証　なぜ各16 MiBでGCを加えると遅れたか

[7条件の集計](../../results/copy_interference/tail/summary.csv) ／ [CUDAイベントの時間](../../results/copy_interference/tail/timing.csv) ／ [ブロックの時刻](../../results/copy_interference/tail/blocks.csv) ／ [Nsight Computeログ](../../results/copy_interference/tail/ncu.log) ／ [実装](tail.cu)

P43とは別に同時実行のみを再測定した。各16 MiBを32回コピーする。タスクごとのSM数と起動ブロック数を変え、遅れがどちらのタスクに生じるかを確認した。全条件で入力・出力サイズと総コピー量は同じ。ブロック数を変えるとスレッドごとの担当範囲が変わる。

| 条件 | 割当SM A / B | ブロック A / B | 後から開始 A / B | L2読出ヒット率 | DRAM読出 MiB | 全体 µs |
|---|---|---|---|---:|---:|---:|
| plain114 | 114を共有 | 114 / 114 | 0 / 0 | 0.44% | 1,021.15 | 1,298.62 |
| split114 | 56 / 58 | 114 / 114 | 2 / 0 | 0.98% | 1,012.82 | 1,490.75 |
| swap114 | 58 / 56 | 114 / 114 | 0 / 2 | 0.98% | 1,012.81 | 1,490.50 |
| split113_114 | 56 / 58 | 113 / 114 | 1 / 0 | 0.78% | 1,016.03 | 1,499.97 |
| split112_114 | 56 / 58 | 112 / 114 | 0 / 0 | 0.55% | 1,019.23 | 1,303.81 |
| plain112 | 114を共有 | 112 / 112 | 0 / 0 | 0.50% | 1,020.17 | 1,308.16 |
| split112 | 56 / 58 | 112 / 112 | 0 / 0 | 0.49% | 1,020.26 | 1,308.58 |

- **後から開始**は、そのタスクの最初のブロックが終了した後に開始したブロック数。別の計時用カーネルで各11回測り、毎回同じ個数を観測した。開始・終了は各ブロックの先頭スレッドが読み取ったGPU時刻で、計時用の同期を含む。時間の主比較は計時命令を追加していないカーネルを各51回、カウンタは別に3回測定した中央値。
- 両カーネルの1 SMに同時常駐できる上限は各2ブロック（1,024スレッド/ブロック）。この値は原因診断のために取得し、配分の決定には使わない。split114ではAの56 SMに112ブロックしか同時常駐できず、最後のブロックの開始はAの最初の開始から1,265.76 µs後。通常計測ではAがBより198.78 µs遅く完了した。割当を逆にするとBが200.54 µs遅れた。
- Aだけ112ブロックにすると全体時間が186.94 µs短縮した。これは当初のGCありとなしの差192.13 µsの97.3%に相当する。ブロック数変更の効果を含む差分であり、単一要因の寄与率とは断定できない。両方を112ブロックに固定した対照でもGCの時間短縮は確認できなかった。

リポジトリ直下から実行する。保存データの再集計は最後のコマンドのみで行える。

```bash
out=results/copy_interference/tail
mkdir -p "$out"
nvcc -O3 -std=c++17 -arch=sm_90 experiments/copy_interference/tail.cu -lcuda -o /tmp/gc_tail16
/tmp/gc_tail16 time > "$out/timing.csv" 2> "$out/device.log"
/tmp/gc_tail16 trace > "$out/blocks.csv" 2> "$out/trace.log"
ncu --replay-mode app-range --clock-control none --cache-control none --csv --page raw --print-units base \
  --metrics lts__t_sectors_op_read_lookup_hit.sum,lts__t_sectors_op_read_lookup_miss.sum,dram__bytes_read.sum,dram__bytes_write.sum \
  /tmp/gc_tail16 profile > "$out/ncu.log" 2> "$out/profile.log"
python3 experiments/copy_interference/tail_summary.py
```

## 追加計測　SM配分とSM ID別の速度向上率

[SM配分ごとの結果](../../results/copy_interference/sm/summary.csv) ／ [114基のSM別集計](../../results/copy_interference/sm/physical.csv) ／ [生の処理時間](../../results/copy_interference/sm/timing.csv) ／ [カウンタ](../../results/copy_interference/sm/counters.csv) ／ [ブロックの開始・終了](../../results/copy_interference/sm/blocks.csv)

SM配分別の計測は、入力サイズ別試験とは別に行った。同じ56 / 58 SMでも試行が異なるため時間やヒット率は少し変動する。個別SMの計測はブロックに計時処理を加えた別試験。

- **配分別**　入力を各16 MiBに固定し、GCでAを8〜104 SMの8 SM刻み、Bを残りの106〜10 SMとした。実際の割当数を照合した。1 SM当たり1ブロック相当のため、配分に伴ってブロック数も変わる。各配分でAの完了を待ってBを始める逐次実行と、共通のイベントから両方を開始する同時実行を比較した。各51回の中央値を使用した。
- **Speedup**　同じSM配分の逐次時間 ÷ 同時時間。1倍より大きければ同時実行が速い。total は2本全体、a と b はその実行中の各タスク。lo と hi はラウンド単位で5,000回復元抽出した95%区間。配分によって逐次時間も変わるため、配分を選ぶ際は完了時間そのものを比べる。
- **個別SM**　56 / 58 SMで、計測専用の [per_sm.cu](per_sm.cu) を使用した。各ブロックでSM IDとGPU時刻を記録し、SMの移動がなく、各パスで1基に1ブロックずつ対応することを全試行で確認した。再読み出し条件は同一SM上のコピーと再読み出しのブロック時間を足した。各SMのSpeedupは同じIDの逐次時の中央値 ÷ 同時実行時の中央値。計時とブロック内同期の負荷を含み、起動間隔を含まない。全体の所要時間は計時処理を加えていない実行から求めた。
- **カウンタ**　Nsight Computeのapp-rangeでAとBを含む区間を各3回測った。SMごとのキャッシュカウンタは取得していない。GH100向けの[利用可能な指標](../../results/copy_interference/sm/metrics.txt)にはDRAMの行ヒット数・ミス数がない。DRAM行ヒット率は算出せず、読み出し量を示した。L2ミス率をDRAMヒット率として扱っていない。
- **観測結果**　全体のSpeedupは、1回再読み出しでは13配分すべてで1を超え、32回コピーではAが40〜80 SMの6配分で1を下回った。56 / 58 SMでは順に1.31倍、0.71倍。いずれも逐次と同時の双方でGCを使用しているため、GC導入そのものの効果は判定できない。

### 追加計測の再現手順

リポジトリ直下から実行する。保存済みデータの再集計には末尾のPythonコマンドだけを使用する。GPUを使うコマンドは測定データを更新する。

```bash
out=results/copy_interference/sm
mkdir -p "$out"
nvcc -O3 -std=c++17 -arch=sm_90 experiments/copy_interference/copy.cu -lcuda -o /tmp/gc_sm_copy
nvcc -O3 -std=c++17 -arch=sm_90 experiments/copy_interference/per_sm.cu -lcuda -o /tmp/gc_copy_sm_detail
ncu --query-metrics --chip gh100 | grep -E '^dram__|^lts__t_sectors_op_read_lookup' > "$out/metrics.txt"
/tmp/gc_sm_copy split > "$out/timing.csv" 2> "$out/device.log"
ncu --replay-mode app-range --clock-control none --cache-control none --csv --page raw --print-units base \
  --metrics lts__t_sectors_op_read_lookup_hit.sum,lts__t_sectors_op_read_lookup_miss.sum,dram__bytes_read.sum,dram__bytes_write.sum \
  /tmp/gc_sm_copy split-profile > "$out/ncu.log" 2> "$out/profile.log"
/tmp/gc_copy_sm_detail > "$out/blocks.csv" 2> "$out/blocks.log"
python3 experiments/copy_interference/split_summary.py
```

## GC固定の入力サイズ別試験で比較した条件（P49）

この試験の[元のソース](../../results/copy_interference/copy_original.cu)を計測時のハッシュのまま保存している。

[Elvingerら（SoCC 2025、§4.3、図3）](https://anakli.inf.ethz.ch/papers/gpu_interference_socc25.pdf#page=4) の実験を参考に独自に実装した。先行研究はH100の64 SMと68 SMに別々のGCを割り当て、単独時に対する1本の時間比を調べた。今回は2本の完了時間も測る。実機はH100 PCIe、L2は52,428,800バイト。114 SMをGCで56 SMと残り58 SMに分割し、取得したSM数を記録した。CUDA 13.1、Nsight Compute 2025.4.1を使用。論文とハードウェア構成や実装が異なる追試である。

- 各入力は8、12、14、16、20、24、26、28、32 MiB。1 MiBは1,048,576バイト。AとBの入力X、Yと出力A、Bは互いに重ならない同じサイズの配列。入力は乱数シードを固定した32ビット整数。各処理は1 SM当たり1ブロック相当、1,024スレッド。L1を経由しないようにグローバルメモリ命令に .cg を指定した。
- 指定条件（reps=1）では、Xを読んで出力Aに書くカーネルが終わった後に、別のカーネルで同じX全体を再び読む。BはYに対して同じ処理を行う。再読み出しの削除を防ぐため、入力に1個だけ入れた特定値を数える。各条件で出力全要素と検出回数を事前に検査した。再読み出し命令も [SASS抜粋](../../results/copy_interference/loads.txt) で確認した。
- 追加条件（reps=32）では各スレッドが担当範囲を1カーネル内で32回コピーする。反復ごとに読み書きの両方を行う。反復間でグリッド全体の同期は行わない。最終読み出し専用カーネルを追加しないため、2条件には反復回数以外に書き込み回数とカーネル構成の違いもある。
- 逐次はAの終了イベントをBが待つ。同時は共通の開始イベントから独立に実行する。同時条件では先に投入する側を交互に変える。A、Bの単独時も同じGCとブロック数を使用した。全条件でGCを使うため、GCの有無による効果を測る実験ではない。

## 測定と検証

各サイズ・処理について、4モードをラウンドごとにシャッフルし、5ラウンドのウォームアップ後に51ラウンドを測った。各回の前に別領域128 MiBを初期化し、前の条件のキャッシュ状態の影響を抑えた。完全なキャッシュ消去は保証しない。GC作成・初期化・ホスト転送・検証は時間から除外した。CUDAイベントの最初の開始から最後の終了までを全体時間とした。逐次の場合はAからBへのイベント待ちの時間も含む。

短縮率は100 ×（1 − 同時の全体時間の中央値 ÷ 逐次の全体時間の中央値）。a_ratioは同時のA時間の中央値 ÷ A単独の時間の中央値。各指標の lo と hi は51組を対応付きで5,000回復元抽出した95%区間の両端。区間は同一実験内のばらつきに対応する。実行区間の重なりは2本のCUDAイベント区間の共通部分であり、全SMが同時に稼働した時間を表すものではない。

Nsight Computeのapp-rangeで別途各3回測った。L2読み出しヒット率は lts__t_sectors_op_read_lookup_hit.sum と同 miss の和に対する hit の割合。全アクセスの比率も l2_all_pct として別に保存した。読み出し率は最初の読み出しも含む区間全体で、再読み出しだけのヒット率は求めていない。DRAM読み出し量は dram__bytes_read.sum をMiBに換算した。開始をそろえる待機カーネルは通常150 µs、プロファイル時3 ms。カウンタ範囲にはこの待機も含む。GPU時間には含めない。プロファイラの全パスで逐次の重なりがゼロ、同時の重なりが正であることを検査した。

## 結果

| 各16 MiB | 逐次 → 同時の全体時間 | 短縮率と95%区間 | 読み出しL2ヒット率 | DRAM読み出し量 |
|---|---|---|---|---|
| コピー後に再読み出し | 138.53 → 105.82 µs | +23.61%（23.40〜23.83%） | 36.96 → 5.76% | 34.66 → 60.86 MiB |
| 32回コピー | 1,117.92 → 1,584.48 µs | −41.73%（−42.04〜−41.60%） | 84.23 → 0.48% | 97.51 → 1,020.40 MiB |

指定条件ではA単独72.32 µsに対し、同時実行中のAは103.17 µs。Aの時間は1.43倍になったが、2本の実行区間は中央値で100.90 µs重なり、全体は短縮した。全9サイズで各51回とも同時実行が速かった。

32回コピーでは12・14・16 MiBで逐次が速かった。16 MiBのAの時間比は2.80倍。論文の2.15倍と数値は一致しない。再利用を失ったときの反復ごとの再読み出しが積み重なった可能性がある。12 MiBでは合計48 MiBでも同時実行の全体時間が58.68%延びた。公称L2容量だけで判定できず、帯域競合やキャッシュの置換などの寄与は分離していない。

## 再現

リポジトリ直下から実行する。以下のコマンドは計測ファイルを更新する。保存済みデータから集計する場合は最後のPythonコマンドだけを実行する。

```bash
out=results/copy_interference
mkdir -p "$out"
nvcc -O3 -std=c++17 -arch=sm_90 experiments/copy_interference/copy.cu -lcuda -o /tmp/gc_copy_probe
cuobjdump -sass /tmp/gc_copy_probe | grep -E 'Function :|LDG|STG|RED\.' > "$out/loads.txt"
/tmp/gc_copy_probe time > "$out/timing.csv" 2> "$out/device.log"
ncu --replay-mode app-range --clock-control none --cache-control none --csv --page raw --print-units base \
  --metrics lts__t_sectors_op_read_lookup_hit.sum,lts__t_sectors_op_read_lookup_miss.sum,dram__bytes_read.sum,dram__bytes_write.sum,lts__t_sectors_lookup_hit.sum,lts__t_sectors_lookup_miss.sum \
  /tmp/gc_copy_probe profile > "$out/ncu.log" 2> "$out/profile.log"
python3 experiments/copy_interference/analyze.py
```
