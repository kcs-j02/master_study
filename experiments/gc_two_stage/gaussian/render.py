"""Use the typography and browser preview from the main report."""
from pathlib import Path
import typst,pymupdf
pdf=Path('../../../paper/gc_gaussian.pdf')
style=Path('../report.typ').read_text().split('#part("01"')[0]
style=style.replace('二段階の検証','recursiveGaussian').replace('全対象の比較実験','Kodak 24枚').replace('事前計測なし','5ストリーム')
style=style.replace('GCによる高速化と配置アルゴリズムの比較','recursiveGaussianのGC効果').replace('事前計測を使わずに配分を決め、H100 PCIeでGC自体の効果とスケジューリング手法の差を分析する。','H100 PCIe上での再測定とプロファイル')
data=typst.compile((style+Path('report.typ').read_text()).encode(),sys_inputs={'tables':'{}'})
doc=pymupdf.open(stream=data,filetype='pdf')
for i,p in enumerate(doc):
    print(i+1,len(p.get_text()),max((r[3] for r in p.get_text('blocks') if r[1]<780),default=0))
    p.get_pixmap(matrix=pymupdf.Matrix(.68,.68)).save(f'/tmp/ga_view{i}.png')
assert len(doc)==3
pdf.write_bytes(data)
from html import escape
from base64 import b64encode
pages=[]
for i,p in enumerate(doc,1):
    png=b64encode(p.get_pixmap(matrix=pymupdf.Matrix(2,2)).tobytes('png')).decode()
    pages.append(f'<section id="p{i}"><img alt="報告書の{i}ページ" src="data:image/png;base64,{png}"><details><summary>本文をテキストで読む</summary><pre>{escape(p.get_text())}</pre></details></section>')
pdf.with_suffix('.html').write_text('''<!doctype html><html lang="ja"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>recursiveGaussianのGC効果</title>
<style>body{background:#e6edf2;color:#143044;margin:0;font-family:sans-serif}
nav{position:sticky;top:0;background:#143044;text-align:center;padding:12px}a{color:white;margin:0 8px}
section{max-width:960px;margin:16px auto;background:white;scroll-margin:56px}
img{display:block;width:100%}pre{white-space:pre-wrap;font:inherit;line-height:1.8}details{padding:1em}
@media print{nav,details{display:none}section{margin:0;break-after:page}}</style>
<nav><a href="gc_gaussian.pdf">PDF</a><a href="#p1">再現性</a><a href="#p2">時間</a><a href="#p3">L2・待ち</a></nav>'''+''.join(pages)+'</html>')
