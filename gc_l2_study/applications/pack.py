"""Pack raw data only after verifying the complete log set with summary.py."""
import zipfile
from pathlib import Path
from summary import apps,parts,main
main()
if not Path('wh_a_times.csv').exists():raise SystemExit('No new data')
files=[Path(f'{t}_{s}{suffix}') for t in apps for s in parts for suffix in ('.log','_plans.csv','_times.csv')]
files.extend(sorted(Path('.').glob('prof[123]/*.csv')))
assert len(files)==696
with zipfile.ZipFile('measurements.zip','x',compression=zipfile.ZIP_DEFLATED) as z:
    for f in files:z.write(f)
with zipfile.ZipFile('measurements.zip') as z:
    for f in files:assert f.read_bytes()==z.read(str(f))
