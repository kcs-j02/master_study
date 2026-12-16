# 公開モデルの出力処理でGreen Contextsの効果を検証する

**通常実行では[ブロック数を使う修正版](../../gc_l2_study/applications/shared_gc/revised.cuh)を使用する。** 補助側のGCを56 SMから64 SMに広げて推定回数が減る場合だけ64 SMを選ぶ。H100 PCIeでは63条件中53件が56 SM、10件が64 SMとなった。提案配置ではGCなし比でGPU時間が8.43%短縮し、L2ヒット率は平均4.06ポイント上昇した。56 SM固定比の追加短縮は0.79%。実行前の時間計測は使わない。

[修正版のスライド](../../paper/gc_summary_slides.pdf#page=11) ／ [全63条件の集計](../../results/gc_two_stage/adopted/summary.csv) ／ [実行方法と配置比較](../../experiments/gc_two_stage/README.md)

通常の `hybrid-plan` と `hybrid-run` ではストリームの担当を保ち、補助側でGCを1個共有する。固定比較は `hybrid-half-plan` と `hybrid-half-run`、以前の個別配分は `hybrid-wave-plan` と `hybrid-wave-run` で実行する。

[旧56 SM固定の統合報告書・全8ページ](../../paper/gc_summary.pdf) ／ [ブラウザ版](../../paper/gc_summary.html) ／ [63条件の比較表](../../results/gc_two_stage/summary/all63.csv) ／ [診断と再現手順](../../experiments/gc_two_stage/summary/README.md)

[再帰ガウシアンの時間内訳](../../paper/gc_gaussian.pdf) ／ [転置のSM別分析](../../paper/gc_transpose.pdf)
## 方式別の測定記録

[事前計測を使わない配分と検証結果](static_pair/README.md)

[同じSM総数での検証](wave_diagnosis/README.md)

[旧個別配分と全112条件の比較](wave_validation/README.md)

[全16方式の測定記録](pdf_comparison/README.md)

[固定配分の選別と再検証](sm_select/README.md) ／ [56 SM共有の予備検証](shared_gc/README.md)

[個別GCと122条件の測定結果](dag_share/README.md)

[個別配分と全112条件の実測](cache_wave/README.md)

[1配分の決定・GCの再利用と実測結果](paired/README.md)

[実装と計測結果](hybrid/README.md) ／ [両側GCの全配分比較](sm_sweep/README.md)

[追加報告書・10ページ](../../paper/gc_applications_report.pdf) ／ [GCあり・なし](effects.csv) ／ [方式別集計](aggregate.csv) ／ [全784計画](results.csv) ／ [L2・DRAMの生カウンタ](counters.csv) ／ [分割前との比較](controls.csv)

[前回のGPT-2実験](../methods/README.md)で使った[配置探索](../methods/policy.hpp)と[時間測定](../methods/bench.cuh)を使用した。H100 PCIeで7設定に各8通りの行分割を適用した。各モデルで同じ入力を分割し直しているため、56個の独立したデータセットとはみなせない。

## 何が分かったか

| モデル・GPU実装 | 記号 | L2上昇・DRAM読出減・時間短縮 | 同配置でGCなしに対する短縮率 | GC容量厳守法に対する短縮率 | 一括処理に対する短縮率（別実験） |
|---|---|---:|---:|---:|---:|
| 音声認識 Whisper / CTranslate2 | wh | 7/8 | 8.35% | 9.06% | 9.12% |
| 英独翻訳 OPUS-MT / CTranslate2 | tm | 7/8 | 8.59% | 9.41% | 11.96% |
| 文章評価 SmolLM2 / CTranslate2 | tl | 7/8 | 10.45% | 2.11% | 13.73% |
| OPUS-MT / Marian 標準512スレッド | mt | 0/8 | −23.80% | 21.70% | −48.83% |
| OPUS-MT / Marian 変更1,024スレッド | mx | 6/8 | 3.77% | 7.41% | 4.61% |
| SmolLM2 / llama.cpp | lm | 1/8 | 1.93% | 0.00% | −4.66% |
| Qwen2.5 / llama.cpp | qw | 0/8 | −55.85% | 34.02% | −58.68% |

1. **GCによるSM制限の効果**　CT2の24条件中21条件で、カウンタ3組ともL2ヒット率上昇とDRAM読み出し量減少が揃い、別計測の時間中央値も短くなった。L2が1ポイント以上上がり、読み出しと時間が各1%以上減った条件に限定すると19件。均等4分割は3モデルとも遅延した。カウンタは区間全体で、L2以外の寄与を分離していない。
2. **GCを使う手法間の差**　CT2の24条件では容量厳守法に16勝、6同一、2敗。ピーク評価と提案法は24件すべて同じ計画を選んだ。提案式の各回の評価が必要だとは示せない。Marian標準やQwenでは容量厳守法に勝ってもGCなしに負けた。
3. **適用範囲**　比較対象は公開モデルの参照文に対する出力採点。各アプリの配布バイナリや推論全体の性能は未測定。CT2の3例は同じカーネルを使う。行の分割と独立した鎖の構築は実験用。計画探索とGC生成を除くので、同じ形状で再利用できる場合のGPU時間として読む。

## 入力と実装の出典

[取得先とリビジョン](retrieve.py) ／ [上流35ファイルのSHA-256](sources.sha256) ／ [入力生成](prepare.py) ／ [生成したデータの形状・平均損失・SHA-256](inputs.log)

- [Whisper tiny.en](https://huggingface.co/openai/whisper-tiny.en) に [LibriSpeech小規模版](https://huggingface.co/datasets/hf-internal-testing/librispeech_asr_dummy) のclean validation先頭9件を与えた。参照文は小文字化し先頭に空白を加え、開始記号などを除いて文末記号まで採点した。
- [OPUS-MT en-de](https://huggingface.co/Helsinki-NLP/opus-mt-en-de) に [Multi30K](https://github.com/multi30k/dataset) のtest_2016_flickr先頭15対を与え、英語からドイツ語への参照訳を採点した。
- [SmolLM2-135M](https://huggingface.co/HuggingFaceTB/SmolLM2-135M) と [Qwen2.5-0.5B](https://huggingface.co/Qwen/Qwen2.5-0.5B) には [WikiText-2 raw](https://huggingface.co/datasets/Salesforce/wikitext) testの先頭100行を空行でつなぎ、モデルごとの先頭257トークンを使った。先頭256位置からそれぞれ次のトークンを予測する。
- TransformersをCPUで実行し、正解系列を与えて得た各モデル256行のFP32スコアを保存した。公開入力から再生成してバイト単位で一致を確認した。QwenではTransformersがSDPAのスライディングウィンドウ対応について警告する。固定版設定は use_sliding_window=false であり、入力長も設定ウィンドウ32,768より短い。
- [CTranslate2](https://github.com/OpenNMT/CTranslate2/blob/b3c82e9855f491bbe26ed04cbca8facf4609dfc3/src/ops/softmax_gpu.cu) の cunn_SoftMaxForward と [Marian](https://github.com/marian-nmt/marian-dev/blob/c9f287db75b4ed27979717ff0cf543000e2e5b2e/src/tensors/gpu/tensor_operators.cu) の gLogSoftmax は対数確率を返す。[llama.cpp](https://github.com/ggml-org/llama.cpp/blob/8ea3a8cca4b68d767486c86d16d291d6884ffcd3/ggml/src/ggml-cuda/softmax.cu) の soft_max_f32 は確率を返す。GPUの関数本体を[該当行から抽出](extract.py)し、[起動側と型定義、正解IDの負の対数確率を求める後続処理](app.cu)を追加した。GGMLは小行数でも協調起動に切り替えず、常に1行1ブロックで実行した。
- 行分割は a=128/128、b=192/64、c=128/64/64、d=112/64/48/32、e=96/64/48/32/16、f=64/64/64/64、g=224/32、h=160/96。全計画で分割前の同一関数と全出力・全損失の数値一致を確認した。CPU倍精度の各損失との最大絶対誤差は1.48×10⁻⁶未満だった。

## 測定と集計

提案法と比較法の定義・論文は[前回の手法説明](../methods/README.md)に記載した。事前の所要時間測定を使わず、各行の入出力を語彙数×8バイトとして、ストリーム所属とSM数を同時に選ぶ。H100 PCIeの114 SM、明示指定は8 SM単位、残余はドライバが返した値を照合した。実行に使うストリームは最大5本。

- 主実験は14方式の順序を毎回シャッフルし、ウォームアップ10回後に各101回、CUDAイベントで全ストリームの完了まで測定した。中央値の比を条件ごとに求め、短縮率を 100 × (1 − 時間比の幾何平均) とした。同一計画は時間比1とした。winsは同じラウンドで提案法のほうが速い回数。生データは[計測アーカイブ](measurements.zip)に格納した。
- Nsight Computeは時間と別にapp-range、クロックとキャッシュの強制制御なしで計測した。範囲全体のヒット率は100 × hits / (hits + misses)、読み出しMBはread_bytes / 10⁶。各指標は3回の中央値。GCなしと提案法は全条件、LPTと容量厳守法はwh・tm・tl・mxの全分割で取得した。空欄は未測定。複数区間を同時に記録したCSVは開始順とIDを照合し、1区間ずつ保存した。
- [一括処理との追加比較](control.cuh)では分割前の256行を2カーネルで処理し、同じラウンド内で同配置のGCなし・提案法も再測定した。[生の時間](control_times.csv)は主実験と別に集計した。

## 再現方法

このディレクトリで実行する。既存の計測記録の再集計はPython標準ライブラリで可能。PDFにはTypstのPythonバインディング0.15.2とNoto Sans CJK JPを使用した。

```bash
python3 summary.py
python3 controls.py
python3 build_report.py
```

新たに測る場合は空の作業先を使う。CUDA 13.1、Nsight Compute 2025.4.1とGPUカウンタ権限、curl、Pythonが必要。モデルとデータはリポジトリ外に取得する。

```bash
src=$PWD
work=$(mktemp -d)
root="$work/input"
python3 -m pip install --target "$work/site" -r requirements.txt
python3 retrieve.py "$root"
PYTHONPATH="$work/site" python3 prepare.py "$root" mt wh lm qw > "$work/inputs.log"
diff inputs.log "$work/inputs.log"
bash build.sh "$root"
cd "$work"
bash "$src/run.sh" "$root" {wh,mt,lm,qw,tm,tl,mx}_{a,b,c,d,e,f,g,h}
bash "$src/profile.sh" "$root"
python3 "$src/batch.py" "$root"
python3 "$src/pack.py"
bash "$src/control.sh" "$root" > control_times.csv
python3 "$src/controls.py"
```

新規計測は作業先に保存される。入力のハッシュに差が出た場合はCPU環境や依存パッケージを確認し、同一入力の比較から区別する。PDFは今回の測定結果の解説用で、別の測定結果の文章までは自動更新しない。
