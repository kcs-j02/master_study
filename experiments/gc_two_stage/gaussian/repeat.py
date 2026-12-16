"""Replicate all original methods with the unchanged executable, one process per block."""
from pathlib import Path
import csv,subprocess,hashlib,os
out=Path('../../../results/gc_two_stage/gaussian')
out.mkdir(parents=True,exist_ok=True)
exe=Path(os.getenv('TWO_BIN','/tmp/gctwo'))/'kodak'
data=Path(os.getenv('SAMPLES','/tmp/edge_public'))/'kodak.bin'
def checked(p):
    assert hashlib.sha256(p.read_bytes()).hexdigest() in (out.parent/'fixed.sha256').read_text()
checked(exe);checked(data)
for i in range(12):
    file=out/f'run{i:02d}.csv'
    if file.is_file():continue
    proc=subprocess.run([exe,'gaussian','time',data],check=True,text=True,capture_output=True)
    assert len(proc.stdout.splitlines())==51*7
    assert proc.stderr.count('verified,gaussian,')==7
    file.write_text(proc.stdout)
    print(i,flush=True)
