"""Canonical release builder: replay the frozen TU snapshot; optional refit of chart models."""
import argparse, os, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--refit-charts',action='store_true');a=p.parse_args()
env={**os.environ,'PYTHONUTF8':'1','OPENBLAS_NUM_THREADS':'2','OMP_NUM_THREADS':'2'}
for cmd in (['build_tu_stage10.py'], ['chart_library.py'] if a.refit_charts else [], ['build_composer13.py','--reuse'], ['build_studio.py'], ['build_native_default.py'], ['build_quick_delivery.py',str(ROOT.parent/'AC Quiz(1).xlsx'),'--out',str(ROOT/'outputs_tu13/Quick_Delivery.html'),'--deck',str(ROOT/'outputs_tu13/Quick_Delivery.pptx')]):
    if cmd: subprocess.run([sys.executable,str(ROOT/'examples'/cmd[0]),*cmd[1:]],cwd=ROOT,env=env,check=True)
subprocess.run([sys.executable,str(ROOT/'examples/check_native_export.py')],cwd=ROOT,env=env,check=True)
print('Release built:',ROOT/'outputs_tu13')
