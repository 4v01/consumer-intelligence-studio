"""Loopback-only local server for TU final dashboard."""
import argparse,json,tempfile
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path


ROOT=Path(__file__).resolve().parents[1]

def make_handler(snapshot,html):
    from consumer_intelligence.exchange import analyze_request
    class Handler(BaseHTTPRequestHandler):
        def send_bytes(self,status,body,mime='application/json; charset=utf-8'):
            self.send_response(status); self.send_header('Content-Type',mime); self.send_header('Content-Length',str(len(body))); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.end_headers(); self.wfile.write(body)
        def send_json(self,status,obj): self.send_bytes(status,json.dumps(obj,ensure_ascii=False).encode(),'application/json; charset=utf-8')
        def valid_host(self):
            return self.headers.get('Host','') in (f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}')
        def do_GET(self):
            if not self.valid_host(): return self.send_json(403,{'error':'Invalid Host'})
            if self.path in ('/','/index.html'): self.send_bytes(200,html,'text/html; charset=utf-8')
            elif self.path=='/api/status': self.send_json(200,{'snapshot_sha256':snapshot['snapshot_sha256'],'schema':snapshot['exchange_schema']})
            else: self.send_json(404,{'error':'Not found'})
        def do_POST(self):
            if not self.valid_host(): return self.send_json(403,{'error':'Invalid Host'})
            if self.path not in ('/api/analyze','/api/export-deck'): return self.send_json(404,{'error':'Not found'})
            origin=self.headers.get('Origin'); host=self.headers.get('Host','')
            if origin and origin!=f'http://{host}': return self.send_json(403,{'error':'Cross-origin denied'})
            if self.headers.get_content_type()!='application/json': return self.send_json(415,{'error':'JSON required'})
            try:
                n=int(self.headers.get('Content-Length','0'))
                if not 0<n<=16_000_000: raise ValueError('Invalid request size')
                payload=json.loads(self.rfile.read(n))
                if self.path=='/api/analyze':
                    self.send_json(200,analyze_request(snapshot,payload));return
                if not isinstance(payload,dict) or payload.get('schema')!='ci.deck.v3' or payload.get('snapshot')!=snapshot['snapshot_sha256']:
                    return self.send_json(400,{'error':'Invalid or stale deck layout'})
                from export_native_deck import export
                with tempfile.TemporaryDirectory() as td:
                    layout=Path(td)/'layout.json';target=Path(td)/'report.pptx';layout.write_text(json.dumps(payload,ensure_ascii=False),encoding='utf8')
                    export(layout,target,snapshot=snapshot);body=target.read_bytes()
                self.send_bytes(200,body,'application/vnd.openxmlformats-officedocument.presentationml.presentation')
            except (ValueError,TypeError,KeyError,AttributeError,FileNotFoundError) as e:
                self.send_json(400,{'error':str(e)})
    return Handler

def main():
    p=argparse.ArgumentParser(); p.add_argument('--port',type=int,default=8765);p.add_argument('--source',type=Path);p.add_argument('--mapping',type=Path);p.add_argument('--sheet',default='0');a=p.parse_args()
    if not a.source:
        import os,sys,runpy
        research=Path(__file__).parent/"research"
        sys.path.insert(0,str(research))
        os.environ.setdefault("WINNIE_PORT",str(a.port))
        runpy.run_path(str(research/"app.py"),run_name="__main__")
        return
    if a.source:
        from consumer_intelligence.quick_delivery import raw_snapshot
        from build_quick_delivery import render_quick
        snap=raw_snapshot(a.source,sheet=int(a.sheet) if a.sheet.isdigit() else a.sheet,mapping=json.loads(a.mapping.read_text(encoding='utf8')) if a.mapping else None);html=render_quick(snap).encode('utf8')
    else:
        data,_=load(ROOT);snap=client_snapshot(data);html=(ROOT.parent/'delivery/TU_Dashboard_Studio.html').read_bytes()
    if snap['snapshot_sha256'].encode() not in html: raise SystemExit('Rebuild dashboard before serving')
    print(f'Local TU dashboard: http://127.0.0.1:{a.port}', flush=True)
    with ThreadingHTTPServer(('127.0.0.1',a.port),make_handler(snap,html)) as srv: srv.serve_forever()
if __name__=='__main__':
    main()
