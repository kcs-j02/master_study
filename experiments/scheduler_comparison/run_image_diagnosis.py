"""Repeat Image Processing in fresh processes, as in measure_image_gc.py."""

import argparse
import csv
from pathlib import Path
import subprocess
import tempfile

from profile_image_waits import STG

SCENARIOS = ('original', 'unsharp_first', 'large_first', 'separate',
             'unsharp_first_hold_small', 'large_first_hold_small')
MODES = ('shared', 'partitioned')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('binary', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--pairs', type=int, default=12)
    parser.add_argument('--contiguous', type=Path, help='also test a build with STG_BLUR_CONTIGUOUS')
    parser.add_argument('--scenarios', nargs='+', choices=SCENARIOS, default=SCENARIOS)
    args = parser.parse_args()
    if args.pairs < 2 or len(set(args.scenarios)) != len(args.scenarios):
        parser.error('need at least two pairs and distinct scenarios')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    builds = [('original', args.binary)]
    if args.contiguous:
        builds.append(('contiguous', args.contiguous))
    with tempfile.TemporaryDirectory() as folder, args.output.open('x', newline='') as handle:
        path = Path(folder) / 'run.csv'
        writer = None
        for pair in range(1, args.pairs + 1):
            modes = MODES if pair % 2 else MODES[::-1]
            shift = pair % len(args.scenarios)
            conditions = [(scenario, layout, binary)
                          for scenario in args.scenarios[shift:] + args.scenarios[:shift]
                          for layout, binary in builds]
            if args.contiguous and pair % 4 in (2, 3):
                conditions.reverse()
            for scenario, layout, binary in conditions:
                for mode in modes:
                    proc = subprocess.run(
                        [binary.resolve(), STG, scenario, mode, path],
                        check=True, text=True, stdout=subprocess.PIPE)
                    if 'validation_status: PASS' not in proc.stdout.splitlines():
                        raise RuntimeError(proc.stdout)
                    with path.open() as data:
                        row, = csv.DictReader(data)
                    if (row['scenario'], row['mode']) != (scenario, mode):
                        raise RuntimeError('unexpected condition')
                    if args.contiguous:
                        row['layout'] = layout
                    if writer is None:
                        writer = csv.DictWriter(handle, fieldnames=['pair', *row])
                        writer.writeheader()
                    writer.writerow({'pair': pair, **row})
            handle.flush()
            print(f'Validated pair {pair}/{args.pairs}', flush=True)


if __name__ == '__main__':
    main()
