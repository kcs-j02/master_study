"""Verify the reference artifacts and ensure kernel extraction is still byte exact."""
import sys,subprocess,tempfile,hashlib
from pathlib import Path
root=Path(sys.argv[1]).resolve()
manifest=Path('../sources.sha256').resolve()
subprocess.run(['sha256sum','--quiet','-c',str(manifest)],cwd=root,check=True)
with tempfile.TemporaryDirectory() as d:
    for name in ['ct','marian','llama']:
        (Path(d)/name).symlink_to(root/name,target_is_directory=True)
    subprocess.run([sys.executable,'../extract.py',d],check=True)
    assert (Path(d)/'kernels.cuh').read_bytes()==(root/'kernels.cuh').read_bytes()
for line in Path('../inputs.log').read_text().splitlines():
    assert hashlib.sha256((root/(line.split()[0]+'.bin')).read_bytes()).hexdigest()==line.split()[-1]
print(f'{len(manifest.read_text().splitlines())} source files, extracted CUDA kernels and 4 input tensors verified.')
