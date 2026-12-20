"""Include a narrow allowlist of shared runtime assets, never a user's data."""

from pathlib import Path
from setuptools import setup
from setuptools.command.build_py import build_py


class StudioBuild(build_py):
    def run(self):
        super().run()
        target = Path(self.build_lib) / "consumer_intelligence/app/bundle"
        for glob in (
            "third_party/*",
            "config/prompts/sentiment.v1.2.json",
            "examples/collector/*.js",
            "examples/collector/*.html",
            "examples/collector/manifest.json",
            "../samples/soinlove_demo.csv",
            "../samples/brand-demo.csv",
            "../samples/tracker-demo.jsonl",
            "../docs/CSV_REVIEW.md",
        ):
            files = [p for p in Path(".").glob(glob) if p.is_file()]
            if not files:
                raise FileNotFoundError(glob)
            for src in files:
                dest = target / src.as_posix().removeprefix("../")
                self.mkpath(str(dest.parent))
                self.copy_file(str(src), str(dest))


setup(cmdclass={"build_py": StudioBuild})
