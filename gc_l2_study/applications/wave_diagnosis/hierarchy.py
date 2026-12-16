"""Independent cache path run. Only global loads at L1 and reads from TEX at L2."""
from analyze import *
def cache(partial=False):
    by=defaultdict(dict)
    for f in sorted(Path('raw').glob('*_cache.csv')):
        for r in read(f):
            j,m,i=r['job'],r['source'],int(r['i'])
            h,l,rh,rl,ah,al,b,n=[int(v) for v in list(r.values())[3:]]
            assert i not in by[j,m]
            by[j,m][i]=dict(l1_hit_M=h/1e6,l1_miss_M=l/1e6,l1_requests_M=(h+l)/1e6,
                             l1_pct=100*h/(h+l),l2tex_hit_M=rh/1e6,l2tex_miss_M=rl/1e6,
                             l2tex_pct=100*rh/(rh+rl),l2_pct=100*ah/(ah+al),read_MB=b/1e6)
    info={}
    for r in read('plans.csv'):
        j,m=r['job'],r['method']
        if m not in ('new','pool','half','off','matched','swap','old'):continue
        if (j,r['source']) not in by:continue
        p=by[j,r['source']]
        assert set(p)=={0,1,2}
        info[j,m]=dict(job=j,method=m,source=r['source'],**{k:st.median(v[k] for v in p.values()) for k in p[0]})
    if not partial:
        assert len(info)==23*7
        save('hierarchy.csv',list(info.values()))
    ct=[j for j,m in info if m=='new' and j[:2] in ('wh','tm','tl') and j!='wh_g']
    if not partial:assert len(ct)==18
    groups=[]
    for m in ('off','half','swap','pool','new'):
        z=dict(method=m,n=len(ct))
        if not ct:continue
        for k in list(info[ct[0],m])[3:]:
            z[k]=st.mean(info[j,m][k] for j in ct)
        groups.append(z)
        print(m,*[round(x,3) for x in list(z.values())[1:]])
    if not partial:save('hierarchy_ct2.csv',groups)
    return info
if __name__=='__main__':cache('--partial' in sys.argv)
