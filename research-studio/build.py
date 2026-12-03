"""Recreate downloadable collector and vendor assets for a static deployment."""
import hashlib,urllib.request,zipfile
from pathlib import Path
root=Path(__file__).resolve().parent
vendor=root/'dist/vendor'
vendor.mkdir(parents=True,exist_ok=True)
for line in (root/'vendor.lock').read_text().splitlines():
    digest,name,url=line.split()
    p=vendor/name
    if not p.exists():p.write_bytes(urllib.request.urlopen(url,timeout=60).read())
    if hashlib.sha256(p.read_bytes()).hexdigest()!=digest:raise ValueError(name)
with zipfile.ZipFile(root/'dist/collector.zip','w',zipfile.ZIP_DEFLATED) as out:
    for p in sorted((root/'collector').rglob('*')):
        if p.is_file() and not set(p.parts)&{'__pycache__','.venv','local-data'}:
            out.write(p,'Winnie-Studio/'+p.relative_to(root/'collector').as_posix())
