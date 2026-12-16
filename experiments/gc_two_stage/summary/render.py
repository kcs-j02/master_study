"""Use the typography and browser preview from the main report."""
from pathlib import Path
from tables import data as tables
import json
import typst,pymupdf
pdf=Path('../../../paper/gc_summary.pdf')
style=Path('../report.typ').read_text().split('#part("01"')[0]
style=style.replace('二段階の検証','GCと静的配置').replace('全対象の比較実験','63条件と追加検証').replace('事前計測なし','最大5ストリーム')
style=style.replace('GCによる高速化と配置アルゴリズムの比較','GCとタスク配置の効果と適用範囲').replace('事前計測を使わずに配分を決め、H100 PCIeでGC自体の効果とスケジューリング手法の差を分析する。','H100 PCIe上での再測定とプロファイル')
data=typst.compile((style+Path('report.typ').read_text()).encode(),sys_inputs={'tables':json.dumps(tables)})
doc=pymupdf.open(stream=data,filetype='pdf')
for i,p in enumerate(doc):
    print(i+1,len(p.get_text()),max((r[3] for r in p.get_text('blocks') if r[1]<780),default=0))
    p.get_pixmap(matrix=pymupdf.Matrix(.68,.68)).save(f'/tmp/gcsum_view{i}.png')
assert len(doc)==8
# Keep the image fallback in sync with the PDF for remote VS Code users.
strip=pymupdf.open()
w,h=doc[0].rect.width,doc[0].rect.height
canvas=strip.new_page(width=w,height=len(doc)*h+(len(doc)-1)*9)
for i in range(len(doc)):
    y=i*(h+9)
    if i:
        canvas.draw_rect((0,y-9,w,y),color=None,fill=(.87,.90,.93))
    canvas.show_pdf_page(pymupdf.Rect(0,y,w,y+h),doc,i)
canvas.get_pixmap(matrix=pymupdf.Matrix(2,2)).save(str(pdf.with_suffix('.png')))
pdf.write_bytes(data)
from html import escape
from base64 import b64encode
pages=[]
for i,p in enumerate(doc,1):
    png=b64encode(p.get_pixmap(matrix=pymupdf.Matrix(2,2)).tobytes('png')).decode()
    pages.append(f'<section id="p{i}"><img alt="報告書の{i}ページ" src="data:image/png;base64,{png}"><details><summary>本文をテキストで読む</summary><pre>{escape(p.get_text())}</pre></details></section>')
pdf.with_suffix('.html').write_text('''<!doctype html><html lang="ja"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>GCとタスク配置の効果と適用範囲</title>
<style>body{background:#e6edf2;color:#143044;margin:0;font-family:sans-serif}
nav{position:sticky;top:0;background:#143044;text-align:center;padding:12px}a{color:white;margin:0 5px}
section{max-width:960px;margin:16px auto;background:white;scroll-margin:56px}
img{display:block;width:100%}pre{white-space:pre-wrap;font:inherit;line-height:1.8}details{padding:1em}
@media print{nav,details{display:none}section{margin:0;break-after:page}}</style>
<nav><a href="gc_summary.pdf">PDF</a><a href="gc_summary.png">画像</a><a href="#p1">1</a><a href="#p2">2</a><a href="#p3">3</a><a href="#p4">4</a><a href="#p5">5</a><a href="#p6">6</a><a href="#p7">7</a><a href="#p8">8</a></nav>'''+''.join(pages)+'</html>')
