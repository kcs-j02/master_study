from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_AUTO_SHAPE_TYPE, MSO_CONNECTOR
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt


ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "paper" / "gpu_stg_scheduling_slides.pptx"
W, H = 13.333, 7.5
BLACK = RGBColor(20, 20, 20)
DARK = RGBColor(55, 55, 55)
GRAY = RGBColor(105, 105, 105)
MID = RGBColor(185, 185, 185)
LIGHT = RGBColor(242, 242, 242)
WHITE = RGBColor(255, 255, 255)
BLUE = RGBColor(68, 119, 170)
ORANGE = RGBColor(238, 119, 51)
GREEN = RGBColor(34, 136, 51)
ROSE = RGBColor(204, 102, 119)
PALE_BLUE = RGBColor(235, 242, 249)
PALE_ORANGE = RGBColor(253, 241, 232)
PALE_GREEN = RGBColor(235, 247, 238)


def color_image(relative: str) -> str:
    source = ROOT / relative
    if not source.exists():
        raise FileNotFoundError(f"Slide image not found: {source}")
    return str(source)


prs = Presentation()
prs.slide_width = Inches(W)
prs.slide_height = Inches(H)


def text(slide, x, y, w, h, value, size=18, color=BLACK, bold=False,
         align=PP_ALIGN.LEFT, font="Noto Sans CJK JP"):
    shape = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = shape.text_frame
    frame.clear()
    frame.word_wrap = True
    frame.margin_left = Inches(0.04)
    frame.margin_right = Inches(0.04)
    frame.margin_top = Inches(0.02)
    frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    paragraph = frame.paragraphs[0]
    paragraph.alignment = align
    run = paragraph.add_run()
    run.text = value
    run.font.name = font
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    return shape


def box(slide, x, y, w, h, fill=WHITE, line=MID, rounded=True):
    kind = MSO_AUTO_SHAPE_TYPE.ROUNDED_RECTANGLE if rounded else MSO_AUTO_SHAPE_TYPE.RECTANGLE
    shape = slide.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h))
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    shape.line.color.rgb = line
    shape.line.width = Pt(1)
    return shape


def line(slide, x1, y1, x2, y2, color=BLACK, width=1.5, arrow=False):
    connector = slide.shapes.add_connector(
        MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2)
    )
    connector.line.color.rgb = color
    connector.line.width = Pt(width)
    if arrow:
        connector.line.end_arrowhead = True
    return connector


def image(slide, relative, x, y, w=None, h=None):
    path = color_image(relative)
    kwargs = {}
    if w is not None:
        kwargs["width"] = Inches(w)
    if h is not None:
        kwargs["height"] = Inches(h)
    slide.shapes.add_picture(path, Inches(x), Inches(y), **kwargs)


def header(slide, section, heading, number):
    line(slide, 0, 0.16, W, 0.16, BLACK, 4)
    text(slide, 0.55, 0.35, 2.0, 0.25, section.upper(), 10, GRAY, True)
    text(slide, 0.55, 0.68, 12.0, 0.55, heading, 26, BLACK, True)
    text(slide, 12.15, 7.08, 0.6, 0.18, str(number), 9, GRAY, False, PP_ALIGN.RIGHT)


def footer(slide):
    text(slide, 0.55, 7.08, 5.0, 0.18, "Static Task Graph / CUDA Stream scheduling", 9, GRAY)


def slide(section, heading):
    current = prs.slides.add_slide(prs.slide_layouts[6])
    current.background.fill.solid()
    current.background.fill.fore_color.rgb = WHITE
    header(current, section, heading, len(prs.slides))
    footer(current)
    return current


def bullet(slide, x, y, w, value, size=16):
    text(slide, x, y, 0.2, 0.3, "■", 10, BLACK, True)
    text(slide, x + 0.25, y, w - 0.25, 0.38, value, size, BLACK)


