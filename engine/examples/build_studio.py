"""Build the offline Studio from editable assets and the frozen case data."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import re
from tempfile import NamedTemporaryFile

from PIL import Image
from consumer_intelligence.dashboard import attach_review_hints
from consumer_intelligence.exchange import client_snapshot
from consumer_intelligence.workbench import load
from consumer_intelligence.segmentation import segment_texts

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'case/report'
WEB = ROOT / 'examples/web'
STUDIO = WEB / 'studio'


def read(path):
    return path.read_text(encoding='utf-8')


def inline_json(obj, compact=False):
    separators = (',', ':') if compact else None
    return json.dumps(obj, ensure_ascii=False, separators=separators).replace('<', r'\u003c').replace('\u2028', r'\u2028').replace('\u2029', r'\u2029')


def encode(path):
    return base64.b64encode(path.read_bytes()).decode('ascii')


def report_data(snapshot_id):
    chart_manifest = json.loads(read(ROOT / 'case/report/chart_manifest.json'))
    master_manifest = json.loads(read(OUT / 'master_manifest.json'))
    if chart_manifest['snapshot'] != snapshot_id:
        raise ValueError('Chart snapshot mismatch. Run build_release.py --refit-charts.')
    for name, expected in chart_manifest['files'].items():
        source = OUT / Path(name).relative_to('case/report')
        if hashlib.sha256(source.read_bytes()).hexdigest() != expected:
            raise ValueError(f'Chart asset changed: {source}. Rebuild the release.')
    for name, expected in master_manifest['files'].items():
        if hashlib.sha256((OUT / name).read_bytes()).hexdigest() != expected:
            raise ValueError(f'Master asset changed: {name}. Rebuild the release.')
    manifest = json.loads(read(OUT / 'composer_manifest.json'))
    catalog = json.loads(read(OUT / 'catalog.json'))
    for entry in catalog:
        path = OUT / entry['file']
        entry['image'] = 'data:image/png;base64,' + encode(path)
        with Image.open(path) as picture:
            entry['size'] = list(picture.size)
    return dict(catalog=catalog, slots=manifest['slots'], base=encode(OUT/'TU_Deck.pptx'),
                preview='data:image/png;base64,'+encode(OUT/'Deck.png'),
                **{k: manifest[k] for k in ('title_id','subtitle_id','action_ids','panel_ids')})


def build(target):
    data, _ = load(ROOT)
    client = client_snapshot(data)
    attach_review_hints(ROOT, data, client)
    segments, coords, variance = segment_texts([p['headline']+' '+p['content'] for p in client['posts']])
    client['segmentation'] = segments
    client['segmentation']['projection'] = coords[:, :2].tolist() if coords is not None else []
    composer = read(STUDIO/'composer.js').replace('__COMPOSER_DATA__', inline_json(report_data(client['snapshot_sha256'])))
    tokens = json.loads(read(WEB/'tokens.json'))
    variables = ''.join(f'--{k}:{v}{"px" if k == "radius" else ""};' for k,v in tokens.items())
    parts = dict(BASE_CSS=':root{'+variables+'}'+read(WEB/'theme.css')+read(WEB/'classic.css'),
                 COMPOSER_CSS=read(WEB/'composer.css'), STUDIO_CSS=read(STUDIO/'icons.css')+read(STUDIO/'studio.css'),
                 DATA=inline_json(client,compact=True), APP_JS=read(STUDIO/'review.js')+'\n'+read(STUDIO/'dashboard.js')+'\n'+read(STUDIO/'insights.js'),
                 ZIP_JS=read(ROOT/'third_party/jszip.min.js'), REPORT_JS=composer)
    template = read(STUDIO/'shell.html')
    pattern = r'__([A-Z_]+)__'
    if sorted(re.findall(pattern,template)) != sorted(parts):
        raise ValueError('Studio shell placeholders must each appear once')
    html = re.sub(pattern, lambda m:parts[m[1]],template)
    target.parent.mkdir(parents=True,exist_ok=True)
    with NamedTemporaryFile(dir=target.parent, delete=False) as pending:
        pending.write(html.encode('utf-8'))
    Path(pending.name).replace(target)
    print(f'{target} · {len(client["posts"])} posts · {client["snapshot_sha256"]}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=ROOT.parent/'delivery/TU_Dashboard_Studio.html')
    build(parser.parse_args().out)
