"""Convert public inputs into local binary buffers. Only aggregate metadata is published."""
import argparse
import csv
import gzip
import io
import json
import zipfile
from pathlib import Path
import numpy as np
from PIL import Image

def write(path, header, arrays):
    with path.open('wb') as f:
        np.asarray(header,dtype='<i4').tofile(f)
        for array in arrays:
            assert array.dtype in (np.dtype('float32'),np.dtype('int32'))
            np.ascontiguousarray(array).tofile(f)

def image(root):
    shapes=[]
    with zipfile.ZipFile(root/'div2k.zip') as archive:
        for i in range(8):
            name=f'DIV2K_valid_HR/{801+i:04d}.png'
            im=np.array(Image.open(io.BytesIO(archive.read(name))).convert('RGB'))
            h,w,_=im.shape
            # Keep all pixels. Zero borders isolate the planes of this 17-tap filter.
            pw=(w+127)//128*128
            ph=(h+16+63)//64*64
            x=np.zeros((3,ph,pw),dtype=np.float32)
            x[:,8:h+8,:w]=im.transpose(2,0,1)/np.float32(255)
            write(root/f'image-{i}.bin',[pw,3*ph,w,h],[x])
            shapes.append([name,w,h,pw,ph])
    return shapes

def graph(root,archive='google.gz',name='graph',expected=(875713,5105039)):
    with gzip.open(root/archive) as f:
        edges=np.loadtxt(f,dtype=np.int32)
    vertices,ids=np.unique(edges.reshape(-1),return_inverse=True)
    n=len(vertices)
    assert (n,len(edges))==expected, (name,n,len(edges))
    u,v=ids.reshape(-1,2).T
    def csr(i,j):
        offsets=np.zeros(n+1,dtype=np.int32)
        offsets[1:]=np.bincount(i,minlength=n).cumsum()
        return offsets,j[np.argsort(i,kind='stable')].astype(np.int32)
    r,c=csr(u,v)
    s,t=csr(v,u)
    write(root/f'{name}-0.bin',[n,len(edges),0,0],[r,c,s,t,np.diff(r).astype('f'),np.diff(s).astype('f')])
    return [n,len(edges)]

def movie(root):
    with zipfile.ZipFile(root/'ml-20m.zip') as z:
        with z.open('ml-20m/genome-scores.csv') as f:
            movie,tag,score=np.loadtxt(f,skiprows=1,delimiter=',',unpack=True)
        movie_ids=np.unique(movie).astype(np.int32)
        assert np.all(movie.reshape(-1,1128)==movie_ids[:,None])
        assert np.all(tag.reshape(-1,1128)==np.arange(1,1129))
        features=score.astype('f').reshape(-1,1128)
        del movie,tag,score
        with z.open('ml-20m/ratings.csv') as f:
            users,films,times=np.loadtxt(f,skiprows=1,delimiter=',',usecols=(0,1,3),dtype=np.int32,unpack=True)
    lookup=np.full(max(movie_ids.max(),films.max())+1,-1,dtype=np.int32)
    lookup[movie_ids]=np.arange(len(movie_ids))
    ids=lookup[films]
    valid=ids>=0
    users,times,ids=users[valid],times[valid],ids[valid]
    order=np.lexsort((times,users))
    counts=np.bincount(users)
    eligible=np.flatnonzero(counts>=64)
    # Preserve individual histories. Select disjoint cohorts, ordered by user ID.
    assert len(eligible)>=4096*8
    ends=counts.cumsum()[eligible[:4096*8]]
    hist=ids[order[ends[:,None]+np.arange(-64,0)]]
    for i,x in enumerate(np.split(hist,8)):
        write(root/f'movie-{i}.bin',[len(x),len(movie_ids),1128,32],[features,x[:,32:],x[:,:32]])
    return dict(items=len(movie_ids),eligible_users=len(eligible),users=8*4096,ratings=int(valid.sum()))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('directory',type=Path)
    a=p.parse_args()
    for fn in (image,graph,movie):
        print(json.dumps({fn.__name__:fn(a.directory)}),flush=True)
