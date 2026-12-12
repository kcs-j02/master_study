"""Retrieve pinned reference sources and public test inputs outside the repository."""
import concurrent.futures as cf
import hashlib
from pathlib import Path
import subprocess
import sys
root=Path(sys.argv[1]).resolve()
revision='db3eea23946bca2e90a75eca2b5b3e07158a9e11'
here=Path(__file__).resolve().parent

def fetch(item):
    path, url, sha=item
    dest=root/path
    dest.parent.mkdir(parents=True,exist_ok=True)
    if not dest.exists():
        data=subprocess.check_output(['curl','-fLsS','--max-time','40','--retry','2',url])
    else:
        data=dest.read_bytes()
    if sha:
        assert hashlib.sha1(f'blob {len(data)}\0'.encode()+data).hexdigest()==sha,path
    else:
        assert data[:8]==b'\x89PNG\r\n\x1a\n',path
    if not dest.exists():dest.write_bytes(data)
    return hashlib.sha256(data).hexdigest()+'  '+path

items=[]
for line in (here/'manifest.txt').read_text().splitlines():
    sha,p=line.split()
    items.append((p,'https://raw.githubusercontent.com/NVIDIA/cuda-samples/'+revision+'/'+p,sha))
for index in range(1,25):
    p=f'kodak/kodim{index:02d}.png'
    items.append((p,'https://r0k.us/graphics/kodak/'+p,None))
with cf.ThreadPoolExecutor(6) as pool:
    results=list(pool.map(fetch,items))
expected=(here/'inputs.sha256').read_text().splitlines()
if results!=expected: raise ValueError('input SHA-256 differs from benchmark manifest')
(root/'inputs.sha256').write_text('\n'.join(results)+'\n')
print('verified',len(results),'files')
