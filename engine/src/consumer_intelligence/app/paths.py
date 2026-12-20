"""Resource paths for source checkouts, wheels and frozen desktops."""
from pathlib import Path

APP = Path(__file__).resolve().parent
WEB = APP / "web"
ROOT = APP / "bundle" if (APP / "bundle").is_dir() else APP.parents[2]
DATA = ROOT if ROOT == APP / "bundle" else ROOT.parent
DOCS = DATA / "docs"
SAMPLES = DATA / "samples"
