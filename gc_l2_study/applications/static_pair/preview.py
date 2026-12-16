"""Render all report pages in one self-contained HTML file for remote editors."""
from pathlib import Path
from base64 import b64encode
from html import escape
import pymupdf
pdf=Path('../../../paper/gc_static_pair.pdf')
doc=pymupdf.open(pdf)
assert len(doc)==6
html=['''<!doctype html><html lang="ja"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>GPUスケジューラ単体と共有GCの比較</title>
<style>body{background:#e6edf2;margin:0;color:#143044;font-family:sans-serif}
nav{position:sticky;top:0;background:#143044;display:flex;gap:1rem;justify-content:center;padding:12px 0}
a{color:white;text-decoration:none}a:hover{text-decoration:underline}
section{max-width:960px;margin:16px auto;background:white;scroll-margin:56px}
img{display:block;width:100%;height:auto}pre{white-space:pre-wrap;font:inherit;line-height:1.8}
details{padding:1rem}summary{cursor:pointer;color:#006966}
@media print{nav,details{display:none}section{margin:0;break-after:page}body{background:white}}
</style><nav><a href="gc_static_pair.pdf">PDF</a>''']
html.extend(f'<a href="#p{i}">{i}頁</a>' for i in range(1,len(doc)+1))
html.append('</nav>')
for i,p in enumerate(doc,1):
    text=p.get_text()
    assert len(text)>900
    image=b64encode(p.get_pixmap(matrix=pymupdf.Matrix(2.25,2.25)).tobytes('png')).decode()
    html.append(f'<section id="p{i}"><img alt="報告書の{i}ページ" src="data:image/png;base64,{image}"><details><summary>本文をテキストで読む</summary><pre>{escape(text)}</pre></details></section>')
pdf.with_suffix('.html').write_text('\n'.join(html)+'</html>',encoding='utf-8')
