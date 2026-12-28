"""The woodland of the page for the engine, which cannot read pictures: python tools/build_cover.py

Reads the red channel of race/assets/wood.webp (cover with trees, 5 m a point, on the grid of terrain.bin; tools/build_forest.py) and writes to race/assets/cover.bin where trees stand:
two integers, width and height, then one bit a point, packed. A point counts as woodland from a cover of .435 on, where the page has painted half of the forest floor. Needs Pillow. Run it again whenever wood.webp has changed; test_land.py notices when it was forgotten and Pillow is there."""
import struct,sys,zlib
from pathlib import Path
import numpy as np
from PIL import Image
A=Path(__file__).resolve().parents[1]/'loop_transformer/race/assets'
c=np.asarray(Image.open(sys.argv[1] if len(sys.argv)>1 else A/'wood.webp').convert('RGB'))[...,0]
data=struct.pack('<2i',c.shape[1],c.shape[0])+zlib.compress(np.packbits(c>.435*255).tobytes(),9)
(A/'cover.bin').write_bytes(data);print(c.shape,len(data),'wooded %.0f %%'%(100*(c>111).mean()))
