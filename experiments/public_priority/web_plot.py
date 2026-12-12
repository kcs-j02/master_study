"""Compute speedups from unprofiled runs and plot them in the deck's chart style."""
from pathlib import Path
from statistics import mean
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from collect import N
from web_inputs import WEB

STYLES = [
    ("id", "ID順＋GC", "#647785", "//"),
    ("submit", "配置固定・B先＋GC", "#9aa7b0", "\\\\"),
    ("nogc", "重要度順・GCなし", "#5a6f9c", "xx"),
    ("rank", "重要度順＋GC", "#c65d21", ".."),
]


def read_time(root, name, mode):
    samples = []
    for i in range(N):
        log = root / 'timing' / f'{name}-{mode}-{i}.log'
        line, = [s for s in log.read_text().splitlines() if s.startswith('verified_ms,0,')]
        times = list(map(float, line.split(',')[2:]))
        assert len(times) == 30
        samples.append(mean(times))
    return mean(samples)


def plot(root, path, datasets=None):
    plt.rcParams.update({'font.family':'Noto Sans CJK JP', 'font.size':13, 'svg.hashsalt':'web-priority'})
    if datasets is None:
        datasets = [(root,g,'web-'+g) for g in WEB]
    x = np.arange(len(datasets))
    width = 0.19
    fig, ax = plt.subplots(figsize=(13,4.55))
    serial = np.array([read_time(folder,g,'serial') for folder,g,_ in datasets])
    for i,(mode,label,color,hatch) in enumerate(STYLES):
        times = np.array([read_time(folder,g,mode) for folder,g,_ in datasets])
        pos = x + (i-1.5)*width
        bars = ax.bar(pos,serial/times,width,label=label,color=color,hatch=hatch,
                      edgecolor='black',linewidth=.35,zorder=2)
        if len(datasets)<=4 or mode=='rank':
            ax.bar_label(bars,fmt='%.2f',fontsize=11,padding=2,
                         color='#a64b1b' if mode=='rank' else '#183044',
                         weight='bold' if mode=='rank' else 'normal')
        print(mode,'mean_ms',times.round(5),'time_change_pct',((times/serial-1)*100).round(3))
    ax.axhline(1,color='#555555',ls='--',lw=1.2,zorder=1)
    ax.set_ylabel('逐次実行比の高速化倍率（倍）')
    ax.set_xticks(x,[label for _,_,label in datasets])
    ax.set_ylim(0,1.21)
    ax.set_yticks(np.arange(0,1.21,.2))
    ax.grid(axis='y',color='#D9D9D9',linewidth=.7)
    ax.set_axisbelow(True)
    ax.legend(ncol=4,loc='lower center',bbox_to_anchor=(.5,1),frameon=False)
    fig.subplots_adjust(left=.075,right=.99,top=.83,bottom=.18 if len(datasets)>4 else .12)
    fig.savefig(path,metadata={'Date':None})


if __name__ == '__main__':
    plot(Path(sys.argv[1]),Path(sys.argv[2]))
