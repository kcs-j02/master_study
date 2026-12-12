# 図表付きスライド

全84枚。拡大したいときは、プレビュー上のスライド画像をクリックして開けます。

## 1. 単一GPU上のStatic Task Graph実行における CUDA Stream配置とSM資源配分

[![スライド1 単一GPU上のStatic Task Graph実行における CUDA Stream配置とSM資源配分](gpu_stg_vscode_slides/01.jpg)](gpu_stg_vscode_slides/01.jpg)

## 2. はじめに

[![スライド2 はじめに](gpu_stg_vscode_slides/02.jpg)](gpu_stg_vscode_slides/02.jpg)

## 3. 2.1  研究背景

[![スライド3 2.1  研究背景](gpu_stg_vscode_slides/03.jpg)](gpu_stg_vscode_slides/03.jpg)

## 4. 2.2  解決すべき課題

[![スライド4 2.2  解決すべき課題](gpu_stg_vscode_slides/04.jpg)](gpu_stg_vscode_slides/04.jpg)

## 5. 2.3  研究目的と研究課題

[![スライド5 2.3  研究目的と研究課題](gpu_stg_vscode_slides/05.jpg)](gpu_stg_vscode_slides/05.jpg)

## 6. 2.4  研究対象と前提

[![スライド6 2.4  研究対象と前提](gpu_stg_vscode_slides/06.jpg)](gpu_stg_vscode_slides/06.jpg)

## 7. 2.5.1  静的タスクグラフ

[![スライド7 2.5.1  静的タスクグラフ](gpu_stg_vscode_slides/07.jpg)](gpu_stg_vscode_slides/07.jpg)

## 8. DAGの読み方：分岐と合流

[![スライド8 DAGの読み方：分岐と合流](gpu_stg_vscode_slides/08.jpg)](gpu_stg_vscode_slides/08.jpg)

## 9. 2.6.1  CPUとGPUのハードウェア構造

[![スライド9 2.6.1  CPUとGPUのハードウェア構造](gpu_stg_vscode_slides/09.jpg)](gpu_stg_vscode_slides/09.jpg)

## 10. 2.6.2  カーネル、grid、block、およびSMの関係

[![スライド10 2.6.2  カーネル、grid、block、およびSMの関係](gpu_stg_vscode_slides/10.jpg)](gpu_stg_vscode_slides/10.jpg)

## 11. カーネル、grid、block、およびSMの関係（図2.2）

[![スライド11 カーネル、grid、block、およびSMの関係（図2.2）](gpu_stg_vscode_slides/11.jpg)](gpu_stg_vscode_slides/11.jpg)

## 12. 2.6.3  ソフトウェアスタックと実行責任

[![スライド12 2.6.3  ソフトウェアスタックと実行責任](gpu_stg_vscode_slides/12.jpg)](gpu_stg_vscode_slides/12.jpg)

## 13. ソフトウェアスタックと実行責任（表2.1）

[![スライド13 ソフトウェアスタックと実行責任（表2.1）](gpu_stg_vscode_slides/13.jpg)](gpu_stg_vscode_slides/13.jpg)

## 14. 2.6.4  CUDAストリーム、SM、およびGC

[![スライド14 2.6.4  CUDAストリーム、SM、およびGC](gpu_stg_vscode_slides/14.jpg)](gpu_stg_vscode_slides/14.jpg)

## 15. Stream・GC・SMの役割

[![スライド15 Stream・GC・SMの役割](gpu_stg_vscode_slides/15.jpg)](gpu_stg_vscode_slides/15.jpg)

## 16. 2.6.5  OccupancyとGCの違い

[![スライド16 2.6.5  OccupancyとGCの違い](gpu_stg_vscode_slides/16.jpg)](gpu_stg_vscode_slides/16.jpg)

## 17. 2.6.6  従来のタスクスケジューリングとの共通点と相違点

[![スライド17 2.6.6  従来のタスクスケジューリングとの共通点と相違点](gpu_stg_vscode_slides/17.jpg)](gpu_stg_vscode_slides/17.jpg)

## 18. 2.7.1  目的関数

[![スライド18 2.7.1  目的関数](gpu_stg_vscode_slides/18.jpg)](gpu_stg_vscode_slides/18.jpg)

## 19. 2.7.2  本来の同時最適化問題

[![スライド19 2.7.2  本来の同時最適化問題](gpu_stg_vscode_slides/19.jpg)](gpu_stg_vscode_slides/19.jpg)

## 20. 2.7.3  構造的下界とDAG指標

[![スライド20 2.7.3  構造的下界とDAG指標](gpu_stg_vscode_slides/20.jpg)](gpu_stg_vscode_slides/20.jpg)

## 21. 2.8.1  CPUの実行時スケジューリングとWebサービスの負荷分散

