# GCで実行時間が短くなった処理と入力の一覧

[PDF](../../paper/gc_cases.pdf) ／ [出典付きCSV](gc_cases.csv) ／ [再集計スクリプト](build.py)

保存済みのH100実験から、同じタスク配置・投入順でGCなしよりGPU時間が短くなった処理を入力別に整理した。代表条件と小差の例を含む。各行は実験条件で、アプリケーションの数を表さない。繰り返し測定や全配分の列挙は各出典を参照。新しい実機測定は行っていない。

時間短縮率は 100 ×（1 − GCあり時間 ÷ GCなし時間）。L2はヒット率、DRAMは読み出し削減率。空欄はこの比較での値がないもの。GCの作成・破棄を含む高速化や統計的有意性、L2単独の因果を意味しない。

## 公開グラフ・疎行列

|対象|条件|GCなし ms|GCあり ms|短縮|L2率の変化（%）|DRAM減|出典|
|---|---|---:|---:|---:|---:|---:|---|
|web-Google|重要度順・補助48 SM|3.7472|3.5150|6.20%|89.54 → 91.64|26.17%|[CSV](../../results/web_priority/summary.csv)|
|web-BerkStan|重要度順・補助48 SM|3.2011|3.0071|6.06%|76.78 → 81.19|28.26%|[CSV](../../results/web_priority/summary.csv)|
|atmosmodd（大気）|重要度順・補助48 SM|6.9234|6.6073|4.57%|81.15 → 85.48|30.52%|[CSV](../../results/numeric_priority/general/summary.csv)|
|thermal2（熱伝導）|重要度順・補助48 SM|6.2757|5.9327|5.47%|79.86 → 84.18|28.54%|[CSV](../../results/numeric_priority/summary.csv)|
|tmt_sym（電磁場）|重要度順・補助48 SM|3.9476|3.7738|4.40%|78.97 → 83.93|31.03%|[CSV](../../results/numeric_priority/summary.csv)|
|G3_circuit（回路）|重要度順・補助48 SM|8.4408|8.0585|4.53%|82.52 → 86.34|28.74%|[CSV](../../results/numeric_priority/summary.csv)|
|parabolic_fem（移流拡散反応）|重要度順・補助48 SM|2.7034|2.5893|4.22%|82.59 → 86.71|29.99%|[CSV](../../results/numeric_priority/summary.csv)|

以前の「GCが効いた7件」に該当する。同じ4タスクの投入順・配置を固定した比較。Webはリンクの集計、疎行列は最小二乗勾配の計算で、公開入力にCUBとThrustを適用した。全7件でL2上昇・DRAM読出減・時間短縮がそろった。疎行列では残差を先に作り行列積を2回に減らす別実装がさらに速い。

## 公開モデルの出力処理

|対象|条件|GCなし ms|GCあり ms|短縮|L2率の変化（%）|DRAM減|出典|
|---|---|---:|---:|---:|---:|---:|---|
|Whisper tiny.en / CT2|56 SM共有・15/16短縮|0.1411|0.1309|7.23%|55.73 → 59.29|3.99%|[CSV](../../gc_l2_study/applications/static_pair/aggregate.csv)|
|OPUS-MT / CT2|56 SM共有・16/16短縮|0.1684|0.1543|8.36%|58.06 → 59.85|4.41%|[CSV](../../gc_l2_study/applications/static_pair/aggregate.csv)|
|SmolLM2 / CT2|56 SM共有・15/16短縮|0.1315|0.1213|7.80%|54.31 → 56.96|0.79%|[CSV](../../gc_l2_study/applications/static_pair/aggregate.csv)|
|OPUS-MT / Marian 1024|56 SM共有・13/16短縮|0.2523|0.2447|3.01%|61.84 → 65.74|11.74%|[CSV](../../gc_l2_study/applications/static_pair/aggregate.csv)|
|GPT-2 / llm.c 版4|192＋64行・58/56 SM|0.2302|0.2064|10.32%|48.83 → 70.11|49.16%|[CSV](../../gc_l2_study/additional_apps/comparison.csv)|
|GPT-2 / llm.c 版7|255＋1行・58/56 SM|0.1823|0.1621|11.06%|48.75 → 68.07|46.87%|[CSV](../../gc_l2_study/additional_apps/comparison.csv)|
|GPT-2 / llm.c 版4|128/64/64行・82/32 SM|0.2185|0.1921|12.08%|72.57 → 77.30|28.17%|[CSV](../../gc_l2_study/methods/gc_effect.csv)|
|GPT-2 / llm.c 版4|255/1行・64/50 SM|0.2525|0.1980|21.59%|46.62 → 71.13|54.53%|[CSV](../../gc_l2_study/methods/gc_effect.csv)|

