"""Decode the public Kodak inputs once, retaining orientation and resolution."""
from pathlib import Path
import struct, sys
from PIL import Image
root=Path(sys.argv[1])
with (root/'kodak.bin').open('wb') as out:
    for i in range(1,25):
        with Image.open(root/'kodak'/f'kodim{i:02d}.png') as im:
            assert sorted(im.size)==[512,768]
            out.write(struct.pack('<II',*im.size))
            out.write(im.convert('L').tobytes())
            out.write(im.convert('RGBA').tobytes())
