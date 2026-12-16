"""Build the standalone six-method comparison from the shared-GC experiment."""
import csv
from pathlib import Path
import os
from pptx import Presentation
import pymupdf
if __name__ == "__main__":
    os.chdir(Path(__file__).resolve().parent)
import slides as d

def comparison_data():
    path = Path('results/gc_two_stage/rounds/summary.csv')
    with (Path('../../..') / path).open() as f:
        rows = {r['method']: r for r in csv.DictReader(f) if r['group'] == 'all'}
    keys = ['serial','hlf','shared_even','shared_smart','shared_rounds','shared_proposed']
    labels = ['逐次実行','HLFNET単体','＋Even','＋Smart Even','＋Rounds','＋提案手法']
    assert all(int(rows[k]['n']) == 63 for k in keys)
    return path,rows,keys,labels


def add_comparison():
    path,rows,keys,labels=comparison_data()
    d.new('評価   /   課題1   /   SM配分の比較','評価｜課題1｜SM配分による実行速度とメモリアクセスの変化',None,
          'HLFNETのストリーム割り当てと投入順を固定し、各方式が選んだ補助側のSM数を共有GCに適用しました。'
          '主側は全114 SMを利用できます。Evenは56 SMです。Smart EvenとRoundsも原論文の排他的な分割規則をもとに、補助側の上限のみを転用しています。'
          '速度は各条件の逐次時間を対象方式のGPU時間で割った値の幾何平均です。L2とDRAMは算術平均です。'
          'この集計は本編のSM全探索とは別の測定回です。\n'+str(path))
    caption='全63条件　｜　「＋」はHLFNETに各方式のSM配分を適用'
    page=d.pages[-1]
    page['shapes']=[z for z in page['shapes'] if z[1:3]!=(866,510)]
    d.txt(42,86,740,24,caption,15,d.I)
    d.box(793,93,11,11,d.A)
    d.txt(811,86,107,24,'各指標の最良値',14,d.A,True)
    left, right = 208, 918
    gap = (right-left)/6
    metrics=[
        ('逐次比Speedup','倍・高いほど速い','serial_speedup',1.2,3),
        ('L2ヒット率','%・高いほど良い','avg_l2_pct',80,2),
        ('DRAM読出量','MB・少ないほど良い','avg_read_MB',180,2)]
    for j,(name,unit,key,upper,precision) in enumerate(metrics):
        bottom=219+j*112
        height=82
        d.txt(42,bottom-67,141,29,name,17,d.N,True)
        d.txt(42,bottom-38,143,22,unit,13,d.G)
        for k in [0,.5,1]:
            y=bottom-height*k
            d.box(left,y,right-left,.9 if k==0 else .55,'8394A6' if k==0 else d.L)
            d.txt(left-41,y-10,32,20,f'{upper*k:g}',12,d.G,False,'r')
        data=[float(rows[m][key]) for m in keys]
        best=(min if j==2 else max)(data)
        for i,value in enumerate(data):
            assert 0<value<upper
            x=left+gap*(i+.5)
            h=height*value/upper
            c=d.A if value==best else '8999A9' if i<2 else '274F73'
            d.box(x-30,bottom-h,60,h,c)
            d.box(x-34,bottom-h-21,68,19,d.PAPER)
            d.txt(x-54,bottom-h-24,108,23,f'{value:.{precision}f}',16,d.A if value==best else d.I,value==best,'c')
            if j==2:
                d.txt(x-gap/2,448,gap,23,labels[i],14,d.N,True,'c')
    d.txt(42,475,876,23,'逐次比Speedupは幾何平均、L2ヒット率とDRAM読出量は算術平均。',13,d.G)


def render():
    d.pages.clear()
    d.OUT = Path('../../../paper/gc_rounds_bars')
    add_comparison()
    d.render_pptx()
    doc=d.render_pdf()
    doc.save(d.OUT.with_suffix('.pdf'),garbage=4,deflate=True)
    doc[0].get_pixmap(matrix=pymupdf.Matrix(2,2)).save(d.OUT.with_suffix('.png'))
    doc[0].get_pixmap().save('/tmp/gc_rounds_bars_preview.png')
    assert len(Presentation(d.OUT.with_suffix('.pptx')).slides)==len(doc)==1
    doc.close()

if __name__=='__main__':
    render()