# 1. Cover
s = prs.slides.add_slide(prs.slide_layouts[6])
s.background.fill.solid()
s.background.fill.fore_color.rgb = WHITE
line(s, 0, 0.18, W, 0.18, BLACK, 5)
text(s, 0.8, 1.15, 11.8, 0.4, "修士研究発表", 14, GRAY, True)
text(s, 0.8, 1.75, 11.8, 1.0, "単一GPU上のStatic Task Graph実行における\nCUDA Stream配置とSM資源配分", 31, BLACK, True)
text(s, 0.83, 3.35, 10.8, 0.5, "DAGに基づく配置と実測SMモデルに基づく資源配分を接続する静的スケジューリング", 16, DARK)
box(s, 0.82, 4.65, 11.7, 1.05, LIGHT, MID)
text(s, 1.1, 4.92, 11.1, 0.45, "STG解析  →  重要度に基づくStream配置  →  実測SMモデルによる資源配分  →  実GPU検証", 17, BLACK, True, PP_ALIGN.CENTER)
text(s, 0.83, 6.55, 6, 0.22, "NVIDIA H100 PCIe / 実アプリケーション6種 / 合成STG 5種", 11, GRAY)
text(s, 12.15, 7.08, 0.6, 0.18, "1", 9, GRAY, False, PP_ALIGN.RIGHT)

# 2. Background
s = slide("01 / 背景", "StreamとSMは別の概念である")
box(s, 0.75, 1.85, 3.55, 3.9, PALE_BLUE, BLUE)
text(s, 1.05, 2.15, 2.95, 0.4, "CUDA Stream", 21, BLUE, True)
text(s, 1.05, 2.85, 2.95, 1.4, "ソフトウェア上の投入列\n\n順序と依存関係を表すが、\n物理資源ではない", 16, DARK)
box(s, 4.9, 1.85, 3.55, 3.9, PALE_ORANGE, ORANGE)
text(s, 5.2, 2.15, 2.95, 0.4, "GPU SM", 21, ORANGE, True)
text(s, 5.2, 2.85, 2.95, 1.4, "物理的な計算資源\n\n複数Streamのカーネルが\nSM・帯域・cacheを共有", 16, DARK)
box(s, 9.05, 1.85, 3.55, 3.9, PALE_GREEN, GREEN)
text(s, 9.35, 2.15, 2.95, 0.4, "Green Context", 21, GREEN, True)
text(s, 9.35, 2.85, 2.95, 1.4, "利用可能なSM集合を制限\n\n配置や適切なSM数を\n自動決定する機構ではない", 16, DARK)
text(s, 0.8, 6.15, 11.8, 0.5, "課題：DAG上の並列性と、限られたSM資源の配分を同時に考える必要がある。", 19, BLACK, True, PP_ALIGN.CENTER)

# 3. Problem
s = slide("02 / 問題設定", "単一GPU上のStatic Task Graph")
box(s, 0.75, 1.9, 5.7, 4.35, LIGHT, MID)
text(s, 1.05, 2.2, 5.0, 0.35, "入力", 20, BLACK, True)
for i, value in enumerate([
    "DAG  G=(V,E)：頂点=カーネル起動、辺=依存制約",
    "基準処理時間  pᵢ",
    "カーネル別SM数―時間モデル  p̂ᵢ(x)",
    "総SM数 M、最大Stream数 Kmax",
]):
    bullet(s, 1.05, 2.85 + i * 0.65, 5.0, value, 15)
box(s, 6.85, 1.9, 5.7, 4.35, WHITE, BLACK)
text(s, 7.15, 2.2, 5.0, 0.35, "決めるもの", 20, BLACK, True)
for i, value in enumerate([
    "Stream数 K",
    "タスクのStream割当 σ",
    "各Stream内の順序 π",
    "Stream別SM数 x",
]):
    bullet(s, 7.15, 2.85 + i * 0.65, 5.0, value, 15)
text(s, 7.15, 5.55, 5.0, 0.35, "目的：GPU makespan Cmax の最小化", 17, ROSE, True)

# 4. Research question
s = slide("03 / 目的", "本研究で明らかにすること")
text(s, 0.8, 1.85, 11.7, 0.55, "DAGに基づくStream配置と実測SMモデルに基づく資源配分を接続し、有効範囲を調べる。", 20, BLACK, True, PP_ALIGN.CENTER)
questions = [
    ("H1", "Stream配置", "独立タスクを複数Streamへ配置すると短くなるか"),
    ("H2", "重要度", "bottom level順は追加効果を持つか"),
    ("H3", "SM配分", "非均等SM配分は追加効果を持つか"),
    ("H4/5", "成立条件", "DAG構造・SM感度・使用率との関係は何か"),
]
for i, (label, title, detail) in enumerate(questions):
    y = 2.75 + i * 0.9
    box(s, 0.95, y, 1.0, 0.58, BLACK, BLACK)
    text(s, 0.95, y + 0.1, 1.0, 0.32, label, 15, WHITE, True, PP_ALIGN.CENTER)
    text(s, 2.25, y + 0.03, 2.3, 0.35, title, 17, BLACK, True)
    text(s, 4.6, y + 0.03, 7.5, 0.35, detail, 15, DARK)
