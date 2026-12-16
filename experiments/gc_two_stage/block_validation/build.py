"""Build isolated variants without changing the original scheduler."""
import sys,os,subprocess
from pathlib import Path
here=Path(__file__).resolve().parent
root=here.parent
out=Path(sys.argv[1]).resolve()
out.mkdir(parents=True,exist_ok=True)
h=(root/'archive/bench.cuh').read_text()
h=h.replace('namespace stage {','#include "blocks.cuh"\nnamespace stage {',1)
h=h.replace('{"serial","parent","hlf","scf","rank","aux_first","edge","hlf_shared","proposed"}','{"serial","hlf","proposed"}')
a=h.index('        for(int sm:')
b=h.index('            auto key=',a)
h=h[:a]+'''        if(mode=="plan" && policy!="serial"){
            const auto layers=block_width::capture(tasks,daginfo,z);
            auto choice=block_width::choose(layers,half,info.sm.smCoscheduledAlignment,info.sm.smCount);
            std::cerr<<"choice,"<<job<<','<<policy<<','<<choice.tail<<','<<choice.guard<<'\\n';
            for(auto &item:layers)
                std::cerr<<"layer,"<<job<<','<<policy<<','<<item.first.first<<','<<item.first.second<<','<<item.second.total<<','<<item.second.aux<<'\\n';
        }
        for(int sm:{0,48,half,64}){
            if(sm && policy=="serial")continue;
            if(normal && sm!=(policy=="serial"?0:half))continue;
'''+h[b:]
a=h.index('                bool wanted=false;')
b=h.index('                for(int a=0;',a)
h=h[:a]+'''                if(r->name=="serial0")continue;
'''+h[b:]
repeat=os.getenv('GC_REPEAT')=='1'
if os.getenv('GC_FRONTIER')=='1':
    # Full validation grid, including counters for the single-stream baseline.
    # Keep the production two-candidate decision separate from this sweep.
    repeat=True
    h=h.replace('{"serial","hlf","proposed"}','{"serial","hlf"}')
    h=h.replace('for(int sm:{0,48,half,64})','for(int sm=0;sm<=112;sm+=8)')
    h=h.replace('if(r->name=="serial0")continue;','')
    h=h.replace('rng(80719)','rng(251214)')
    # The explicit-group API rejects a two-SM remainder on this H100.
    # Only the 112-SM arm uses the count API. Verify the attached stream as usual.
    streams=(root.parents[1]/'gc_l2_study/applications/hybrid/streams.cuh').read_text()
    streams=streams.replace('../../gc_streams.cuh','gc_streams.cuh')
    split='else OK(cuDevSmResourceSplit('
    assert streams.count(split)==1
    streams=streams.replace(split,'''else if(sm.size()==1 && sm.front()==112){
            unsigned n=1;
            OK(cuDevSmResourceSplitByCount(parts.data(),&n,&full,&rest,0,112));
            if(n!=1 || parts[0].sm.smCount!=112)throw std::logic_error("112 SM split");
        }
        '''+split)
    if os.getenv('GC_ROUNDS')=='1':
        # Negative IDs denote disjoint main/auxiliary partitions. The
        # remainder must be at least 8 SMs, so the maximum here is 104.
        streams=streams.replace('    void create(const Sizes& sm){',
            (root/'rounds/disjoint.inc').read_text()+'    void create(const Sizes& sm){')
        streams=streams.replace('OK(cudaStreamDestroy(main));OK(cudaEventDestroy(begin));',
            'OK(cudaStreamDestroy(main));if(main_gc)OK(cuGreenCtxDestroy(main_gc));OK(cudaEventDestroy(begin));')
        h=h.replace('pool.create(sm?V{sm}:V{});','if(sm<0)pool.split_static(-sm);else pool.create(sm?V{sm}:V{});')
        h=h.replace('for(int sm=0;sm<=112;sm+=8)','for(int sm=-104;sm<=112;sm+=8)')
        h=h.replace('if(runs.empty())', (root/'rounds/profile.inc').read_text()+'if(runs.empty())')
        h=h.replace('rng(251214)','rng(614125)')
    (out/'sweep_streams.cuh').write_text(streams)
    h=h.replace('../../gc_l2_study/applications/hybrid/streams.cuh','sweep_streams.cuh')
h=h.replace('rng(80719)','rng(139003)' if repeat else 'rng(91731)')
if repeat:
    h=h.replace('#include "blocks.cuh"','#include "revised.cuh"').replace('<<choice.guard','<<block_width::revised(layers,half,info.sm.smCoscheduledAlignment,info.sm.smCount)')
    (out/'revised.cuh').write_text((here/'revised.cuh').read_text())
(out/'bench.cuh').write_text(h)
(out/'blocks.cuh').write_text((here/'blocks.cuh').read_text())
# Preserve original paths for relative includes in hand-written .cu sources.
src=(root/'build.py').read_text().replace("else:source=here/(name+'.cu')","""else:
        source=out/(name+'.cu')
        source.write_text((here/source.name).read_text())""")
src=src.replace('here=Path(__file__).resolve().parent',f'here=Path({str(root)!r})')
(out/'compile.py').write_text(src)
subprocess.run([sys.executable,out/'compile.py',*(sys.argv[2:] or ['llm','ct','ncc','opt','kodak','bag','sparse'])],env=dict(os.environ,TWO_BIN=str(out)),check=True)
