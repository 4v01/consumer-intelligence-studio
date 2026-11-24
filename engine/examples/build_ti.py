"""Rebuild the case-specific TI deliverables without touching the source workbook."""
from pathlib import Path
import argparse, subprocess, sys, shutil

ROOT = Path(__file__).resolve().parents[1]
HANDOFF = ROOT.parents[1]

def run(*args):
    subprocess.run(list(map(str,args)), cwd=ROOT, check=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=ROOT/'outputs_rebuilt')
    parser.add_argument('--publish', action='store_true', help='Copy validated outputs to 01_Submission (does not update preview images).')
    parser.add_argument('--skip-tests', action='store_true')
    args=parser.parse_args(); out=args.out.resolve()
    if not args.skip_tests: run(sys.executable,'-m','pytest','-q','tests')
    run(sys.executable,'-m','consumer_intelligence.cli',ROOT.parent/'AC Quiz(1).xlsx','--out',out,'--annotations','config/ti_annotations.json','--cluster','--topics','10','--html-template','examples/ti_dashboard.html','--report-config','config/ti_report.json')
    run('node','examples/deck.js',out)
    if args.publish:
        target=HANDOFF/'01_Submission'; target.mkdir(exist_ok=True)
        shutil.copy2(out/'TI_Pro.pptx',target/'TI_Deck.pptx')
        shutil.copy2(out/'index.html',target/'TI_Dashboard.html')
    print('Rebuilt outputs:',out)
if __name__=='__main__': main()
