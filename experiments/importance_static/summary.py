"""One observation per evaluation input, independent of the number of repeats."""
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path
from statistics import mean

from plan import pick
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scheduler_comparison'))
from analyze import paired_test, write_csv


def summarize(folder):
    record=json.loads((folder/'plans.json').read_text())
    calibration=defaultdict(dict)
    with (folder/'calibration.csv').open() as f:
        for r in csv.DictReader(f):
            key=(r['graph'],int(r['blocks']),r['policy'])
            calibration[key][int(r['sm'])]=json.loads(r['samples_ms'])
    for plan in record['plans']:
        assert plan['sm']==pick(plan,calibration[plan['graph'],plan['blocks'],plan['policy']])
    observations=defaultdict(lambda:defaultdict(dict))
    with (folder/'evaluation.csv').open() as f:
        for r in csv.DictReader(f):
            items=observations[r['graph'],r['blocks']][r['method']]
            seed=int(r['seed'])
            assert seed!=record['calibration_seed'] and seed not in items
            values=json.loads(r['samples_ms'])
            assert len(values)==30 and mean(values)==float(r['mean_ms'])
            items[seed]=float(r['mean_ms'])
    results=[]
    for (graph,blocks), cases in sorted(observations.items()):
        seeds=sorted(cases['auto'])
        auto=[cases['auto'][s] for s in seeds]
        for method in sorted(cases):
            if method=='auto': continue
            assert sorted(cases[method])==seeds
            other=[cases[method][s] for s in seeds]
            saving,_,p,low,high=paired_test(other,auto)
            results.append(dict(graph=graph,blocks=blocks,baseline=method,n=len(seeds),
                                baseline_ms=mean(other),auto_ms=mean(auto),saving_ms=saving,
                                saving_pct=100*saving/mean(other),low_ms=low,high_ms=high,p=p))
            print(graph,blocks,method,*(round(x,5) for x in (mean(other),mean(auto),100*saving/mean(other),low,high)))
    write_csv(folder/'summary.csv',results)

if __name__=='__main__':
    summarize(Path(sys.argv[1]))
