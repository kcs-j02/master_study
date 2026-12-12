# 既存CUDAアプリケーションでの依存辺優先スケジューリングの検証

**依存辺優先による時間短縮は、GCのSM配分を固定した画像処理3件で確認した。** 同じ依存辺優先でGCだけを追加すると、再帰ガウシアンの中央値が0.17%短縮し、ほかの3件は遅くなった。今回の条件ではGCそのものがL2の再利用を改善して高速化するという一般的な結論は出せない。

![公開アプリケーションの実行時間とL2ヒット率、DRAM読み出し量](comparison.png)

## 同じ配分で順序を変える比較と、同じ順序でGCを変える比較

単位はms。各条件101回の中央値。太字は各行で最短の時間。段数順と依存辺優先は[前回と同じスケジューラ](../edge/scheduler.hpp)を使用し、DAGの直接辺をデータ依存の粗い近似とする。入力サイズ、ポインタ、計測した性能は割当てに使わない。

| アプリケーション | 1ストリーム | 段数順 | 依存辺優先 | 段数順＋GC | 依存辺優先＋GC |
|---|---:|---:|---:|---:|---:|
| convolutionSeparable | 0.2943 | 0.1730 | **0.1517** | 0.1933 | 0.1794 |
| dct8x8 | 0.4135 | **0.2449** | 0.2554 | 0.2853 | 0.2677 |
| recursiveGaussian | 35.8483 | 18.7793 | 17.1901 | 18.8782 | **17.1606** |
| HSOpticalFlow | **26.6312** | 27.0606 | 27.0634 | 28.7893 | 28.8027 |

| アプリケーション | GC固定で依存辺優先に変更 | 依存辺優先のままGCを追加 | 段数順・GCなしから依存辺優先＋GCに変更 |
|---|---:|---:|---:|
| convolutionSeparable | +7.20% | −18.24% | −3.70% |
| dct8x8 | +6.17% | −4.82% | −9.32% |
| recursiveGaussian | +9.10% | +0.17% | +8.62% |
| HSOpticalFlow | −0.05% | −6.43% | −6.44% |

短縮率は 100 × (1 − 変更後の中央値 / 変更前の中央値)。正なら短縮。GC固定で画像処理3件は各101ラウンドすべてで依存辺優先が速かった。再帰ガウシアンでGCを追加した際の短縮は約30 µsで、101ラウンド中81回が短縮。単一環境での小さな差である。

## どの処理で違いが出たか

