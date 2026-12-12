# 最大5ストリームでのタスク配置とGCのSM配分の同時探索

**H100 PCIeの標準設定では、直接指定するSM数は8の倍数。** 114 SMを使い切るため、最後の1組はCUDAが返す残余リソースを使用した。5並列で選ばれた配分は24 SMを4組指定し、残り18 SMを5組目に割り当てたもの。18 SMを直接要求していない。

## 分割の確認

[CUDA Driver API 13.1](https://docs.nvidia.com/cuda/archive/13.1.0/cuda-driver-api/group__CUDA__GREEN__CONTEXTS.html) の cuDevSmResourceSplit を使用。実機の minSmPartitionSize と smCoscheduledAlignment はいずれも8。coscheduledSmCount を既定値にし、BACKFILLなどの特例は使用しなかった。残余グループには通常グループと同じSMの同時配置保証がない。クラスタ実行を要求するカーネルには別途確認が必要。

| 明示的な要求 | CUDAの結果 |
|---|---|
| 56 | 成功、残り58 |
| 58 | 構成エラー |
| 24、24、24、24 | 成功、残り18 |
| 24、24、24、24、18 | 構成エラー |
| 24、24、24、24、16 | 構成エラー。8の倍数だけでは配置可能性を保証できない |

[直接指定の試験記録](split_check.txt) ／ [全分割の検証記録](valid.csv)。実行時には各GCに実際に付与されたSM数も照合した。分割してもL2は共有される。

## 実測したGCの効果

[前回と同じ公開CUDAアプリと入力](../public_apps/README.md)を使用。タスクID、投入順、ストリーム番号、待機辺の一致を確認した対でGCの有無だけを比較した。下表の画像処理はKodakの全24枚、5並列。時間は101回、カウンタは3回の中央値。短縮率は 100 × (1 − GCありの中央値 / GCなしの中央値)。

| 処理 | L2ヒット率 なし → あり | DRAM読み出し量 なし → あり | 実行時間 なし → あり | 短縮率 |
|---|---:|---:|---:|---:|
| 分離畳み込み | 77.76 → 78.88% | 37.844 → 37.821 MB | 0.1343 → 0.1605 ms | −19.54% |
| 8×8 DCT | 81.87 → 82.47% | 37.832 → 37.831 MB | 0.2029 → 0.2448 ms | −20.64% |
| 再帰ガウシアン | 87.53 → 89.23% | 39.882 → 39.522 MB | 8.7251 → 8.5750 ms | **+1.72%** |

![同じタスク配置でGCを切り替えた比較](comparison.png)

再帰ガウシアンは101組中100組でGCありが短かった。L2ヒット率の3回の範囲はGCなし87.50〜87.66%、GCあり89.22〜89.32%。この入力と配置ではGC追加でヒット率が上がり、時間も短縮した。DRAM読み出し量は約0.90%減少した。SM間の資源競合や実行の重なりも変わり得るため、短縮の全量をL2に帰属できない。他2件はヒット率が上がっても時間が延びた。

HSOpticalFlowは全7,638タスクのうち7,500件が直列のJacobi反復で、1ストリームを選択した（26.568 ms）。並列候補に限ると2本、8 SMを明示指定し残余106 SMを使う。参考値はGCなし26.713 ms、GCあり26.743 ms。カウンタはこの2本の対だけを各1回測定した。

## 選択規則

[静的探索](joint.hpp)はDAGの直接辺をデータ依存の粗い近似とする。タスクの重みは一律1。必要な情報はDAGとGPUが報告するSM数・分割単位のみ。アプリ名、画像サイズ、実測時間、L2計測値は選択に入力しない。

1. ストリーム数の上限を5とする。1本は全SM共有。2〜5本は8 SM単位を各組に配分し、余り2 SMをいずれかの組に含める。入れ替えを除いて13、42、67、71通り。1本の条件を含めて計194通り。
2. 各配分でタスク配置を作り直す。m SMでの1タスクの相対所要時間を √(114 / m) と仮定する。並列度を上げるほど追加SMの効果が小さくなるという仮説で、実時間の予測式として検証済みではない。
3. ストリームが空く時刻と全先行タスクの完了時刻から開始時刻を見積もる。終了が最も早い組を優先する規則、同点で直接辺を優先する規則、直接辺で直前の処理を引き継げる場合に選択用の終了時刻を1タスク分優遇する規則を試す。実際の予測終了時刻には割引をしない。次の優先順位は残り段数、タスクID、ストリーム番号。
4. 全体の予測終了時刻と、全依存辺について先行タスク終了から後続タスク開始までの平均間隔を足し、最小の候補を採用する。空のストリームを含む候補は除く。全配置の最適性は保証しない。上限5は使用ストリーム数で、5カーネルが常に同時実行されたことを意味しない。

2〜5本の各幅で最良と予測した組と同じ配置のGCなしを測定。1本を含めたモデルの選択とGCなしの実測比較は区別した。モデルは複数ストリーム時のGCの採否を予測していない。画像3件の選択はすべて5分割の最も均等に近い配分になった。前回の依存辺優先を5本で実行した場合とストリーム所属も同じで、ホストの投入順に差がある。探索が均等配分より優れるという結論は出せない。

## 測定・再現

[実行コード](runner.cuh) ／ [全条件](summary.csv) ／ [同一配置の対比較](effects.csv) ／ [再帰ガウシアンの探索過程](search_gaussian.csv) ／ [配置](plan_gaussian.csv) ／ [時間](time_gaussian.csv)

全条件で公式版と全画素一致。10回ウォームアップ後、ラウンド内の条件順をシャッフルしCUDAイベントで全ストリーム終了まで測定した。CPUでの探索、GC作成、転送は含まない。カウンタは別実行でNsight ComputeのApplication Range Replayを使用。L2ヒット率はセクタのヒット数をヒット数とミス数の和で割った値。複数パスのため微小差は参考値。MBは10⁶バイト。再実行にはCUDA 13.1のH100環境とプロファイラ権限、Python 3、Pillow、Matplotlib、Noto Sans CJK JPが必要。

```bash
src="$PWD"
work=$(mktemp -d)
python3 ../public_apps/fetch.py "$work"
python3 ../public_apps/prepare.py "$work"
bash build.sh "$work"
g++ -O3 -std=c++17 test.cpp -o "$work/test" && "$work/test"
for f in inspect_split valid; do
  g++ -std=c++17 "$f.cpp" -I/usr/local/cuda/include -L/usr/local/cuda/lib64/stubs -lcuda -o "$work/$f"
done
mkdir "$work/results"
cd "$work/results"
"$work/inspect_split" > split_check.txt
"$work/valid" > valid.csv
bash "$src/run.sh" "$work" conv dct gaussian flow
MODE=profile bash "$src/run.sh" "$work" conv dct gaussian flow
DEST=counters2 MODE=profile POLICIES="joint5 shared5" bash "$src/run.sh" "$work" gaussian dct conv
DEST=counters3 MODE=profile bash "$src/run.sh" "$work" conv dct gaussian
python3 "$src/summarize.py"
python3 "$src/figure.py"
```
