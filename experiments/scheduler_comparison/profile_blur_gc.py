"""Profile concurrent image blurs on H100 with Nsight Systems Compute Triage."""

import argparse
import os
from pathlib import Path
import subprocess
import tempfile

from profile_image_waits import STG

CONDITIONS = (
    ('original', 'original'),
    ('original', 'unsharp_first'),
    ('original', 'large_first'),
    ('contiguous', 'original'),
    ('contiguous', 'unsharp_first'),
    ('contiguous', 'large_first'),
)


def capture(binary, stem, scenario, mode):
    with tempfile.TemporaryDirectory() as folder:
        command = [
            'nsys', 'profile', '--trace=cuda,nvtx', '--sample=none', '--cpuctxsw=none',
            '--gpu-metrics-devices=0', '--gpu-metrics-set=gh100-ct',
            '--gpu-metrics-frequency=5000', '-o', stem, binary, STG, scenario, mode,
            Path(folder) / 'events.csv',
        ]
        run = subprocess.run(command, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             env={**os.environ, 'STG_PROFILE_IMAGE_TASKS': '1'})
        if run.returncode or 'validation_status: PASS' not in run.stdout.splitlines():
            raise RuntimeError(run.stdout)
        if not stem.with_suffix('.nsys-rep').is_file():
            raise RuntimeError(f'Missing trace for {stem}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('original', type=Path)
    parser.add_argument('contiguous', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('--pairs', type=int, default=6)
    args = parser.parse_args()
    if args.pairs < 2:
        parser.error('expected at least two pairs')
    args.out.mkdir(parents=True, exist_ok=False)
    for pair in range(1, args.pairs + 1):
        shift = (pair - 1) % len(CONDITIONS)
        modes = ('shared', 'partitioned') if pair % 2 else ('partitioned', 'shared')
        for layout, scenario in CONDITIONS[shift:] + CONDITIONS[:shift]:
            binary = getattr(args, layout).resolve()
            for mode in modes:
                stem = args.out / f'{pair:02d}-{layout}-{scenario}-{mode}'
                capture(binary, stem, scenario, mode)
            print(f'Validated {pair}/{args.pairs} {layout} {scenario}', flush=True)


if __name__ == '__main__':
    main()
