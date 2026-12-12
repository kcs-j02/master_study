"""Plot mean task boundaries from the recorded web-Google CUDA traces."""
from pathlib import Path
import csv
import sys

with (Path(sys.argv[1])/'trace_summary.csv').open() as f:
    data = {r['policy']:r for r in csv.DictReader(f) if r['app']=='graph'}
svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1140" height="350" viewBox="0 0 1140 350" font-family="Noto Sans CJK JP, sans-serif">']
def label(x,y,s,size=18,anchor='start',weight=500,fill='#183044'):
    svg.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" font-weight="{weight}">{s}</text>')
def rect(x,y,w,h,c):
    svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="3" fill="{c}"/>')
def X(t):
    return 211+float(t)*133

colors=['#087f8c','#ad4d19','#415f9b','#6c4d89']
for x,c,name in zip((15,280,555,835), colors, ['A　リンク元の出次数を集計','B　リンク先の入次数を集計','C　リンク先のAを集計','D　BとCを加算（終端）']):
    rect(x,5,18,18,c)
    label(x+25,21,name,16)
for step in range(7):
    x=X(step)
    svg.append(f'<path d="M{x},34 V319" stroke="#c9d8df" stroke-width="1.5"/>')
    label(x,342,step,16,'middle')
label(1025,342,'時間（ms）',16)
for policy,heading,y in [('id','ID順',43),('submit','配置固定・B先',139),('rank','重要度順',235)]:
    row=data[policy]
    label(4,y+42,heading,17,weight=700)
    for n in range(2):
        label(198,y+21+n*37,['通常','48 SM'][n],17,'end')
        rect(X(0),y+n*37,798,30,'#ebf1f5')
    for i,k in enumerate('abc'):
        x=X(row[k+'_start_ms'])
        end=X(row[k+'_end_ms'])
        top=y+((1-i) if policy=='id' and i<2 else i%2)*37
        rect(x,top,end-x,30,colors[i])
        label((x+end)/2,top+21,k.upper(),18,'middle',700,'white')
    label(1026,y+42,"%.3f ms"%float(row['total_ms']),19,weight=700)
    e=X(row['total_ms'])
    svg.append(f'<path d="M{e},{y-4} V{y+72}" stroke="{colors[3]}" stroke-width="3" stroke-dasharray="5 3"/>')
svg.append('</svg>')
Path(sys.argv[2]).write_text('\n'.join(svg))
