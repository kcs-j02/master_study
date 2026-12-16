# recursiveGaussian の転置時間の診断

対象はKodak 24枚のうち、stream 3で最後に実行する24枚目の2回目の転置（task 95）。入力は512 × 768画素。提案方式、GCの割当て、実アプリのタスク配置は変更していない。SM数と最大常駐ブロック数の取得は事後の診断に限る。

## 保存済みの実験を再集計する

このディレクトリで次のコマンドを実行する。分析はPython標準ライブラリで動作する。資料の再生成にはtypst、pymupdf、Noto Sans CJK JPが必要。報告書は測定時点の数値を載せたスナップショットで、新規測定時は表の値を再照合する。

```sh
python3 analyze.py
python3 render.py
```

結果はプロジェクト直下の results/gc_two_stage/gaussian/transpose に保存した。sm が0の行はGCなし。時間はns単位。

- application.csv は前回の sweep_timeline.csv の全5ストリームの区間を使い、各101回の末尾の転置と他ストリームとの重なりを検査した。開始と終了はGPUカーネルのタイムスタンプ。
- isolated.csv はNsight Systemsの単独転置の計測値。order.csv は起動順。元のアプリと同じカーネルで、元の入力バッファを繰り返し使った。各起動後に同期し、7幅 × 4通りの処理量を各201回計測した。ブロック数が少ない条件ではグリッドのY方向を短くし、転置する入力行数を減らした。転置部分は参照実装と比較し、残りは未更新であることを確認した。
- smids.csv は反復番号、SM指定、グリッドのブロック数、SM ID、担当ブロック数の順。元の転置の末尾にSM IDの保存を加えた別カーネルで16回記録した。scaling.csv はこの分布と、計測命令を含まない単独転置の時間をまとめた。SM番号の記録自体が分布に影響する可能性がある。
- tcounter.csv と dist.csv はNsight Computeの集計カウンタ。各範囲の直前に48回ウォームアップし、同一バッファで128回、3範囲を計測した。範囲に含まれるCPU起動間隔を避けるため、実行時間は別途Nsight Systemsで測定した。キャッシュ消去とクロック固定は行っていない。
- counters.csv の平均常駐周期は sm__ctas_active.sum / sm__ctas_launched.sum、稼働中の平均ブロック数は sm__ctas_active.sum / sm__cycles_active.sum。1 SM当たりの稼働周期は sm__cycles_active.sum / 使用SM数 / 128。Long Scoreboard の累計はブロック数で割った。ブロック単位とwarp単位の周期は加算できない。単独反復のL2読み出しヒット率はアプリ全体のL2ヒット率と区別する。

## H100で再測定する

親実験と同じ /tmp/gctwo/kodak.cu と /tmp/edge_public の公開サンプル・kodak.bin を利用する。パスは TWO_BIN と SAMPLES で変更可能。H100 PCIe、Nsight Systems 2025.5.2、Nsight Compute 2025.4.1で実施した。元結果の保存が必要な場合は作業コピーで実行する。計測用ファイルは /tmp/ga_ に続く固定名を使用する。

```sh
mkdir -p ../../../../results/gc_two_stage/gaussian/transpose
bash build.sh
bash trace.sh
bash profile.sh
python3 analyze.py extract
```

CUDAの最大常駐数はビルドした元カーネルに対し cudaOccupancyMaxActiveBlocksPerMultiprocessor で照会した。256 threads、12 registers/thread、静的共有メモリ1,088 bytes、動的共有メモリ0 bytesで上限8ブロック。112 SMを指定した予備試行ではこの環境の分割APIがエラーを返したため、同一の担当数にそろえる対照には96 SMと48 SMを使った。

[CUDA Runtime API](https://docs.nvidia.com/cuda/cuda-runtime-api/group__CUDART__OCCUPANCY.html) と [Nsight Compute Profiling Guide](https://docs.nvidia.com/nsight-compute/ProfilingGuide/index.html) を参照。
