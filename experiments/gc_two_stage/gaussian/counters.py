from pathlib import Path
import sys
import subprocess as sp,csv,os
out=Path('../../../results/gc_two_stage/gaussian')
exe=Path(os.getenv('TWO_BIN','/tmp/gctwo'))/'kodak'
data=Path(os.getenv('SAMPLES','/tmp/edge_public'))/'kodak.bin'
metrics='lts__t_sectors_lookup_hit lts__t_sectors_lookup_miss dram__bytes_read dram__bytes_write gpu__time_duration sm__ctas_launched sm__cycles_active sm__cycles_elapsed smsp__inst_executed smsp__issue_active smsp__warps_active'.split()
metrics+=['smsp__warps_issue_stalled_'+s for s in 'long_scoreboard wait short_scoreboard not_selected math_pipe_throttle'.split()]
prefix="ncu"
if "ops" in sys.argv:
    prefix="ops"
    metrics=metrics[:4]+[f'lts__t_sectors_{src}op_{op}_lookup_{kind}' for src in ('','srcunit_tex_') for op in ('read','write') for kind in ('hit','miss')]+['smsp__warps_active','smsp__warps_eligible','smsp__warps_issue_stalled_long_scoreboard','smsp__cycles_active','smsp__issue_active']
flags='ncu --replay-mode app-range --clock-control none --cache-control none --csv --page raw --print-units base --metrics'.split()
for run in range(4):
    fn=out/f'{prefix}{run}.csv'
    if fn.exists():continue
    p=sp.run(flags+[','.join(k+'.sum' for k in metrics),exe,'gaussian','profile',data],capture_output=True,text=True)
    Path('/tmp/ga_ncu.log').write_text(p.stdout+p.stderr)
    p.check_returncode()
    lines=p.stdout.splitlines()
    rows=list(csv.DictReader(x for x in lines if x.startswith('"')))[1:]
    labels=[x for x in lines if x.startswith('gaussian,')]
    n=len(rows)
    print(run,n,len(labels),flush=True)
    assert labels and n==12 and labels==labels[:n]*(len(labels)//n)
    assert set(labels)=={f'gaussian,{m},{i}' for m in ('edge0','edge56','hlf0','hlf56') for i in range(3)}
    lines=['job,plan,rep,'+','.join(metrics)]
    for i,row in enumerate(rows):
        assert row['Kernel Name']=='range' and int(row['ID'])==i
        values=[row.get(k+'.sum','?') for k in metrics]
        if i==0: print(list(zip(metrics,values)),flush=True)
        lines.append(labels[i]+','+','.join(str(int(x)) for x in values))
    fn.write_text('\n'.join(lines)+'\n')
