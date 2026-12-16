# 既存のタスク配置に対する提案SM配分の効果

[追加図表のみのPDF](../../../paper/gc_method_cases.pdf) ／ [全74枚のP54](../../../paper/gc_summary_slides.pdf#page=54) ／ [手法別集計](../../../results/gc_two_stage/adopted/method_cases/summary.csv) ／ [全84組の測定値](../../../results/gc_two_stage/adopted/method_cases/pairs.csv)

## 評価の範囲

P25で選んだ7例をそのまま使用した。web-BerkStan、tmt_sym、NCC画像照合、GPT-2 124M（128 / 64 / 64行）、CTranslate2のWhisper tiny.en、OPUS-MT en-de、SmolLM2-135M（各152 / 72 / 32行）を同じ順で示す。元の選定はHLFNETでの改善を条件としたため、この7例から全63条件の勝率や全般的な優劣は推定できない。

各配置でタスクの担当と投入順を保ち、GCなしから[提案SM配分](../../../gc_l2_study/applications/shared_gc/revised.cuh)に変更した効果を求める。入力ごとに各配置の起動ブロック数と常駐上限から実行前に決定した。通常側は114 SM、補助側は最大4ストリームで1個のGCを共有する。全方式で先頭3例が64 SM、後ろ4例が56 SMを選んだ。P32で評価した8方式に、HEFT・PEFT・CPOPの単位コスト版とラウンドロビンを加えた。

- [親ストリーム継承・SCFNET・段数＋件数・HLFNET・共有判定・依存辺優先・提案配置](../policy.hpp)と[Nimble式](../nimble.hpp)はP32と全入力で投入順と担当を照合した。Nimble式は割当て部分を再実装したもの。
- [HEFT・PEFT・CPOPのプロジェクト実装](../../scheduler_comparison/scheduler_algorithms.hpp)は、各タスクの時間を全ストリームで1単位、通信コストを0とした。スケジューラが選んだ順序を記録して投入する。過去の実行時間モデルやSM配分の全探索は使わない。この設定でHEFTの上向きランクは終端までの段数、PEFTの後続コストはその段数から1を引いた値になる。両者ともストリーム間のタスクコスト差がなく、7例すべてでHLFNETと計画が一致した。同一計画は同じ図表にまとめた。この結果を異種資源や実行時間モデルを使う場合に一般化できない。
- ラウンドロビンは依存順のタスクIDをストリーム本数で割った余りで割り当てる。依存辺の同期方法は各方式に共通。

## 測定と指標

本編とは独立したH100 PCIeでの追加試験。入力のハッシュを照合し、[計画](../../../results/gc_two_stage/adopted/method_cases/plans.csv)を保存した。12方式 × 7例 × GC有無に逐次7例を加えた175計画を、入力、担当、投入順、SM数が一致するものごとにまとめた。57通りの出力を参照版と照合し、5回の準備後、順序を変えながら各51回測定した。GPU時間は全ストリーム完了までのCUDAイベント時間の中央値。GCの作成・破棄、ホスト転送と配分計算は除外した。逐次以外の50通りでNsight Computeのapp-rangeを各3回実行した。

- Speedupは同じ追加試験の逐次実行時間を各方式の時間で割った倍率。GPU時間の短縮率とDRAM読出削減率は各手法のGCなしが基準。負値は増加。集計は1から各条件の比の幾何平均を引いた百分率。
- L2ヒット率はヒットセクタ数をヒットとミスの合計で割った百分率。DRAMは読み出しバイト数を100万で割ったMB。どちらも3回の中央値を使う。L2差はポイント差の算術平均。3指標改善はL2上昇、読出量減少、時間短縮が同時に起きた件数。
- P54の時間短縮率は各手法へのGC追加効果を表す。手法間の実行時間を比べるには各表のGPU時間を見る。P25〜26と同じ入力でも実行回が異なる。今回のOPUS-MTではDRAM読出量が0.04%増えたため3指標改善には含めていない。

## 再現

[入力の準備](../README.md)を済ませ、このディレクトリで実行する。既存の測定ログを維持するため、実機での再測定は別ディレクトリで行う。

```bash
bin=$(mktemp -d)
out=$(mktemp -d)
python3 build.py "$bin"
python3 measure.py "$bin" "$out"
python3 summarize.py "$out"
```

保存した測定値を再集計する場合は `python3 summarize.py` を使用する。図表とPDFの再生成は[スライドの手順](../summary/README.md)を参照。
