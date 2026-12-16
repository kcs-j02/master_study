"""Export the two memory counters for P15 as a standalone figure. Run in this directory."""
import csv
from pathlib import Path
from statistics import median

import slides as d

data = Path('../../../results/copy_interference/baseline')


def measurements():
    with (data / 'counters.csv').open() as f:
        rows = [r for r in csv.DictReader(f) if r['mib'] == '16' and r['config'] == 'gc_grid114']
    with (data / 'summary.csv').open() as f:
        summary = next(r for r in csv.DictReader(f) if r['mib'] == '16')
    for mode in ('serial', 'parallel'):
        trials = [r for r in rows if r['mode'] == mode]
        assert len(trials) == 3
        miss = median(100 * int(r['misses']) / (int(r['hits']) + int(r['misses'])) for r in trials)
        dram = median(float(r['dram_read_mib']) for r in trials)
        prefix = 'gc_grid114_' + mode
        assert abs(100 - miss - float(summary[prefix + '_l2_read_pct'])) < 1e-5
        assert abs(dram - float(summary[prefix + '_dram_read_mib'])) < 1e-5
        yield miss, dram


def chart(x, title, effect, values, ticks, suffix):
    left, bottom, height = x + 59, 380, 190
    d.txt(x, 125, 420, 32, title, 19, d.N, True, 'c')
    for tick in ticks:
        y = bottom - height * tick / ticks[-1]
        d.box(left, y, 350, 1, d.L if tick else d.G)
        d.txt(x, y-12, 49, 24, f'{tick:,}', 14, d.G, False, 'r')
    for j, (value, label, color) in enumerate(zip(values, ('② 逐次実行', '③ 同時実行'), ('8796A2', '274F73'))):
        h = height * value / ticks[-1]
        center = left + 88 + 174*j
        d.box(center-44, bottom-h, 88, h, color)
        d.box(center-53, bottom-h-29, 106, 28, d.PAPER)
        d.txt(center-83, bottom-h-31, 166, 29, f'{value:,.2f}{suffix}', 20, d.I, True, 'c')
        d.txt(center-83, bottom+4, 166, 30, label, 17, d.I, False, 'c')
    d.txt(left, 418, 350, 37, effect, 23, d.A, True, 'c')


def main():
    miss, dram = zip(*measurements())
    title = '同時実行でL2ミス率が上がり、DRAM読出量は逐次実行の' + f'{dram[1]/dram[0]:.2f}倍'
    d.OUT = Path('../../../paper/gc_p15_l2_dram')
    d.pages.clear()
    d.pages.append(dict(section='関連研究', title=title, shapes=[], notes=(
        'P15の②と③の比較。H100 PCIeで各114ブロックの独立したコピーを実行した。'
        'どちらもGCでAに56 SM、Bに58 SMを割り当てた。L2読出ミス率はA・Bを合わせた'
        '読出ミス数を読出ヒット数とミス数の合計で割った値。DRAM読出量はA・Bの合計。'
        '各指標について測定3回の中央値を使用。\n' + str(data / 'counters.csv'))))
    d.box(0, 0, 960, 540, d.PAPER)
    d.box(0, 0, 960, 4, d.N)
    d.box(0, 4, 960, 4, d.RED)
    d.txt(41, 23, 878, 44, title, 26, d.N, True)
    d.box(42, 76, 112, 3, d.RED)
    d.txt(42, 85, 876, 29, 'H100 PCIe　｜　GCで A に56 SM、B に58 SMを割当て　｜　各16 MiBの入力を32回コピー', 16, d.I)
    chart(42, 'L2読出ミス率（%）', f'{miss[1]-miss[0]:.2f} ポイント上昇', miss, range(0, 101, 20), '%')
    chart(498, 'DRAM読出量（MiB）', f'逐次実行の {dram[1]/dram[0]:.2f} 倍', dram, range(0, 1201, 300), '')
    d.box(42, 466, 876, 1, d.L)
    d.txt(42, 473, 876, 28, '逐次実行では入出力が各32 MiBで共有L2（50 MiB）に収まり、同時実行では合計64 MiBで容量を超える。', 16, d.I)
    d.txt(42, 504, 876, 24, '両指標とも A と B を合わせて測定　｜　Nsight Compute 各3回の中央値　｜　ミス率 ＝ 100% − ヒット率', 13, d.G)
    d.render_pptx()
    doc = d.render_pdf()
    doc[0].get_pixmap(matrix=d.pymupdf.Matrix(2, 2)).save(str(d.OUT.with_suffix('.png')))


if __name__ == '__main__':
    main()