text(s, 0.9, 6.45, 11.5, 0.3, "狙いは一律な高速化の主張ではなく、どの条件で何が効くかの分離である。", 16, ROSE, True, PP_ALIGN.CENTER)

# 5. GPU-specific distinction
s = slide("04 / 位置付け", "一般DAGスケジューリングとGPU固有部分を分ける")
box(s, 0.75, 1.9, 5.75, 3.9, PALE_BLUE, BLUE)
text(s, 1.05, 2.2, 5.0, 0.35, "一般DAG研究から用いるもの", 20, BLUE, True)
for i, value in enumerate([
    "bottom levelによる優先度",
    "リストスケジューリング",
    "挿入型Earliest Finish Time",
]):
    bullet(s, 1.05, 2.95 + i * 0.72, 4.9, value, 16)
box(s, 6.85, 1.9, 5.75, 3.9, PALE_GREEN, GREEN)
text(s, 7.15, 2.2, 5.0, 0.35, "本研究でGPUへ接続する部分", 20, GREEN, True)
for i, value in enumerate([
    "タスクをCUDA Streamへ写像",
    "実測SM数―時間曲線で配分探索",
    "選択結果をStream/EventとGCで実現",
]):
    bullet(s, 7.15, 2.95 + i * 0.72, 4.9, value, 16)
text(s, 0.85, 6.2, 11.6, 0.5, "新規性はbottom levelやGreen Context単体ではなく、配置と資源配分を接続する構成選択にある。", 18, BLACK, True, PP_ALIGN.CENTER)

# 6. Proposed method
s = slide("05 / 提案手法", "実行前に配置・順序・SM配分を選ぶ")
stages = [
    ("1", "STG検査", LIGHT, BLACK),
    ("2", "優先度計算", PALE_BLUE, BLUE),
    ("3", "Stream配置", PALE_GREEN, GREEN),
    ("4", "SM配分探索", PALE_GREEN, GREEN),
]
for i, (num, title_, fill, accent) in enumerate(stages):
    x = 0.55 + i * 3.15
    box(s, x, 2.0, 2.65, 1.25, fill, accent)
    text(s, x + 0.15, 2.18, 0.45, 0.35, num, 16, accent, True, PP_ALIGN.CENTER)
    text(s, x + 0.55, 2.18, 1.9, 0.4, title_, 17, BLACK, True, PP_ALIGN.CENTER)
    if i < 3:
        line(s, x + 2.68, 2.62, x + 3.08, 2.62, BLACK, 1.4, True)
box(s, 2.2, 3.75, 8.95, 0.95, WHITE, GREEN)
text(s, 2.4, 3.98, 8.55, 0.42, "選択構成：Stream配置・順序 ＋ Stream別SM数", 18, BLACK, True, PP_ALIGN.CENTER)
line(s, 6.67, 3.25, 6.67, 3.72, GREEN, 1.6, True)
box(s, 1.35, 5.15, 4.65, 0.85, PALE_BLUE, BLUE)
text(s, 1.55, 5.34, 4.25, 0.38, "CUDA Stream / Event\n配置・依存関係を実現", 15, BLACK, True, PP_ALIGN.CENTER)
box(s, 7.3, 5.15, 4.65, 0.85, PALE_ORANGE, ORANGE)
text(s, 7.5, 5.34, 4.25, 0.38, "Green Context\n選ばれたSM配分を実現", 15, BLACK, True, PP_ALIGN.CENTER)
text(s, 0.8, 6.4, 11.8, 0.3, "Green Contextは“決める手法”ではなく、“決定結果を実現する機構”。", 17, ROSE, True, PP_ALIGN.CENTER)

# 7. Existing comparison
s = slide("05 / 提案手法", "ExistingとProposedの違い")
box(s, 0.7, 1.85, 5.85, 4.6, LIGHT, MID)
text(s, 1.0, 2.15, 5.25, 0.4, "Existing / Existing + GC", 20, BLACK, True, PP_ALIGN.CENTER)
for i, value in enumerate([
    "タスクID順で選択",
    "先行タスクのStreamを継承",
    "Existing+GCはSMを均等配分",
    "配置はGCの有無で変わらない",
]):
    bullet(s, 1.05, 2.95 + i * 0.68, 4.95, value, 15)
