# H100でのGCと静的配置の統合評価

[発表スライド・全74枚（PowerPoint）](../../../paper/gc_summary_slides.pptx) ／ [スライドPDF](../../../paper/gc_summary_slides.pdf) ／ [ブラウザで発表](../../../paper/gc_summary_slides.html)

[手法別のグラフと表・P54〜74](../../../paper/gc_method_cases.pdf) ／ [ブラウザ版の一覧](../../../paper/gc_summary_slides.html#54) ／ [追加実験の条件と再現手順](../method_cases/README.md)

[旧56 SM固定の統合報告・8ページ](../../../paper/gc_summary.pdf) ／ [ブラウザ版](../../../paper/gc_summary.html) ／ [画像版](../../../paper/gc_summary.png) ／ [全63条件のCSV](../../../results/gc_two_stage/summary/all63.csv) ／ [主実験](../README.md)

同一配置へのGC追加、同一GCでの配置変更、逐次実行からの時間短縮を別々に評価した。計測したのはGPU区間のみで、GC作成やデータ転送は含まない。主試験の proposed は依存辺優先に共有入力の判定を加えた方式。edge は依存辺だけを使う方式。今回の追加診断で投入順を変更した結果を主表に戻していない。通常実行と発表スライドには[修正版](../block_validation/README.md)を適用した。8ページの報告書とその集計は固定配分の記録として残した。

## 発表スライドの構成

| ページ | 役割 | 発表で伝える内容 |
|---|---|---|
| 1 | 表紙 | 研究題目と発表者を示す。 |
| 2 | [目次](../../../paper/gc_summary_slides.pdf#page=2) | 背景、関連研究、提案手法、評価、まとめの各章に移動できる。 |
| 3 | 背景 | GPU処理のメモリ待ちと共有L2に着目する。 |
| 4 | 関連研究 | Elvingerらの実験、共有L2の競合と高速化の関係、1本の時間比を示す。 |
| 5 | 目的・研究課題 | 依存タスク全体の時間を短縮するため、SM配分とタスク配分を検討する。 |
| 6 | 課題1の目的 | SM配分で並列性と共有L2の競合を考慮する理由を示す。 |
| 7 | [課題1の既存手法](../../../paper/gc_summary_slides.pdf#page=7) | STM、Themis、SPSRR、PD-Flowが何を基準に資源配分や実行方法を決めるかを比較する。 |
| 8〜10 | [課題1の基礎実験](../../../paper/gc_sm_experiments.pdf) | [行列加算の追加実験](../matrix_add/README.md)でL2のミスと並列性を調べ、448ブロックの上限を超えるときの開始時刻を示す。 |
| 11 | 提案手法・SM配分 | ブロック数と同時常駐上限からSM数を決める規則を説明する。 |
| 12〜13 | 提案手法・タスク配分 | 依存関係と重要度を用いたストリーム割当てをNCC画像照合の例で示す。 |
| 14 | 評価・SM配分 | web-BerkStanのリンク集計とOPUS-MTの出力採点で4方式を比較する。 |
| 15〜17 | 課題1の補足実験 | [コピーの追試](../frontier/README.md)とブロックの開始時刻から、L2競合と並列性の両方を検討する。 |
| 18 | 配分の計算例 | P14の2例で、全段の推定回数が減るリンク集計には64 SM、同点の出力採点には56 SMを選ぶ過程を示す。 |
| 19〜20 | 4方式の比較 | [全63条件](../../../results/gc_two_stage/frontier/comparison.csv)で逐次、HLFNET、固定56 SM、提案配分を比較する。 |
| 21〜23 | 実測最速との差 | NCCの14配分、全63条件の最短時間との差、固定配分からの追加短縮を示す。 |
| 24〜27 | 総合評価の別試験 | [P25の7例](../../../paper/gc_application_times.png)と[全63条件](../../../results/gc_two_stage/adopted/scheduler_pairs.csv)で、HLFNET単体とタスク配分・SM配分を組み合わせた提案を比べる。 |
| 28〜31 | 提案したタスク配分へのGC追加 | NCC画像照合、Webと工学系7件、時間が延びた4件、メモリ指標と時間の関係を示す。 |
| 32〜33 | 課題2の結果・考察 | 各入力で同じSM数を使う。HLFNET比で2件短縮、57件同一計画、4件延長。主試験で0.37%短縮、8方式の追加比較で0.39%短縮。 |
| 34〜35 | 総合考察とまとめ | NCC画像照合の逐次比1.461倍（HLFNET＋GC）と1.498倍（提案配置＋GC）を示し、GCと配置の効果を区別する。 |
| 36〜41 | 付録・先行研究 | 実験構成、DAG、容量比較、追い出しの例、時間比を確認する。 |
| 42 | 付録・再現実験の処理順 | AとBが各32回コピーする処理を逐次実行と同時実行のDAGで示す。 |
| 43 | 付録・各114ブロックの実行時間 | AとBを各114ブロックにそろえ、逐次・GCなし、同時・GCなし、同時・GCあり（56 / 58 SM）の完了時間を9サイズで比較する。 |
| 44 | 付録・同時実行が遅くなった要因 | P43と同じ3条件・9サイズで[L2読み出しヒット率とDRAM読み出し量](../../copy_interference/README.md)を比較する。 |
| 45〜46 | 付録・ブロックの開始待ち | 16 MiBでL2ヒット率が上がっても全体が遅れる理由を示し、各114から各112ブロックに変更した場合の時間を比較する。 |
| 47〜48 | 付録・各112ブロックの3条件 | [逐次・GCなし、同時・GCなし、同時・GCあり](../../../results/copy_interference/grid112/summary.csv)を別途再測定した。P47はP43と同じ目盛りの時間比較、P48はP44と同じ形式のL2・DRAM比較。 |
| 49〜50 | 付録・再現実験の対照条件 | P49はGC固定でA単独と同時を比べた別試験。P50は[6条件の計測](../../../results/copy_interference/baseline/summary.csv)で、同時実行のまま各114ブロックにそろえてGCの効果を確認する。 |
| 51〜53 | 付録・最後の2ブロックとL2の再利用 | [診断実験](../../../results/copy_interference/reuse/summary.csv)で最後の2個だけ入力アドレスを変え、各16 MiBのDRAM読み出し量と全9サイズのヒット率を比較する。 |
| 54 | 追加試験の一覧 | P25と同じ7例を使い、手法ごとにGCを追加したときの変化を示す。 |
| 55〜62 | 親ストリーム継承・Nimble式・SCFNET・段数＋件数 | 各方式に逐次比のグラフ1枚とL2・DRAM・GPU時間の表1枚。 |
| 63〜68 | HLFNET・HEFT・PEFT、CPOP、ラウンドロビン | 単位コストで同じ計画となる先頭3方式は図表を共用する。 |
| 69〜74 | HLFNET＋共有判定・依存辺優先のみ・提案配置 | 同じ7例に対する対照2方式と提案配置のGC追加効果を示す。 |

[P6〜23の抜粋](../../../paper/gc_sm_frontier.pdf)は[行列加算の追加実験14条件](../matrix_add/README.md)と[独立した全14配分の計測](../frontier/README.md)に基づく。P17のブロック診断は付録と同じ保存済みデータを使った。

P24以降の[再集計用スクリプト](revised.py)は[配分を固定した後の再測定](../../../results/gc_two_stage/block_validation/repeat/timing_check.csv)の時間（各51回の中央値）と[初回の別計測](../../../results/gc_two_stage/block_validation/comparison.csv)のL2ヒット率・DRAM読み出し量（各3回の中央値）を同じ入力・配置・SM数で照合する。GCの作成・破棄や転送は含まない。未知の入力についての検証ではない。

P25の倍率は逐次時間を各方式の時間で割る。3系列は逐次、HLFNET単体、提案配置＋GC。HLFNETにGCを加えて3指標が改善した42件から、逐次より速い28件を抽出した。旧版と同じ7例が条件を満たした。[cases.csv](../../../results/gc_two_stage/adopted/cases.csv) の eligible は該当28件、shown_on_p9 は掲載7件を示す。NCCは合成画像、GPT-2とCTranslate2はモデルの出力処理だけを測定した。

[全体集計](../../../results/gc_two_stage/adopted/summary.csv)のGCなし比はHLFNETで8.39%、提案配置で8.43%短縮。時間比と読出量比は幾何平均、L2差は算術平均。P28〜31は各入力で選んだ提案SM配分を使用し、同じ提案配置のGCなしを基準とする。P32は[追加比較](../../../results/gc_two_stage/adopted/comparison.csv)、P33〜35は[主試験](../../../results/gc_two_stage/adopted/placement.csv)の値を用いる。P34は51回の対応を保って5,000回復元抽出し、配置による短縮幅の差の95%信頼区間を求める。

スライド3の背景はNVIDIAの[Green Contextの解説](https://developer.nvidia.com/blog/control-how-your-gpu-shares-work-with-green-contexts/)と[Nsight Compute Profiling Guide](https://docs.nvidia.com/nsight-compute/ProfilingGuide/index.html)を参照。GCによってL2ヒット率が高まるかどうかは本研究で検証する仮説である。

スライド4とスライド36〜41は [Elvingerら「Understanding GPU Resource Interference One Level Deeper」ACM SoCC 2025、§4.3・図3](https://anakli.inf.ethz.ch/papers/gpu_interference_socc25.pdf#page=4) に基づく。先行研究ではH100のSMをGCで64基と68基に分けてコピー処理を実行した。入力16 MBと同じ大きさの出力を合わせると、1本で32 MB、2本で64 MBとなり、共有L2の50 MBを超える。図の14 MBは容量との差を示す。実際に追い出されたデータ量は不明で、スライド40は置き換えの一例を示す概念図である。実行時間比の最大値2.15倍は、対象の1本を同じ入力で単独実行した場合との比較。図3のL2ヒット率は単独時のみで、同時実行による低下幅や待ち時間の寄与率は求められない。本研究のH100 PCIe（114 SM）で測った全タスクの完了時間とは分けて扱う。

[スライド42〜53](../../../paper/gc_summary_slides.pdf#page=42)は、本研究のH100 PCIe上の再現実験を扱う。主試験の63条件には含めない。再現実験のL2ヒット率は読み出しセクタに限定し、主試験は全セクタを対象とする。

以下のページ番号は8ページの統合報告書を参照。

## 2つの研究課題の読み方

1. **GCで高速化できるか（p.1）**　配置と投入順を固定してGCの有無を比較した。全63条件中59条件で短縮し、42条件でL2上昇・読み出し減少・時間短縮が同時に起きた。再帰ガウシアンの転置のように、同時に動けるブロックが減る代償もある。
2. **GCを使うときにどの配置が有効か（p.2）**　補助側を56 SMに固定した。HLFNET比で画像2件が短縮、57件は同一計画、対称行列4件は延長した。依存辺優先だけにすると2勝61同一で、共有量による投入順の変更は56 SMでは利点を示さなかった。

p.3では2つの課題の関係を[画像2条件の再集計](../../../results/gc_two_stage/summary/placement_by_gc.csv)で確認した。各条件について同じラウンドの4方式の測定値を組にし、HLFNETの中央値から提案の中央値を引いて配置変更による短縮時間を求めた。additional_us は56 SMでの短縮時間からGCなしでの短縮時間を引いた値。ラウンド単位で51組を5,000回復元抽出し、4方式の中央値を毎回求め直した。lo_us と hi_us は差の2.5、97.5パーセンタイル。L2の因果的な寄与を測る指標ではない。

## 再集計

このディレクトリから実行する。Python 3とNumPyを使用。報告書はtypst、pymupdf、Noto Sans CJK JPも使う。スライド生成にはpython-pptx、Pillow、fontconfigも必要。ブラウザ版は左右キーでページを変更でき、全画面表示に対応する。

```sh
(cd .. && sha256sum -c records.sha256 && python3 check.py && python3 check.py extra)
python3 diagnostics.py
python3 tables.py
python3 render.py
python3 slides.py
python3 check_slides.py
```

[結果ディレクトリ](../../../results/gc_two_stage/summary) の all63.csv は主試験の同じ配置のGCなしを base、56 SM共有を test とする。時間の単位はmsで、saving は短縮率、lo と hi は対応を保つ95%ブートストラップ区間、GC_95_direction は区間全体が正なら1、負なら−1、ゼロを含む場合は0。vs_serial_pct と vs_hlf56_pct は各基準から同じ提案＋GCへの短縮率。repeat_GC_saving は追加実験の値。百分率は正を改善とする。groups.csv は入力群別、comparisons.csv は配置別、adjacent.csv は保存計画内で親と子が同じストリーム内で連続した辺数。

[親実験の条件と先行手法](../README.md) ／ [SNAP](../../public_priority/README.md) ／ [SuiteSparse](../../public_priority/NUMERIC.md) ／ [画像前処理](../../../gc_l2_study/edge/README.md) ／ [GPT-2](../../../gc_l2_study/additional_apps/README.md) ／ [出力処理の別試験](../../../gc_l2_study/applications/static_pair/README.md) ／ [EmbeddingBag](../../gc_l2/README.md) ／ [再帰フィルタ](../gaussian/README.md) ／ [転置](../gaussian/transpose/README.md)

## 追加診断の実行

H100 PCIe、Nsight Systems 2025.5.2、主実験と同じ入力と実行ファイルを使用する。親実験の標準パスを想定。結果を上書きするので、保存済み測定の再集計だけなら上の手順を使う。

```sh
python3 trace.py
bash control.sh build
bash control.sh
python3 diagnostics.py extract
```

- trace.py は実行ファイルと入力のハッシュを fixed.sha256 と照合し、元のtimeモードを実行する。7入力の末尾51組のCUDA起動を correlationId と保存計画で照合した。timeline.csv は各組の最初のGPUカーネル開始からの相対時刻（ns）。API呼出は先行するため負の値もある。trace_summary_us.csv は各51組の平均（µs）。プロファイラ付きの平均は非計測時の中央値と別に扱う。last3 はタスク3が最後に完了した割合。
- CT2のタスク0、1は通常側224行、補助側32行のLogSoftmax、2、3は対応する採点。GPT-2版7は255行と1行。疎行列のID 0、1、2、3はB、A、C、D。2つの入力枝の積と後続の積を計算し、Dが結果を合成する。HLFNETと提案の差は先頭2タスクの投入順で、配置は同じ。GPUの開始差だけから内部の待ち理由やメモリ待ち時間までは求められない。
- control.inc は元のCTranslate2タスク生成とCUDA実行部を共用。通常側224行と補助側32行を固定し、先頭の2タスクの投入順だけを変えた。large は224行先行、small は32行先行。末尾の0はGCなし、56はGCあり。条件ごとに全出力を参照と照合し、12個の乱数種で順序を変えた。各プロセスで準備15組、測定151組。各ファイルは job,method,trial,ms の列順。order_control.csv の delta_us はプロセスごとの test − base の中央値で、負が短縮。両列の中央値の差とは必ずしも一致しない。
- 表の自動集計と異なり、分析文と図の数値は保存時点の結果に対応する。新しく測定する場合は report.typ の数値も照合する。
