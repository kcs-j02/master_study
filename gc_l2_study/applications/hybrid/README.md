# 通常のstream 0と補助Green Contextを併用する

[採用方式と再検証](../sm_select/README.md) ／ [56 SM共有の予備検証](../shared_gc/README.md)

[個別GCと122条件の測定結果](../dag_share/README.md)

[新しい配分規則と全112条件の実測](../cache_wave/README.md)

[1配分の決定・GCの再利用と実測結果](../paired/README.md)

現在の hybrid-run と hybrid-plan は[行数と最大常駐ブロック数による配分](../wave_validation/README.md)を使う。以下の測定記録と専用の比較モードは早期解放を検証した旧方式のもの。旧方式の事前配分は hybrid-legacy-plan で確認できる。

[旧版の生成元](report.py) ／ [事前計画](fixed.csv) ／ [条件別集計](summary.csv) ／ [全配分のL2・DRAM・時間](allocations.csv) ／ [両側GCの全配分比較](../sm_sweep/README.md)

## 実装と解放の条件

[補助ストリームの管理](streams.cuh) ／ [静的計画と実行](bench.cuh) ／ [対象アプリとデータ](../README.md)

- stream 0はプライマリコンテキスト上で明示的に作った非ブロッキングストリーム。最初からH100 PCIeの114 SMを使用できる。CUDAの暗黙のデフォルトストリームは使わない。
- stream 1以降は個別のGCを使う。補助群同士は重ならず、通常ストリームの利用範囲と重なる。最大5本。以前の静的計画で各鎖を同じストリームに置き、主側のSM制限だけ外す。測定結果は計画選択に渡さない。
- 全タスクを事前に確定し、各レーンの最終タスクの直後に完了イベントを記録する。投入終了後にホストから全補助イベントをポーリングし、終了した順に対応ストリームを破棄してからGCを破棄する。一時的に待ち行列が空になっても、将来の仕事が残る間は解放しない。全GPU同期を解放の条件にしない。
- 通常ストリームのSM上限は固定。実際に空いたSMへ後続ブロックを配置するのはGPUであり、特定のSMの使用や即時の再配置を保証しない。GC破棄とSMの再利用を区別した。公式資料は[NVIDIAのGreen Contextsガイド](https://docs.nvidia.com/cuda/cuda-programming-guide/04-special-topics/green-contexts.html)と[ドライバAPI](https://docs.nvidia.com/cuda/cuda-driver-api/group__CUDA__GREEN__CONTEXTS.html)を参照。

## 実機での確認

[3状態の診断](probe.cu) と [実測値](sm_reuse.csv) ／ [実行中の再利用診断](live.cu) と [実測値](live.csv)

独立の診断では補助側を1本16 SMまたは4本8＋16＋24＋8 SMとした。各SMに上限の2ブロックを常駐させ、各ブロックのSM番号を読んだ。1本の長い主カーネルに対して補助終了前・終了後に観測したSM数はそれぞれ98→114、58→114。各12回で同じ変化だった。補助側のSM番号は全て終了後の主側で観測された。補助GCを主の終了まで保持してもこの変化は同じ。早期解放は主の処理中に各回1件または4件成功した。

アプリケーションの主比較は192＋64行。前回の全7設定と、CTranslate2（CT2）3モデルの残り各7分割を検証。入力は前報と同一の256行で、GPU区間は確率変換と採点。2ストリームの22条件で、標準の8 SM単位で明示指定できた13通り、残余群13通り、全114 SMのGCを含む計27通りを各々測った。D・Eは補助側が複数のため事前配分に限定した。各条件ともGCなしと事前配分の破棄を主の終了まで遅らせた対照を含む。事前配分以外の破棄時点の比較は行っていない。

CT2の3モデルで192＋64行を処理したところ、事前配分16 SMの時間は27通り中25位。3モデルとも101回中101回、補助側の処理が主より遅く終了した。全8分割のうちC・D・Eでは通常のみよりGPU時間が短くなった。Eの101回すべてで少なくとも1件は主の処理中に解放できた。CT2の24条件すべてで事前配分を使うと、補助資源の作成と破棄を含むホスト計測はGCなしより長くなった。

## データの読み方

- 入力形状ごとの計画は fixed.csv に保存した。7設定×8分割の56件を事前計算し、このうち28件を実測した。候補は補助SM数の違い。SMの物理番号、タスクの並べ替え、8 SMより細かな分割設定は探索していない。
- [allocations.csv](allocations.csv) の workers は補助ストリーム番号順。off は全て通常。as_done は各レーンの完了時、end は主が終了してから補助イベントの照会を開始する。selected は事前案。GPU時間 ms は各試行で主と全補助の完了イベントの最も遅い時刻を取り、開始イベントとの差を測る。全出力と損失の一致を各設定で検証した。
- all_workers_first は全補助が主より早く完了した試行数。released_before_main_done は少なくとも1本の補助を破棄した直後の主イベントが未完了だった試行数。create_us は補助資源の作成、run_release_us は投入から後処理まで、total_us は両方を含むホスト計測。それぞれの中央値を記録した。主ストリーム・イベントは再利用し、入力転送やモデル処理、計画探索は含めない。
- 時間は各条件で順をシャッフルし、10回準備後の101回の中央値。カウンタは別実行のNsight Computeで4回準備後の3回の中央値。GCなしと完了時解放のみ。L2は100 × ヒットセクタ数 / (ヒット＋ミスのセクタ数)。MBは10⁶バイト。順位はGCなし・破棄遅延を除き、中央値の丸め前の値で比較した。単独候補の順位は空欄。
- raw 内のヘッダなしCSVはgzip圧縮。時間は job, workers, early, trial, ms, main_ms, last_worker_ms, early_release_count, release_order, create_us, run_release_us, total_us、プロファイルは job, workers, repeat, hits, misses, read_bytes の順。

## 実行手順

このディレクトリで実行。前報の [取得・入力作成手順](../README.md) で指定した作業先を root とする。hybrid-run は計画を一つ選んで一度だけ実行し、プロファイラも探索用の試行も起動しない。hybrid-plan は計画の表示専用。

```bash
bash build.sh "$root"
"$root/hybrid" wh_b hybrid-plan "$root"
"$root/hybrid" wh_b hybrid-run "$root"
"$root/hybrid" wh_e hybrid-run "$root"
```

測定をやり直すには、記録を上書きしない新しい作業コピーで raw を空にした状態で実行する。2つの診断とベンチマークは順に実行する。保存済み計測だけで再集計する場合は最後の2コマンドを使う。PDFの生成にはPython版Typst 0.15.2とNoto Sans CJK JP、両側GCの集計結果が必要。本文は今回の測定結果に合わせて記述した。

```bash
bash run.sh "$root" plan
"$root/probe" > sm_reuse.csv
"$root/live" > live.csv
jobs=( {wh,tm,tl}_{a,b,c,d,e,f,g,h} {mt,mx,lm,qw}_b )
bash run.sh "$root" time "${jobs[@]}"
bash run.sh "$root" profile "${jobs[@]}"
python3 summarize.py
python3 report.py
```
