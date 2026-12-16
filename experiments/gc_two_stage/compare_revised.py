"""Extra paired placement trial on the common HLFNET-selected GC for each input.
Usage: python3 compare_revised.py NEW_BINARY_DIR NEW_RESULT_DIR
"""
import sys,os,csv,subprocess
from pathlib import Path
from check_default import root,binary,commands,run,rows
out=Path(sys.argv[2]).resolve()
out.mkdir(parents=True,exist_ok=True)
assert not (out/'time.csv').exists()
binary.mkdir(exist_ok=True,parents=True)
h=(root/'archive/bench.cuh').read_text()
h=h.replace('#include "policy.hpp"', '#include "nimble.hpp"\n#include "../../gc_l2_study/applications/hybrid/streams.cuh"\n#include "../../gc_l2_study/applications/shared_gc/revised.cuh"')
i=h.index('    bool normal=')
j=h.index('            auto key=',i)
h=h[:i]+'''    V lanes(tasks.size());
    for(auto s:daginfo.make("hlf",share))lanes[s.task]=s.stream;
    const int sm=shared_gc::revised(shared_gc::describe(tasks,lanes),info.sm.smCount,info.sm.smCoscheduledAlignment);
    for(std::string policy:{"hlf","proposed","parent","nimble","scf","rank","hlf_shared","edge"}){
        auto z=policy=="nimble"?stage::nimble(daginfo):daginfo.make(policy,share);
        auto plan=daginfo.key(z);
        {
'''+h[j:]
h=h[:h.index('    }else{\n        // Do not profile')]+'    }\n}\n'
h=h.replace('if(normal){','if(mode!="time"){').replace('rng(80719)','rng(415950)')
(binary/'bench.cuh').write_text(h)
src=(root/'build.py').read_text().replace("else:source=here/(name+'.cu')","""else:
        source=out/(name+'.cu')
        source.write_text((here/source.name).read_text())""")
src=src.replace('here=Path(__file__).resolve().parent',f'here=Path({str(root)!r})')
(binary/'compile.py').write_text(src)
subprocess.run([sys.executable,binary/'compile.py'],env=dict(os.environ,TWO_BIN=str(binary)),check=True)
expected={r['job']:r['revised_sm'] for r in rows('timing_check.csv') if r['method']=='hlf'}
plans=['job,method,sm,source,k,ab,bc,steps']
for cmd in commands('plan'):plans.extend(run(cmd)[0])
plan=list(csv.DictReader(plans))
assert len(plan)==63*8 and all(r['sm']==expected[r['job']] for r in plan)
(out/'plans.csv').write_text('\n'.join(plans)+'\n')
times=['job,source,trial,ms']
verified=[]
for cmd in commands('time'):
    t,v=run(cmd)
    times.extend(t)
    verified.extend(s for s in v if s.startswith('verified,'))
keys={(r['job'],r['source']) for r in plan}
assert set(verified)=={f'verified,{j},{s}' for j,s in keys}
assert len(times)==1+len(keys)*51
(out/'verified.log').write_text('\n'.join(verified)+'\n')
(out/'time.csv').write_text('\n'.join(times)+'\n')
print(len(keys),'verified placements,',len(times)-1,'measurements')