[![スライド21 2.8.1  CPUの実行時スケジューリングとWebサービスの負荷分散](gpu_stg_vscode_slides/21.jpg)](gpu_stg_vscode_slides/21.jpg)

## 22. CPUの実行時スケジューリングとWebサービスの負荷分散（図2.7）

[![スライド22 CPUの実行時スケジューリングとWebサービスの負荷分散（図2.7）](gpu_stg_vscode_slides/22.jpg)](gpu_stg_vscode_slides/22.jpg)

## 23. CPUの実行時スケジューリングとWebサービスの負荷分散（表2.5）

[![スライド23 CPUの実行時スケジューリングとWebサービスの負荷分散（表2.5）](gpu_stg_vscode_slides/23.jpg)](gpu_stg_vscode_slides/23.jpg)

## 24. 2.8.2  DAGスケジューリングアルゴリズム

[![スライド24 2.8.2  DAGスケジューリングアルゴリズム](gpu_stg_vscode_slides/24.jpg)](gpu_stg_vscode_slides/24.jpg)

## 25. DAGスケジューリングアルゴリズム（表2.6）

[![スライド25 DAGスケジューリングアルゴリズム（表2.6）](gpu_stg_vscode_slides/25.jpg)](gpu_stg_vscode_slides/25.jpg)

## 26. DAGスケジューリングアルゴリズム（表2.7）

[![スライド26 DAGスケジューリングアルゴリズム（表2.7）](gpu_stg_vscode_slides/26.jpg)](gpu_stg_vscode_slides/26.jpg)

## 27. 2.8.3  HEFT原法・HEFT-GPUと提案手法の違い

[![スライド27 2.8.3  HEFT原法・HEFT-GPUと提案手法の違い](gpu_stg_vscode_slides/27.jpg)](gpu_stg_vscode_slides/27.jpg)

## 28. 2.8.4  その他の関連アルゴリズム

[![スライド28 2.8.4  その他の関連アルゴリズム](gpu_stg_vscode_slides/28.jpg)](gpu_stg_vscode_slides/28.jpg)

## 29. 2.8.5  ハードウェアとシステムソフトウェア：資源制御を実現する層

[![スライド29 2.8.5  ハードウェアとシステムソフトウェア：資源制御を実現する層](gpu_stg_vscode_slides/29.jpg)](gpu_stg_vscode_slides/29.jpg)

## 30. ハードウェアとシステムソフトウェア：資源制御を実現する層（表2.8）

[![スライド30 ハードウェアとシステムソフトウェア：資源制御を実現する層（表2.8）](gpu_stg_vscode_slides/30.jpg)](gpu_stg_vscode_slides/30.jpg)

## 31. 2.8.6  アプリケーション実行基盤

[![スライド31 2.8.6  アプリケーション実行基盤](gpu_stg_vscode_slides/31.jpg)](gpu_stg_vscode_slides/31.jpg)

## 32. アプリケーション実行基盤（表2.9）

[![スライド32 アプリケーション実行基盤（表2.9）](gpu_stg_vscode_slides/32.jpg)](gpu_stg_vscode_slides/32.jpg)

## 33. 2.8.7  既存手法との違いと本研究の新規性

[![スライド33 2.8.7  既存手法との違いと本研究の新規性](gpu_stg_vscode_slides/33.jpg)](gpu_stg_vscode_slides/33.jpg)

## 34. 2.9  本章のまとめ

[![スライド34 2.9  本章のまとめ](gpu_stg_vscode_slides/34.jpg)](gpu_stg_vscode_slides/34.jpg)

## 35. 3.1  MPSの仕組み

[![スライド35 3.1  MPSの仕組み](gpu_stg_vscode_slides/35.jpg)](gpu_stg_vscode_slides/35.jpg)

## 36. 3.2  MPSとGCの資源制御

[![スライド36 3.2  MPSとGCの資源制御](gpu_stg_vscode_slides/36.jpg)](gpu_stg_vscode_slides/36.jpg)

## 37. 4.1  全体構成

[![スライド37 4.1  全体構成](gpu_stg_vscode_slides/37.jpg)](gpu_stg_vscode_slides/37.jpg)

## 38. 4.2  入力STGの検査と前処理

[![スライド38 4.2  入力STGの検査と前処理](gpu_stg_vscode_slides/38.jpg)](gpu_stg_vscode_slides/38.jpg)

## 39. 4.3  タスク優先度

[![スライド39 4.3  タスク優先度](gpu_stg_vscode_slides/39.jpg)](gpu_stg_vscode_slides/39.jpg)

## 40. 4.4  ストリーム配置

[![スライド40 4.4  ストリーム配置](gpu_stg_vscode_slides/40.jpg)](gpu_stg_vscode_slides/40.jpg)

## 41. 挿入型EFT：終了が早い位置を選ぶ

