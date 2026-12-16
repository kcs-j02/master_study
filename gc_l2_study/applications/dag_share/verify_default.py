"""Match previous production plans to the specific measured variant for every input."""
import subprocess,sys
from pathlib import Path
from summarize import read
root=Path(sys.argv[1]).resolve()
plans={r['job']:r for r in read('fixed.csv') if r['policy']=='first'}
cmd=[str(root/'hybrid'),str(root)]
frozen=subprocess.check_output(cmd+[s for j in plans for s in (j,'hybrid-dag-freeze')],text=True)
assert frozen==Path('fixed.csv').read_text().split('\n',1)[1]
lines=subprocess.check_output(cmd+[s for j in plans for s in (j,'hybrid-dag-plan')],text=True).splitlines()
assert len(lines)==len(plans)
for row,expected in zip(lines,plans.values()):
    j,*details=row.split(',')
    d=dict(x.split('=',1) for x in details)
    assert j==expected['job'] and d['lanes']==expected['lanes'] and d['workers']==expected['sm']
    assert d['main']=='shared' and d['shared_chain']=='0'
print(f'All {len(lines)} previous production plans match the measured first variant.')