[公式CUDA Samples v12.8](https://github.com/NVIDIA/cuda-samples/releases/tag/v12.8) のコミット db3eea23946bca2e90a75eca2b5b3e07158a9e11 に固定した。カーネル本体は配布ソースを直接コンパイルした。ホスト側は同じ計算を依存グラフに登録し、実行順とストリームを切り替える測定用プログラムに置き換えた。

- [convolutionSeparable](https://github.com/NVIDIA/cuda-samples/tree/v12.8/Samples/2_Concepts_and_Techniques/convolutionSeparable) は1画像につき横方向、縦方向の2カーネル。原版と同じ半径8、乱数種200の係数を使用した。元の乱数画像の代わりに写真を入力した。
- [dct8x8](https://github.com/NVIDIA/cuda-samples/tree/v12.8/Samples/2_Concepts_and_Techniques/dct8x8) は浮動小数点版のWrapperCUDA2に合わせ、8×8 DCT、量子化、逆DCTを実施。元の速度測定用のDCT反復を除いて1画像1回とし、原版の上書き先を別の出力バッファにして入力を保った。
- [recursiveGaussian](https://github.com/NVIDIA/cuda-samples/tree/v12.8/Samples/5_Domain_Specific/recursiveGaussian) は再帰フィルタ、転置、再帰フィルタ、転置の4カーネル。原版の設定 σ = 10、次数0、64スレッドを使用した。
- [HSOpticalFlow](https://github.com/NVIDIA/cuda-samples/tree/v12.8/Samples/5_Domain_Specific/HSOpticalFlow) は付属のframe10.ppmとframe11.ppm（640×480）を使う単一アプリケーション。5階層、各3ワープ反復、各500回のJacobi反復、α = 0.2。テクスチャは計測前に作成。ゼロ初期化62件を含む7,638タスクで、データの生成と参照、およびバッファ再利用時の順序を守る。段数順の時点で7,729辺中7,543辺が同一ストリームの隣接段にあり、優先後は7,569辺。計7,500回のJacobi反復が直列のため並べ替えの余地が小さい。

先頭3件は[公開Kodak画像](https://r0k.us/graphics/kodak/)全24枚（768×512または512×768）を拡縮せず一括処理した。分離畳み込みとDCTは輝度、再帰ガウシアンはRGBAを使う。各サンプルの単一画像処理を24本の独立した鎖として並べた拡張実験で、1画像だけなら選択肢はない。2ストリーム間の同期辺は3件とも0本。画像の所属は変わらず、各ストリームで全画像の同じ段を先に処理する順序から、同じ画像の後続段を優先する順序に変わった。中間画像を早期に使える一方で、実行時間は並列性や起動コストにも左右される。

## 検証方法

- H100 PCIe（114 SM）、CUDA 13.1、ドライバ610.43.02。2ストリームはGCなしで全SMを共有し、GCありでは58 / 56 SMに固定。1ストリームは段数順の参照条件。各アプリの公式版による正解生成は計時外。
- 全5条件の全出力を[公式版との照合ログ](check_flow.log)に記録した。画像処理は24枚の各画素について公式GPUラッパーと一致。DCTは公式の8ビット変換後に照合。HSOpticalFlowは公式ComputeFlowCUDAの水平・垂直変位を全画素でビット単位照合。
- 10回のウォームアップ後、毎ラウンド5条件をシャッフル。両ストリーム開始前から両方が終了するまでをCUDAイベントで測定した。CPU側の起動待ちは含み得る。入力デコード、転送、GC準備、計画生成、描画、ファイル保存は除外。数値はGPU処理区間である。
- プロファイラ計測は時間と分けた。各並列条件につきNsight Compute 2025.4.1のApplication Range ReplayでDAG全体を1回計測し、2パスのカウンタを得た。各パスで同じウォームアップを行い、キャッシュの強制消去とクロックの固定はしていない。アプリケーションの実行全体でL2を共有するため、個別のGCや特定の中間画像にヒットを帰属させていない。

## L2とDRAMの確認

GC配分を固定した場合の段数順 → 依存辺優先。MBは10⁶バイト。

| アプリケーション | L2ヒット率 | DRAM読み出し量 |
|---|---:|---:|
| convolutionSeparable | 64.26% → 78.10% | 75.58 → 37.90 MB |
| dct8x8 | 65.60% → 82.35% | 104.70 → 37.79 MB |
| recursiveGaussian | 69.39% → 87.41% | 146.62 → 38.22 MB |
| HSOpticalFlow | 96.65% → 96.64% | 0.086 → 0.056 MB |

最初の[プロファイラ出力](profiles/)でHSOpticalFlowの段数順・GCなしのL2ヒット率が104.07%になった。[Nsight Computeのガイド](https://docs.nvidia.com/nsight-compute/ProfilingGuide/index.html#range-and-precision)にも複数パスから計算した比率の誤差について記載がある。最初の出力は全件を集計対象から外した。全条件で[ヒット数・ミス数を再取得](counters/)し、各条件のL2ヒット率を次式で算出した。

```
hit  = lts__t_sectors_lookup_hit.sum
miss = lts__t_sectors_lookup_miss.sum
L2 hit (%) = 100 × hit / (hit + miss)
DRAM read (MB) = dram__bytes_read.sum / 1,000,000
```

再測定も複数パスなので参考値として扱い、微小な差を因果関係の根拠には使わない。DCTではGCなしで依存辺を優先すると、L2ヒット率は65.41%から82.37%に上昇しながら時間は0.2449 msから0.2554 msに延びた。ヒット率だけを目的関数にすると、全体時間の短縮と一致しない場合がある。

## 記録と再現

[集計表](summary.csv) ／ [比較と各ラウンドの短縮率](effects.csv) ／ [共通計時コード](runner.cuh) ／ [Kodakの実行コード](kodak.cu) ／ [オプティカルフローの実行コード](flow.cu) ／ [取得ファイルのSHA-256](inputs.sha256) ／ [NVIDIAのライセンス](NVIDIA-LICENSE.txt)

入力と公式コードは外部ディレクトリへ取得する。取得時は公式ファイルのGit blob SHA-1と全ファイルのSHA-256を検査する。実行にはH100、CUDA Toolkit、Nsight ComputeのGPUカウンタへのアクセス、Python 3、Pillow、Matplotlib、Noto Sans CJK JP、curlを使用した。このディレクトリから以下を実行すると、既存結果を残したまま別の場所に再測定できる。

```bash
src="$PWD"
work=$(mktemp -d)
python3 fetch.py "$work"
python3 prepare.py "$work"
bash build.sh "$work"
mkdir "$work/result"
cd "$work/result"
bash "$src/run.sh" "$work" dct conv gaussian flow
MODE=counts bash "$src/run.sh" "$work" conv dct gaussian flow
python3 "$src/summarize.py"
python3 "$src/figure.py"
```

各アプリ単位で time_*.csv に時間、plan_*.csv に計画、check_*.log に照合結果を保存する。集計時に各101回の試行、全タスクの割当て、全依存辺の順序、ストリーム間の待機イベント、GC有無でのスケジュール一致を検査する。
