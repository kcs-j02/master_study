"""Verify all widths and the main chart and table against raw data and check the rendered deck. Optional argument: previous PDF."""
import sys
from functools import lru_cache
from pathlib import Path
from collections import defaultdict,Counter
import pymupdf, csv,statistics as st,base64,html,re,zipfile,xml.etree.ElementTree as ET,math
root=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from method_cases import summarize as paired
index_page=54
chart_page=25
total=index_page+2*len(paired.methods)
data=root/'results/gc_two_stage'
src=data/'block_validation'
def read(path):return list(csv.DictReader(path.open()))
L=defaultdict(list)
for r in read(src/'repeat/layers.csv'):
    L[r['job'],r['method']].append(tuple(int(r[k]) for k in ['aux_blocks','total_blocks','resident']))
def sm(j,m):
    def rounds(w):
        return sum(max(math.ceil(a/(r*w)),math.ceil(b/(r*114))) for a,b,r in L[j,m])
    return 64 if rounds(64)<rounds(56) else 56
raw=defaultdict(list)
for path in (src/'repeat').glob('*_time.csv'):
    for j,m,i,v in csv.reader(path.open()):raw[j,m].append(float(v)*1000)
def sources(s):return {(r['job'],r['method'],int(r['sm'])):(r['job'],r['source']) for r in read(s/'plans.csv')}
initial=sources(src); test=sources(src/'repeat')
profiles=defaultdict(list)
for path in src.glob('*_profile.csv'):
    for j,m,i,h,k,b in csv.reader(path.open()):
        profiles[j,m].append((100*int(h)/(int(h)+int(k)),int(b)/1e6))
p=root/'paper/gc_summary_slides.pdf'
d=pymupdf.open(p)
old=pymupdf.open(sys.argv[1]) if len(sys.argv)>1 else None
pt=zipfile.ZipFile(p.with_suffix('.pptx'))
assert pt.testzip() is None and len(d)==len(d.get_toc())==total
@lru_cache(None)
def slide(z,n):
    return ''.join(ET.fromstring(z.read(f'ppt/slides/slide{n}.xml')).itertext())
rows=read(data/'adopted/cases.csv')
assert len(rows)==63
expected=[]
chart_text,table_text=d[chart_page-1].get_text(),d[chart_page].get_text()
pairs={r['job']:r for r in read(data/'adopted/scheduler_pairs.csv')}
assert len(pairs)==63
assert '課題1 / 既存手法' in slide(pt,7)
assert len(d[6].get_links())==4
for method in ('STM','Themis','SPSRR','PD-Flow'):
    assert method in slide(pt,7) and method in d[6].get_text()
for r in rows:
    j=r['job']
    w=sm(j,'hlf')
    assert w==int(r['sm'])==sm(j,'proposed')
    for k,m,u in [('serial_us','serial',0),('base_us','hlf',0),('fixed_us','hlf',56),('test_us','hlf',w)]:
        a=raw[test[j,m,u]]
        assert len(a)==51 and math.isclose(st.median(a),float(r[k]))
    for k,u in [('base',0),('fixed',56),('test',w)]:
        a=profiles[initial[j,'hlf',u]]
        assert len(a)==3
        l,b=map(st.median,zip(*a))
        assert math.isclose(l,float(r[k+'_l2'])) and math.isclose(b,float(r[k+'_mb']))
    if int(r['shown_on_p9']):
        assert int(r['eligible'])==1
        r=pairs[j]
        for m,key in [('hlf','base'),('proposed','test')]:
            u=0 if m=='hlf' else w
            assert math.isclose(st.median(raw[test[j,m,u]]),float(r[key+'_us']))
            l,b=map(st.median,zip(*profiles[initial[j,m,u]]))
            assert math.isclose(l,float(r[key+'_l2'])) and math.isclose(b,float(r[key+'_mb']))
        expected.extend(f"{float(r['serial_us'])/float(r[k]):.3f}" for k in ['serial_us','base_us','test_us'])
        values=[f'{float(r[k]):.2f}' for k in ('base_l2','test_l2','l2_change_pt','dram_saving_pct','overall_pct')]+[f'{float(r[k])/1000:.4f}' for k in ('base_us','test_us')]
        for v in values:
            v=v.replace('-','−')
            assert v in slide(pt,chart_page+1) and v in table_text,v