box(s, 6.8, 1.85, 5.85, 4.6, PALE_GREEN, GREEN)
text(s, 7.1, 2.15, 5.25, 0.4, "Proposed", 20, GREEN, True, PP_ALIGN.CENTER)
for i, value in enumerate([
    "bottom levelで重要度を計算",
    "挿入型EFTでStream配置・順序を決定",
    "カーネル別SMモデルで非均等配分を探索",
    "配置と資源配分を接続して構成を選択",
]):
    bullet(s, 7.15, 2.95 + i * 0.68, 4.95, value, 15)
text(s, 0.85, 6.55, 11.6, 0.25, "両者とも実行時には既存CUDA機構を利用するが、実行前に決める内容が異なる。", 15, BLACK, True, PP_ALIGN.CENTER)

# 8. Approximation
s = slide("05 / 提案手法", "二段階分解：探索量と配置品質のトレードオフ")
box(s, 0.75, 1.95, 3.45, 2.15, PALE_BLUE, BLUE)
text(s, 1.0, 2.25, 2.95, 0.35, "Stage 3", 14, BLUE, True)
text(s, 1.0, 2.75, 2.95, 0.75, "基準時間 pᵢ で\n(K, σ, π) を構成", 19, BLACK, True, PP_ALIGN.CENTER)
line(s, 4.25, 3.0, 4.8, 3.0, BLACK, 1.6, True)
box(s, 4.85, 1.95, 3.45, 2.15, PALE_GREEN, GREEN)
text(s, 5.1, 2.25, 2.95, 0.35, "固定", 14, GREEN, True)
text(s, 5.1, 2.75, 2.95, 0.75, "Stream配置と\n順序を固定", 19, BLACK, True, PP_ALIGN.CENTER)
line(s, 8.35, 3.0, 8.9, 3.0, BLACK, 1.6, True)
box(s, 8.95, 1.95, 3.45, 2.15, PALE_ORANGE, ORANGE)
text(s, 9.2, 2.25, 2.95, 0.35, "Stage 4", 14, ORANGE, True)
text(s, 9.2, 2.75, 2.95, 0.75, "p̂ᵢ(x) で\nSM配分 x を探索", 19, BLACK, True, PP_ALIGN.CENTER)
box(s, 0.9, 4.75, 5.55, 1.2, PALE_GREEN, GREEN)
text(s, 1.15, 4.98, 5.05, 0.7, "利点\n構成探索が短い", 17, GREEN, True, PP_ALIGN.CENTER)
box(s, 6.85, 4.75, 5.55, 1.2, PALE_ORANGE, ORANGE)
text(s, 7.1, 4.98, 5.05, 0.7, "限界\nSM配分後に有利な別配置を見逃し得る", 17, ORANGE, True, PP_ALIGN.CENTER)

# 9. Experimental design
s = slide("06 / 評価方法", "比較対象と測定条件")
box(s, 0.65, 1.85, 4.0, 4.55, LIGHT, MID)
text(s, 0.95, 2.15, 3.4, 0.35, "基本比較", 19, BLACK, True)
for i, value in enumerate([
    "Sequential",
    "Existing",
    "Existing + Green Context",
    "Proposed",
]):
    bullet(s, 0.95, 2.85 + i * 0.58, 3.3, value, 14)
text(s, 0.95, 5.45, 3.3, 0.55, "合成STG 5種\n実アプリケーション 6種", 15, DARK, True)
box(s, 4.95, 1.85, 4.0, 4.55, PALE_BLUE, BLUE)
text(s, 5.25, 2.15, 3.4, 0.35, "公表手法のGPU適応", 19, BLUE, True)
for i, value in enumerate([
    "HEFT-GPU",
    "PEFT-GPU",
    "CPOP-GPU",
    "CPR-GPU（追加比較）",
]):
    bullet(s, 5.25, 2.85 + i * 0.58, 3.3, value, 14)
text(s, 5.25, 5.45, 3.3, 0.55, "同じ時間モデル・GPU・\n測定境界で比較", 15, DARK, True)
box(s, 9.25, 1.85, 3.45, 4.55, PALE_GREEN, GREEN)
text(s, 9.55, 2.15, 2.85, 0.35, "測定", 19, GREEN, True)
for i, value in enumerate([
    "NVIDIA H100 PCIe",
    "33回実行",
    "先頭3回を除外",
    "平均・95% CI",
    "CUDA Event時間",
    "出力正確性を検証",
]):
    bullet(s, 9.55, 2.8 + i * 0.52, 2.75, value, 13)

