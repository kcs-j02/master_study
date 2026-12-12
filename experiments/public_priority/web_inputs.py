"""Prepare unmodified directed edge lists in the same CSR format as web-Google."""
from pathlib import Path
import sys
import csv
import numpy as np
from prepare import graph

WEB = {'Google':(875713,5105039), 'BerkStan':(685230,7600595),
       'Stanford':(281903,2312497), 'NotreDame':(325729,1497134)}

def prepare_web(root):
    writer=csv.writer(sys.stdout)
    writer.writerow(['name','nodes','edges','edges_per_node','max_out','max_in','link_id_MB'])
    for name,(n,m) in WEB.items():
        source='google.gz' if name=='Google' else f'web-{name}.txt.gz'
        graph(root,source,name,(n,m))
        with (root/f'{name}-0.bin').open('rb') as f:
            data=np.fromfile(f,dtype='<i4',offset=16)
        out_degree=np.diff(data[:n+1])
        in_degree=np.diff(data[n+1+m:2*(n+1)+m])
        writer.writerow([name,n,m,round(m/n,3),out_degree.max(),in_degree.max(),4*m/1e6])

if __name__=='__main__':
    prepare_web(Path(sys.argv[1]))