assert sum(int(r['eligible']) for r in rows)==28 and len(expected)==21
for value,n in Counter(expected).items():assert chart_text.count(value)==slide(pt,chart_page).count(value)==n
print('63 inputs verified against raw counts, trial medians and NCU. Chart 21 values, table 49 values OK.')
toc=[('背景',3),('関連研究',4),('提案手法',11),('評価',14),('まとめ',35)]
assert d.get_toc()[1][1]=='目次'
assert [link['page']+1 for link in d[1].get_links()]==[n for _,n in toc]
viewer=p.with_suffix('.html').read_text()
assert re.findall(r'<a href="#(\d+)" aria-label="([^"]+)"',viewer)==[(str(n),title) for title,n in toc]
rels={r.get('Id'):r.get('Target') for r in ET.fromstring(pt.read('ppt/slides/_rels/slide2.xml.rels'))}
links={}
for shape in ET.fromstring(pt.read('ppt/slides/slide2.xml')).findall('.//{*}sp'):
    link=shape.find('.//{*}hlinkClick')
    if link is not None:
        links[''.join(shape.itertext())]=rels[link.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id')]
for title,n in toc:
    assert title in d.get_toc()[n-1][1]
    assert links[title]==links[f'P{n}']==f'slide{n}.xml'
print('Five section links verified in PDF, HTML and PPTX.')
htmls=re.findall('<img alt="([^"]+)" src="data:image/png;base64,([^"]+)"',viewer)
assert len(htmls)==total
appendix=pymupdf.open(p.with_name('gc_method_cases.pdf'))
assert len(appendix)==total-index_page+1
assert sorted(l['page'] for l in d[index_page-1].get_links())==list(range(index_page,total))
assert sorted(l['page'] for l in appendix[0].get_links())==list(range(1,total-index_page+1))
paired_data=paired.collect(paired.directory)
with (paired.directory/'pairs.csv').open() as fp:
    assert list(csv.DictReader(fp))==[{k:str(v) for k,v in row.items()} for row in paired_data]
for i,(m,title) in enumerate(paired.methods.items()):
    chart=index_page+1+i*2
    group=[r for r in paired_data if r['method']==m]
    expected=Counter(f"{r[k]:.3f}" for r in group for k in ['serial_speedup','base_speedup','test_speedup'])
    for n in (chart,chart+1):
        assert d[n-1].get_pixmap().digest==appendix[n-index_page].get_pixmap().digest
        for contents in [slide(pt,n),d[n-1].get_text()]:
            assert title in contents.replace(" ",""),(n,title)
            if n==chart:
                for key,count in expected.items():assert contents.count(key)==count,(n,key,count)
            else:
                for r in group:
                    for k in ['base_l2','test_l2','l2_change_pt','dram_saving_pct','gc_saving_pct','base_us','test_us']:
                        v=(f"{r[k]/1000:.4f}" if k.endswith('_us') else f"{r[k]:.2f}").replace('-','−')
                        assert v in contents,(n,k,v)
print('All additional chart and table values, standalone pages and PDF links verified.')
for n in range(1,total+1):
    s=slide(pt,n)
    entries=ET.fromstring(pt.read(f'ppt/slides/slide{n}.xml')).findall('.//{http://schemas.openxmlformats.org/drawingml/2006/main}t')
    assert str(n) in [entry.text for entry in entries[:3]],n
    assert d.get_toc()[n-1][1]==html.unescape(htmls[n-1][0])
    if old and n in (1,3,5,6):
        prev=n-1 if len(old)==total or n==1 else n-2
        area=pymupdf.Rect(0,0,960,504)
        assert old[prev].get_pixmap(clip=area).digest==d[n-1].get_pixmap(clip=area).digest,n
    assert ('付録' in entries[0].text)==(n>=36),n
    assert ('再現実験' in entries[0].text)==(42<=n<index_page),n
    assert d[n-1].get_pixmap(matrix=pymupdf.Matrix(2,2)).digest==pymupdf.Pixmap(base64.b64decode(htmls[n-1][1])).digest,n
assert (root/'paper/gc_application_times.png').read_bytes()==base64.b64decode(htmls[chart_page-1][1])
print(total,'pages, PDF = HTML. Chart preview exact.')
