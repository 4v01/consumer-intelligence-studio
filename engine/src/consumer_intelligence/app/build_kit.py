"""Build a fully offline MV3 kit. Prefer local npm assets and fall back to bundled OCR."""

from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from .paths import ROOT as ENGINE, WEB
BASE = ENGINE / "examples"
ROOT = BASE.parents[1]
MODULES = BASE / "ocr/node_modules"
OCR_BUNDLE = BASE.parent / "third_party/ocr.zip"
KIT = ROOT / "delivery/Studio-Field-Test.zip"


def assets():
    dist = MODULES / "tesseract.js/dist"
    for name in [
        "worker.min.js",
        "tesseract.min.js",
        "worker.min.js.LICENSE.txt",
        "tesseract.min.js.LICENSE.txt",
    ]:
        yield name, dist / name
    yield "tesseract-core-lstm.wasm.js", MODULES / "tesseract.js-core/tesseract-core-lstm.wasm.js"
    yield "tesseract.LICENSE.txt", MODULES / "tesseract.js/LICENSE.md"
    yield "core.LICENSE.txt", MODULES / "tesseract.js-core/LICENSE"
    for lang in ["chi_sim", "eng"]:
        name = lang + ".traineddata.gz"
        yield name, MODULES / f"@tesseract.js-data/{lang}/4.0.0_best_int" / name


def extension():
    buf = BytesIO()
    with ZipFile(buf, "w", ZIP_DEFLATED) as z:
        for p in sorted((BASE / "collector").iterdir()):
            if p.suffix in (".js", ".html", ".json"):
                z.write(p, p.name)
        if MODULES.exists():
            for name, path in assets():
                z.write(path, "ocr/" + name)
            z.write(BASE / "ocr/NOTICE.txt", "ocr/NOTICE.txt")
        else:
            with ZipFile(OCR_BUNDLE) as kit:
                for name in [n for n, _ in assets()] + ["NOTICE.txt"]:
                    z.writestr("ocr/" + name, kit.read("collector/ocr/" + name))
    return buf.getvalue()


def build():
    KIT.parent.mkdir(exist_ok=True)
    with ZipFile(BytesIO(extension())) as ext, ZipFile(KIT, "w", ZIP_DEFLATED) as kit:
        for name in ext.namelist():
            kit.writestr("collector/" + name, ext.read(name))
        kit.write(WEB / "trial.html", "Studio-Quality.html")
        kit.write(ROOT / "docs/FIELD_TEST.md", "READ-ME.txt")


if __name__ == "__main__":
    build()
