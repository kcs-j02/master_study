import hashlib
import sys
from concurrent.futures import ThreadPoolExecutor
import subprocess
from pathlib import Path
here=Path(__file__).resolve().parent
root=Path(sys.argv[1])
base='https://raw.githubusercontent.com/NVIDIA/cuda-samples/db3eea23946bca2e90a75eca2b5b3e07158a9e11/'
def fetch(line):
    sha,p=line.split()
    dest=root/p
    dest.parent.mkdir(parents=True,exist_ok=True)
    data=dest.read_bytes() if dest.exists() else subprocess.check_output(['curl','-fLsS','--retry','2','--max-time','35',base+p])
    if hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()!=sha:raise ValueError(p)
    if not dest.exists():dest.write_bytes(data)
with ThreadPoolExecutor(5) as pool:
    files=list(pool.map(fetch,(here/'manifest.txt').read_text().splitlines()))
print(len(files),'files verified')
