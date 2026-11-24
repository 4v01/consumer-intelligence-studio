"""Compatibility entry point for the final release."""
from pathlib import Path
import runpy
runpy.run_path(str(Path(__file__).with_name("build_release.py")),run_name="__main__")
