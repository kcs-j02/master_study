from PIL import Image
from pathlib import Path
import sys,struct
root=Path(sys.argv[1])
with Image.open(root/'Samples/2_Concepts_and_Techniques/boxFilter/data/teapot1024.ppm') as im, (root/'teapot.bin').open('wb') as f:
    assert im.size==(1024,1024)
    for i in range(24):
        f.write(struct.pack('<II',*im.size))
        f.write(im.convert('L').tobytes())
        f.write(im.convert('RGBA').tobytes())