# 10. Synthetic results
s = slide("07 / 結果", "合成STG：5入力すべてでProposedの平均が最短")
image(s, "paper/evidence_figures/synthetic_method_comparison.png", 0.55, 1.72, w=7.55)
box(s, 8.35, 1.95, 4.3, 4.15, PALE_GREEN, GREEN)
text(s, 8.65, 2.25, 3.65, 0.35, "主な結果", 19, GREEN, True)
bullet(s, 8.65, 2.95, 3.55, "並列幅のある4入力：35.9〜65.0%短縮")
bullet(s, 8.65, 3.9, 3.55, "Sequential Chain：6.4%短縮")
bullet(s, 8.65, 4.85, 3.55, "構造的並列性が大きいほど効果が大きい")
text(s, 0.8, 6.43, 11.8, 0.25, "各入力で最小の非提案方式に対する削減率。合成カーネルに依存する結果である。", 13, GRAY, False, PP_ALIGN.CENTER)

# 11. Real applications
s = slide("07 / 結果", "実アプリケーション：最短は6入力中2入力")
image(s, "paper/evidence_figures/real_application_four_methods.png", 0.45, 1.72, w=7.65)
box(s, 8.35, 1.95, 4.3, 4.2, LIGHT, MID)
text(s, 8.65, 2.25, 3.65, 0.35, "Proposedの結果", 19, BLACK, True)
bullet(s, 8.65, 2.95, 3.55, "HITS：42.85%短縮")
bullet(s, 8.65, 3.68, 3.55, "Image Processing：9.55%短縮")
bullet(s, 8.65, 4.41, 3.55, "Black--Scholes：18.6%遅い")
bullet(s, 8.65, 5.14, 3.55, "その他3入力でも最短ではない")
text(s, 0.8, 6.43, 11.8, 0.25, "図はExisting基準の高速化倍率。右欄は各入力で最小の非提案方式との比較。", 13, GRAY, False, PP_ALIGN.CENTER)

# 12. Scheduler comparison
s = slide("07 / 結果", "HEFT・PEFT・CPOPのGPU適応版との比較")
image(s, "paper/evidence_figures/scheduler_algorithm_comparison.png", 0.45, 1.72, w=7.65)
box(s, 8.35, 1.95, 4.3, 4.2, PALE_BLUE, BLUE)
text(s, 8.65, 2.25, 3.65, 0.35, "Holm補正後の結果", 18, BLUE, True)
bullet(s, 8.65, 2.88, 3.55, "Machine Learning：HEFT/PEFTより短い")
bullet(s, 8.65, 3.68, 3.55, "Image：CPOPより6.92%短い")
bullet(s, 8.65, 4.48, 3.55, "Vector：3方式すべてより遅い")
bullet(s, 8.65, 5.28, 3.55, "入力非依存の優越性は支持されない")
text(s, 0.8, 6.43, 11.8, 0.25, "Proposedの構成探索時間は0.36〜2.87 msで、3適応方式より全入力で短い。", 14, BLACK, True, PP_ALIGN.CENTER)

# 13. Ablation
s = slide("08 / 分析", "アブレーション：主要効果はStream配置")
image(s, "paper/results_report/figures/application_ablation_execution_time.png", 0.45, 1.72, w=7.65)
box(s, 8.35, 1.95, 4.3, 4.2, PALE_ORANGE, ORANGE)
text(s, 8.65, 2.25, 3.65, 0.35, "Fullとの比較", 19, ORANGE, True)
bullet(s, 8.65, 2.95, 3.55, "Stream配置除去：6入力中5入力で悪化")
bullet(s, 8.65, 3.8, 3.55, "重要度の追加効果：入力依存")
bullet(s, 8.65, 4.65, 3.55, "SM配分の追加効果：入力依存")
bullet(s, 8.65, 5.5, 3.55, "DeepではSM配分なしが7.60%短い")
text(s, 0.8, 6.43, 11.8, 0.25, "“重要タスクへSMを集中したから速い”という単独要因では説明できない。", 14, ROSE, True, PP_ALIGN.CENTER)

