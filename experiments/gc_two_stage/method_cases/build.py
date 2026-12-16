"""Build the seven-case paired experiment with the same kernels as the main slides."""
from pathlib import Path
import os,sys,subprocess
root=Path(__file__).resolve().parents[1]
out=Path(sys.argv[1]).resolve()
out.mkdir(exist_ok=True,parents=True)
# Reuse the project scheduler, replacing only the duration model. Record its
# actual assignment order (the result map by itself loses that information).
cpu=(root.parent/'scheduler_comparison/scheduler_algorithms.hpp').read_text()
cpu=cpu.replace("namespace scheduler_comparison {","namespace unit_comparison {")
cpu=cpu[:cpu.index('inline constexpr int sm_unit')]+'}\n'
cpu=cpu.replace('#include "../../proposed_method/', '#include "proposed_method/')
cpu=cpu.replace('#include "proposed_method/04_execution_configuration_selection.hpp"','')
cpu=cpu[:cpu.index('  return estimate_task_proc_time_on_stream')]+'  return 1.0;\n'+cpu[cpu.index('}\n\ninline double average_duration'):]
cpu=cpu.replace('inline StreamScheduleResult schedule(', 'inline StreamScheduleResult schedule(std::vector<int>& order,')
cpu=cpu.replace('    result.task_stream.emplace(task_id, best_stream);','    order.push_back(task_id);\n    result.task_stream.emplace(task_id, best_stream);')
(out/'unit_cost.hpp').write_text(cpu)
h=(root/'archive/bench.cuh').read_text().replace('#include "policy.hpp"','#include "nimble.hpp"')
h=h.replace('#include <iostream>','#include "../../gc_l2_study/applications/shared_gc/revised.cuh"\n#include "unit_cost.hpp"\n#include <iostream>')
i=h.index('    bool normal=')
j=h.index('            auto key=',i)
h=h[:i]+'''    for(std::string policy:{"serial","hlf","parent","nimble","scf","rank","heft","peft","cpop","rr","hlf_shared","edge","proposed"}){
        Schedule z;
        if(policy=="nimble")z=stage::nimble(daginfo);
        else if(policy=="rr"){
            for(int u=0;u<int(g.size());++u)z.push_back({u,u%daginfo.width,0});
        }else if(policy=="heft"||policy=="peft"||policy=="cpop"){
            using Alg=unit_comparison::Algorithm;
            std::vector<TaskSpec> units(g.size());
            for(int u=0;u<int(g.size());++u){units[u].id=u;units[u].preds=g[u];units[u].proc_time=1;}
            V order;
            auto result=unit_comparison::schedule(order,units,V(daginfo.width,1),
                           policy=="heft"?Alg::Heft:policy=="peft"?Alg::Peft:Alg::Cpop);
            for(int u:order)z.push_back({u,result.task_stream.at(u),int(result.task_start_time.at(u))});
        }else z=daginfo.make(policy,share);
        auto plan=daginfo.key(z);
        V lanes(tasks.size());
        for(auto s:z)lanes[s.task]=s.stream;
        const int chosen=policy=="serial"?0:shared_gc::revised(shared_gc::describe(tasks,lanes),
                            info.sm.smCount,info.sm.smCoscheduledAlignment);
        for(int sm:{0,chosen}){
            if(!chosen && source.count("0_"+plan))continue;
'''+h[j:]
h=h[:h.index('    if(normal)')]+h[h.index('    std::mt19937 rng'):]
h=h.replace('rng(80719)','rng(135182)').replace('// Do not profile duplicate placements. Only controls needed for the two claims.','// Exclude the serial reference from NCU.')
h=h[:h.index('                bool wanted=')]+'''                if(r->name=="serial0")continue;
'''+h[h.index('                for(int a=0;'):]
(out/'bench.cuh').write_text(h)
src=(root/'build.py').read_text().replace("else:source=here/(name+'.cu')","""else:
        source=out/(name+'.cu')
        source.write_text((here/source.name).read_text())""")
src=src.replace('here=Path(__file__).resolve().parent',f'here=Path({str(root)!r})')
(out/'compile.py').write_text(src)
subprocess.run([sys.executable,out/'compile.py','sparse','ncc','ct','llm'],env=dict(os.environ,TWO_BIN=str(out)),check=True)