CT2はCTranslate2。入力はWhisperがLibriSpeech小規模版、OPUS-MTがMulti30K、SmolLM2がWikiText-2。各入力256行の16分割の集計で、時間・読出量は幾何平均、L2は算術平均。CT2は48条件中46件で時間短縮、32件で3指標が同時に改善。全列が2段なので、重要度で担当を変える効果は判別できない。GPT-2はllm.cの公開検証データを分割した個別例。いずれも測定範囲は確率変換と採点で、モデル全体は未測定。

## 公開画像処理

|対象|条件|GCなし ms|GCあり ms|短縮|L2率の変化（%）|DRAM減|出典|
|---|---|---:|---:|---:|---:|---:|---|
|boxFilter / Kodak|24枚・5列|1.9331|1.9316|0.08%|90.19 → 90.62|0.02%|[CSV](../../gc_l2_study/additional_apps/comparison.csv)|
|boxFilter / teapot1024|付属画像・5列|3.9236|3.9036|0.51%|86.53 → 86.79|0.72%|[CSV](../../gc_l2_study/additional_apps/comparison.csv)|
|recursiveGaussian / Kodak|24枚・5列|8.7251|8.5750|1.72%|87.53 → 89.23|0.90%|[CSV](../../gc_l2_study/joint/summary.csv)|

NVIDIA CUDA Samplesのカーネルを使用。5列の配分は24/24/24/24/18 SM。recursiveGaussianは101組中100組で短縮。boxFilterは小差で、Kodakでは101組中61組。

## 合成入力

|対象|条件|GCなし ms|GCあり ms|短縮|L2率の変化（%）|DRAM減|出典|
|---|---|---:|---:|---:|---:|---:|---|
|正規化相互相関（NCC）|16,384画素・56/58 SM|1.2246|0.8621|29.60%|11.35 → 71.73|77.20%|[CSV](../../gc_l2_study/summary.csv)|
|前処理＋NCC|1,024枚・58/56 SM|0.9137|0.7311|19.98%|26.48 → 70.65|68.27%|[CSV](../../gc_l2_study/edge/summary.csv)|
|EmbeddingBag 2表|512ブロック・32 SM|1.2616|0.8372|33.64%|44.57 → 63.67|43.79%|[CSV](../../results/gc_l2/confirm/summary.csv)|
|EmbeddingBag 2表|長い履歴・32 SM|1.1517|0.7933|31.12%|—|—|[CSV](../../results/gc_l2/confirm/summary.csv)|
|EmbeddingBag 2表|8,192ブロック・64 SM|0.7227|0.6969|3.57%|71.01 → 71.65|3.14%|[CSV](../../results/gc_l2/confirm/summary.csv)|
|並列ぼかし2本|同じ入力・NCU区間|83.6749|54.3213|35.08%|72.55 → 85.79|66.60%|[CSV](../../results/scheduler_comparison_blur_profiler/independence/paired.csv)|
|並列ぼかし2本|独立入力・NCU区間|77.8742|54.7869|29.65%|75.64 → 85.78|56.07%|[CSV](../../results/scheduler_comparison_blur_profiler/independence/paired.csv)|

NCCは正規化相互相関によるテンプレート照合。単体は2,048枚、前処理付きは1,024枚で、いずれも128×128画素。EmbeddingBagは推薦用埋め込みの集約で、512ブロックから8,192ブロックに増やし32 SMのままにすると11.67%延長した。ぼかしはNsight Computeの計測区間で、画像処理全体とは別集計。

## 条件依存