# 14. Sensitivity
s = slide("08 / 分析", "Stream数を増やしても単調には短くならない")
image(s, "paper/evidence_figures/image_deep_stream_sensitivity.png", 0.45, 1.72, w=7.45)
box(s, 8.15, 1.95, 4.5, 4.2, PALE_GREEN, GREEN)
text(s, 8.45, 2.25, 3.85, 0.35, "観察", 19, GREEN, True)
bullet(s, 8.45, 2.95, 3.75, "両入力とも4 Streamで最短")
bullet(s, 8.45, 3.75, 3.75, "5 Streamでは実行時間が増加")
bullet(s, 8.45, 4.55, 3.75, "1 StreamあたりのSM減少")
bullet(s, 8.45, 5.35, 3.75, "合流待ち・不均衡・管理コスト")
text(s, 0.8, 6.43, 11.8, 0.25, "Image Processing：4 Streamで18.9%短縮、Deep Learning：45.7%短縮。", 14, BLACK, True, PP_ALIGN.CENTER)

# 15. Interpretation
s = slide("09 / 考察", "効果が得られる三つの条件")
conditions = [
    ("1", "構造的並列性", "同時にreadyとなる独立タスクがある", PALE_BLUE, BLUE),
    ("2", "資源可塑性", "SM数を変えると実行時間が十分変わる", PALE_ORANGE, ORANGE),
    ("3", "経路整合性", "SMを与えたStreamが支配経路を短縮する", PALE_GREEN, GREEN),
]
for i, (num, title_, detail, fill, accent) in enumerate(conditions):
    x = 0.7 + i * 4.2
    box(s, x, 2.0, 3.75, 3.5, fill, accent)
    text(s, x + 0.2, 2.25, 0.55, 0.45, num, 21, accent, True, PP_ALIGN.CENTER)
    text(s, x + 0.7, 2.25, 2.7, 0.45, title_, 19, BLACK, True, PP_ALIGN.CENTER)
    text(s, x + 0.35, 3.2, 3.05, 1.05, detail, 16, DARK, True, PP_ALIGN.CENTER)
text(s, 0.8, 5.95, 11.8, 0.55, "三条件のどれかが欠けると、Stream追加やSM再配分がmakespan短縮へ結び付かない。", 18, BLACK, True, PP_ALIGN.CENTER)

# 16. Limitations
s = slide("10 / 限界", "現時点で一般化できないこと")
box(s, 0.75, 1.9, 5.75, 4.45, LIGHT, MID)
text(s, 1.05, 2.2, 5.0, 0.35, "実験上の限界", 20, BLACK, True)
for i, value in enumerate([
    "単一のH100 PCIeで評価",
    "固定した11入力に限定",
    "メモリ帯域・cache競合をモデル化していない",
    "単独カーネル測定から同時実行を予測",
]):
    bullet(s, 1.05, 2.9 + i * 0.68, 5.0, value, 15)
box(s, 6.85, 1.9, 5.75, 4.45, PALE_ORANGE, ORANGE)
text(s, 7.15, 2.2, 5.0, 0.35, "手法上の限界", 20, ORANGE, True)
for i, value in enumerate([
    "配置とSM配分を同時最適化しない",
    "大域最適解を保証しない",
    "短時間・単発処理では探索費が無視できない",
    "高いSM使用率と短いmakespanは同値でない",
]):
    bullet(s, 7.15, 2.9 + i * 0.68, 5.0, value, 15)

# 17. Conclusion
s = slide("11 / 結論", "本研究で得られた知見")
box(s, 0.85, 1.85, 11.65, 1.0, PALE_GREEN, GREEN)
text(s, 1.15, 2.08, 11.05, 0.5, "DAGに基づくStream配置と実測SMモデルによる資源配分を接続した。", 20, BLACK, True, PP_ALIGN.CENTER)
conclusions = [
    "合成STGでは5入力すべてでProposedの平均実行時間が最短",
    "実アプリケーションでは6入力中2入力で最短：効果は入力依存",
    "GPU適応HEFT/PEFT/CPOPに対する一律な優越性はないが、探索時間は短い",
    "Green Contextは実現手段であり、提案の中心は配置と資源配分の接続",
]
for i, value in enumerate(conclusions):
    y = 3.25 + i * 0.72
    box(s, 1.05, y, 0.55, 0.5, BLACK, BLACK)
    text(s, 1.05, y + 0.06, 0.55, 0.3, str(i + 1), 14, WHITE, True, PP_ALIGN.CENTER)
    text(s, 1.85, y + 0.02, 10.25, 0.4, value, 16, BLACK, i == 3)
text(s, 0.8, 6.45, 11.8, 0.25, "今後：配置とSM配分の同時最適化、小規模DAGの厳密解、異なるGPUでの再評価。", 14, GRAY, False, PP_ALIGN.CENTER)

prs.save(OUT)
print(OUT)
