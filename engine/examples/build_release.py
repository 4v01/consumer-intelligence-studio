"""Rebuild Studio and Quick Delivery from the case snapshot, then check native export."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
DELIVERY = ROOT.parent / 'delivery'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--refit-charts', action='store_true')
    args = parser.parse_args()
    env = {**os.environ, 'PYTHONUTF8': '1', 'OPENBLAS_NUM_THREADS': '2', 'OMP_NUM_THREADS': '2'}

    def run(script, *arguments):
        subprocess.run([sys.executable, ROOT / 'examples' / script, *arguments],
                       cwd=ROOT, env=env, check=True)

    run('build_classic.py')
    if args.refit_charts:
        run('chart_library.py')
    run('build_report_assets.py')
    run('build_studio.py')
    run('build_native_default.py')
    run('build_quick_delivery.py', ROOT / 'case/source/AC Quiz(1).xlsx',
        '--out', DELIVERY / 'Quick_Delivery.html', '--deck', DELIVERY / 'Quick_Delivery.pptx')
    run('check_native_export.py')
    print('Release built:', DELIVERY)


if __name__ == '__main__':
    main()
