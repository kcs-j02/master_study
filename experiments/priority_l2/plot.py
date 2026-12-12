"""Draw mean GPU kernel intervals from the color grading traces."""
from pathlib import Path
import sys
import csv

folder=Path(sys.argv[1])
with (folder/'trace_summary.csv').open() as f:
    data={r['policy']:r for r in csv.DictReader(f) if r['app']=='color'}
svg=['<svg xmlns="http://www.w3.org/2000/svg" width="1140" height="300" viewBox="0 0 1140 300" font-family="Noto Sans CJK JP, sans-serif">']
def label(x,y,s,size=18,anchor='start',weight=500,fill='#183044'):
    svg.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" font-weight="{weight}">{s}</text>')
def rect(x,y,w,h,c):
    svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="3" fill="{c}"/>')
def X(t): return 192+float(t)*252

colors=['#087f8c','#ad4d19','#415f9b','#6c4d89']
for x,c,name in zip((28,262,500,727), colors, ['A　画像1の色変換','B　画像2の色変換','C　階調圧縮','D　合成']):
    rect(x,6,20,20,c)
    label(x+30,23,name,17)
for step in range(7):
    x=X(step/2)
    svg.append(f'<path d="M{x},41 V263" stroke="#c9d8df" stroke-width="1.5"/>')
    label(x,286,f'{step/2:.1f}',16,'middle')
label(1015,286,'経過時間（ms）',16)
for policy,heading,y in [('submit','B先',55),('rank','A先',167)]:
    row=data[policy]
    label(10,y+45,heading,23,weight=700)
    for n in range(2):
        label(174,y+23+n*40,'Stream '+str(n),17,'end')
        rect(X(0),y+n*40,810,32,'#ebf1f5')
    for i,k in enumerate('abcd'):
        x=X(row[k+'_start_ms'])
        end=X(row[k+'_end_ms'] if k!='d' else row['total_ms'])
        top=y+(i%2)*40
        rect(x,top,end-x,32,colors[i])
        label((x+end)/2,top+23,k.upper(),18,'middle',700,'white')
    label(1015,y+45,"%.3f ms"%float(row['total_ms']),19,weight=700)
    e=X(row['total_ms'])
    svg.append(f'<path d="M{e},%d V%d" stroke="#455967" stroke-width="2" stroke-dasharray="4 3"/>'%(y-5,y+77))
svg.append('</svg>')
Path(sys.argv[2]).write_text('\n'.join(svg))