[![スライド41 挿入型EFT：終了が早い位置を選ぶ](gpu_stg_vscode_slides/41.jpg)](gpu_stg_vscode_slides/41.jpg)

## 42. 4.5  SM数を考慮した時間モデル

[![スライド42 4.5  SM数を考慮した時間モデル](gpu_stg_vscode_slides/42.jpg)](gpu_stg_vscode_slides/42.jpg)

## 43. 4.6  SM配分と実行構成選択

[![スライド43 4.6  SM配分と実行構成選択](gpu_stg_vscode_slides/43.jpg)](gpu_stg_vscode_slides/43.jpg)

## 44. SM配分の流れ：3 Streamの例

[![スライド44 SM配分の流れ：3 Streamの例](gpu_stg_vscode_slides/44.jpg)](gpu_stg_vscode_slides/44.jpg)

## 45. 4.7  選択構成のGPU上での実装

[![スライド45 4.7  選択構成のGPU上での実装](gpu_stg_vscode_slides/45.jpg)](gpu_stg_vscode_slides/45.jpg)

## 46. 4.8  計算量

[![スライド46 4.8  計算量](gpu_stg_vscode_slides/46.jpg)](gpu_stg_vscode_slides/46.jpg)

## 47. 5.1.1  検証仮説

[![スライド47 5.1.1  検証仮説](gpu_stg_vscode_slides/47.jpg)](gpu_stg_vscode_slides/47.jpg)

## 48. 5.1.2  比較手法

[![スライド48 5.1.2  比較手法](gpu_stg_vscode_slides/48.jpg)](gpu_stg_vscode_slides/48.jpg)

## 49. 比較方式の違いを一目で確認

[![スライド49 比較方式の違いを一目で確認](gpu_stg_vscode_slides/49.jpg)](gpu_stg_vscode_slides/49.jpg)

## 50. 比較手法（表5.1）

[![スライド50 比較手法（表5.1）](gpu_stg_vscode_slides/50.jpg)](gpu_stg_vscode_slides/50.jpg)

## 51. 5.1.3  公表スケジューラのGPU適応比較

[![スライド51 5.1.3  公表スケジューラのGPU適応比較](gpu_stg_vscode_slides/51.jpg)](gpu_stg_vscode_slides/51.jpg)

## 52. 5.1.4  CPR-GPUを含む追加比較

[![スライド52 5.1.4  CPR-GPUを含む追加比較](gpu_stg_vscode_slides/52.jpg)](gpu_stg_vscode_slides/52.jpg)

## 53. 5.1.5  実験環境

[![スライド53 5.1.5  実験環境](gpu_stg_vscode_slides/53.jpg)](gpu_stg_vscode_slides/53.jpg)

## 54. 5.1.6  ベンチマーク

[![スライド54 5.1.6  ベンチマーク](gpu_stg_vscode_slides/54.jpg)](gpu_stg_vscode_slides/54.jpg)

## 55. 5.1.7  測定と正確性

[![スライド55 5.1.7  測定と正確性](gpu_stg_vscode_slides/55.jpg)](gpu_stg_vscode_slides/55.jpg)

## 56. 5.1.8  HITSの競合修正と全要素検証

[![スライド56 5.1.8  HITSの競合修正と全要素検証](gpu_stg_vscode_slides/56.jpg)](gpu_stg_vscode_slides/56.jpg)

## 57. 5.2.1  合成STG

[![スライド57 5.2.1  合成STG](gpu_stg_vscode_slides/57.jpg)](gpu_stg_vscode_slides/57.jpg)

## 58. 合成STG：並列性がある4入力で35.9〜65.0%短縮

[![スライド58 合成STG：並列性がある4入力で35.9〜65.0%短縮](gpu_stg_vscode_slides/58.jpg)](gpu_stg_vscode_slides/58.jpg)

## 59. 合成STG（表5.6）

[![スライド59 合成STG（表5.6）](gpu_stg_vscode_slides/59.jpg)](gpu_stg_vscode_slides/59.jpg)

## 60. 5.2.2  実アプリケーション

[![スライド60 5.2.2  実アプリケーション](gpu_stg_vscode_slides/60.jpg)](gpu_stg_vscode_slides/60.jpg)

## 61. 実アプリ：入力別に最短方式を確認

[![スライド61 実アプリ：入力別に最短方式を確認](gpu_stg_vscode_slides/61.jpg)](gpu_stg_vscode_slides/61.jpg)

## 62. 実アプリケーション（表5.7）

[![スライド62 実アプリケーション（表5.7）](gpu_stg_vscode_slides/62.jpg)](gpu_stg_vscode_slides/62.jpg)

## 63. 5.2.2  HITSの追加正確性結果

[![スライド63 5.2.2  HITSの追加正確性結果](gpu_stg_vscode_slides/63.jpg)](gpu_stg_vscode_slides/63.jpg)