|対象|条件|GCなし ms|GCあり ms|短縮|L2率の変化（%）|DRAM減|出典|
|---|---|---:|---:|---:|---:|---:|---|
|Image Processing|旧配置・通常＋40/32 SM|409.6729|395.5502|3.45%|—|—|[CSV](../../results/scheduler_comparison_image_gc/paired_summary.csv)|
|HITS|標準規模・既存配置＋均等|288.7959|286.4746|0.80%|—|—|[CSV](../../results/benchmark_evaluation/latest-all/all_results.csv)|
|HSOpticalFlow|探索時・90/8/8/8 SM|34.6075|33.8121|2.30%|—|—|[CSV](../../gc_l2_study/joint/effects.csv)|
|SmolLM2 / GGML|96/64/48/32/16行・64/50 SM|0.1677|0.1376|17.97%|54.39 → 54.00|0.03%|[CSV](../../gc_l2_study/applications/effects.csv)|
|SmolLM2 / GGML|64/64/64/64行・82/32 SM|0.1335|0.1327|0.62%|53.30 → 53.40|0.06%|[CSV](../../gc_l2_study/applications/effects.csv)|
|OPUS-MT / Marian 512|2列上限・分割E・16 SM|0.4531|0.4500|0.68%|67.12 → 72.00|22.00%|[CSV](../../gc_l2_study/applications/paired/pairs.csv)|
|web-Stanford|B先・補助48 SM|1.0582|1.0501|0.77%|—|—|[CSV](../../results/sharing_priority/summary.csv)|
|ASIC_680k（回路）|HLFNET・補助48 SM|3.4019|3.4013|0.02%|—|—|[CSV](../../results/sharing_priority/summary.csv)|
|DIV2K 局所分散|ID順・補助48 SM|25.0394|25.0195|0.08%|—|—|[CSV](../../results/sharing_priority/summary.csv)|

個別の配置・入力で短縮した例。最新の56 SM共有では画像処理が3.15%、HSOpticalFlowが9.41%、SmolLM2のGGML版が23.56%、Marian 512が3.71%延びた。HSOpticalFlowの4列は探索した候補で、1列がより速かった。HITSの大規模版では改善しなかった。末尾のWeb・回路・画像3件は別の投入順での微差で、重要度順の主比較では遅くなった。

## 旧実験・探索

|対象|条件|GCなし ms|GCあり ms|短縮|L2率の変化（%）|DRAM減|出典|
|---|---|---:|---:|---:|---:|---:|---|
|推薦の4タスク|512ブロック・事前選択48 SM|1.3334|0.9294|30.30%|—|—|[CSV](../../results/importance_static/h100/summary.csv)|
|推薦の4タスク|8192ブロック・事前選択64 SM|0.8164|0.7872|3.58%|—|—|[CSV](../../results/importance_static/h100/summary.csv)|
|cuBLAS 内積検索|24 MiB・1件・1,024次元|0.6981|0.5860|16.05%|—|—|[CSV](../../results/gc_l2/sweep-48.csv)|

推薦の4タスクは事前計測でSM数を決めた過去の実験。512ブロックでは逐次実行がさらに速い。cuBLASは4反復ずつの予備探索から取り出した例で、確証的な結果に含めない。GCなしの値は results/gc_l2/sweep-0.csv に収録。

## 区別した実験

- [以前の7件の定義](../../experiments/sharing_priority/README.md)と[疎行列の別実装](../../experiments/public_priority/NUMERIC.md)。入力が異なる例を、独立したアプリケーションの件数として合算しない。
- [同じ56 SMの比較](../applications/static_pair/README.md)では全7設定112条件を合わせると0.60%延長。Qwen2.5 / GGMLも16件全てで延長。[前の別実験](../applications/wave_validation/aggregate.csv)で作成・破棄を含めたCT2は単発で2.24%延長、100回再利用で7.45%短縮した。
- [MovieLensとDIV2Kの画像処理](../../experiments/public_priority/README.md)、[web-NotreDame](../../results/web_priority/summary.csv)、[分離畳み込み・DCT](../joint/effects.csv)、[convolutionTexture](../additional_apps/effects.csv)、[Vector Square・Black-Scholes・Machine Learning・Deep Learning](../../results/benchmark_evaluation/latest-all/all_results.csv)は主比較でGCによる時間短縮を確認できなかった。
- [異種グラフ集約・3D LUT色補正・候補再評価など](../../experiments/priority_l2/README.md)はGC固定の配置・投入順の比較。[no_sm_allocation](../../experiments/ablation/strict_ablation.cu)も均等配分のGCを使用しており、GCなしとの比較から除外した。
- [単純な競合負荷](../../results/simple_gc_latency/trials.csv)は短い処理の応答遅延を抑えたが、全処理が終わるまでの時間は延びた。