## 64. 5.2.3  HEFT・PEFT・CPOPのGPU適応版との比較

[![スライド64 5.2.3  HEFT・PEFT・CPOPのGPU適応版との比較](gpu_stg_vscode_slides/64.jpg)](gpu_stg_vscode_slides/64.jpg)

## 65. HEFT・PEFT・CPOPのGPU適応版との比較（表5.8）

[![スライド65 HEFT・PEFT・CPOPのGPU適応版との比較（表5.8）](gpu_stg_vscode_slides/65.jpg)](gpu_stg_vscode_slides/65.jpg)

## 66. 5.2.4  CPR-GPUとの追加比較

[![スライド66 5.2.4  CPR-GPUとの追加比較](gpu_stg_vscode_slides/66.jpg)](gpu_stg_vscode_slides/66.jpg)

## 67. 5.2.5  DAG構造とStream数感度

[![スライド67 5.2.5  DAG構造とStream数感度](gpu_stg_vscode_slides/67.jpg)](gpu_stg_vscode_slides/67.jpg)

## 68. DAG構造とStream数感度（図5.5）

[![スライド68 DAG構造とStream数感度（図5.5）](gpu_stg_vscode_slides/68.jpg)](gpu_stg_vscode_slides/68.jpg)

## 69. DAG構造とStream数感度（表5.3）

[![スライド69 DAG構造とStream数感度（表5.3）](gpu_stg_vscode_slides/69.jpg)](gpu_stg_vscode_slides/69.jpg)

## 70. 5.2.6  SMスケーリング特性と時間モデル

[![スライド70 5.2.6  SMスケーリング特性と時間モデル](gpu_stg_vscode_slides/70.jpg)](gpu_stg_vscode_slides/70.jpg)

## 71. SMスケーリング特性と時間モデル（図5.8）

[![スライド71 SMスケーリング特性と時間モデル（図5.8）](gpu_stg_vscode_slides/71.jpg)](gpu_stg_vscode_slides/71.jpg)

## 72. 5.2.7  予測構成と実測の対応

[![スライド72 5.2.7  予測構成と実測の対応](gpu_stg_vscode_slides/72.jpg)](gpu_stg_vscode_slides/72.jpg)

## 73. 予測と実測の差を数値で比較

[![スライド73 予測と実測の差を数値で比較](gpu_stg_vscode_slides/73.jpg)](gpu_stg_vscode_slides/73.jpg)

## 74. 5.2.8  アブレーション

[![スライド74 5.2.8  アブレーション](gpu_stg_vscode_slides/74.jpg)](gpu_stg_vscode_slides/74.jpg)

## 75. 各要素を外すと何が変わるか

[![スライド75 各要素を外すと何が変わるか](gpu_stg_vscode_slides/75.jpg)](gpu_stg_vscode_slides/75.jpg)

## 76. アブレーション（図5.9）

[![スライド76 アブレーション（図5.9）](gpu_stg_vscode_slides/76.jpg)](gpu_stg_vscode_slides/76.jpg)

## 77. 5.2.9  SM使用率とmakespan

[![スライド77 5.2.9  SM使用率とmakespan](gpu_stg_vscode_slides/77.jpg)](gpu_stg_vscode_slides/77.jpg)

## 78. SM使用率とmakespan（図5.12）

[![スライド78 SM使用率とmakespan（図5.12）](gpu_stg_vscode_slides/78.jpg)](gpu_stg_vscode_slides/78.jpg)

## 79. 5.2.10  スケジューリングオーバーヘッド

[![スライド79 5.2.10  スケジューリングオーバーヘッド](gpu_stg_vscode_slides/79.jpg)](gpu_stg_vscode_slides/79.jpg)

## 80. 5.3.1  結果を説明する三つの条件

[![スライド80 5.3.1  結果を説明する三つの条件](gpu_stg_vscode_slides/80.jpg)](gpu_stg_vscode_slides/80.jpg)

## 81. 5.3.2  仮説に対する結論

[![スライド81 5.3.2  仮説に対する結論](gpu_stg_vscode_slides/81.jpg)](gpu_stg_vscode_slides/81.jpg)

## 82. 5.4  妥当性への脅威と限界

[![スライド82 5.4  妥当性への脅威と限界](gpu_stg_vscode_slides/82.jpg)](gpu_stg_vscode_slides/82.jpg)

## 83. 6.1  本研究の概要と成果

[![スライド83 6.1  本研究の概要と成果](gpu_stg_vscode_slides/83.jpg)](gpu_stg_vscode_slides/83.jpg)

## 84. 6.2  今後の課題

[![スライド84 6.2  今後の課題](gpu_stg_vscode_slides/84.jpg)](gpu_stg_vscode_slides/84.jpg)
