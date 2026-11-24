"""Loopback-only local server for TU stage10 dashboard."""
import argparse,json
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from consumer_intelligence.workbench import load
from consumer_intelligence.exchange import client_snapshot,analyze_request
ROOT=Path(__file__).resolve().parents[1]

def make_handler(snapshot,html):
    class Handler(BaseHTTPRequestHandler):
        def send_bytes(self,status,body,mime='application/json; charset=utf-8'):
            self.send_response(status); self.send_header('Content-Type',mime); self.send_header('Content-Length',str(len(body))); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.end_headers(); self.wfile.write(body)
        def send_json(self,status,obj): self.send_bytes(status,json.dumps(obj,ensure_ascii=False).encode(),'application/json; charset=utf-8')
        def do_GET(self):
            if self.path in ('/','/index.html'): self.send_bytes(200,html,'text/html; charset=utf-8')
            elif self.path=='/api/status': self.send_json(200,{'snapshot_sha256':snapshot['snapshot_sha256'],'schema':snapshot['exchange_schema']})
            else: self.send_json(404,{'error':'Not found'})
        def do_POST(self):
            if self.path!='/api/analyze': return self.send_json(404,{'error':'Not found'})
            origin=self.headers.get('Origin'); host=self.headers.get('Host','')
            if origin and origin!=f'http://{host}': return self.send_json(403,{'error':'Cross-origin denied'})
            if self.headers.get_content_type()!='application/json': return self.send_json(415,{'error':'JSON required'})
            try:
                n=int(self.headers.get('Content-Length','0'))
                if not 0<n<=128_000: raise ValueError('Invalid request size')
                payload=json.loads(self.rfile.read(n))
                self.send_json(200,analyze_request(snapshot,payload))
            except (ValueError,TypeError,KeyError,AttributeError) as e:
                self.send_json(400,{'error':str(e)})
    return Handler

def main():
    p=argparse.ArgumentParser(); p.add_argument('--port',type=int,default=8765); a=p.parse_args()
    data,_=load(ROOT); snap=client_snapshot(data); html=(ROOT/'outputs_tu10/TU_Dashboard.html').read_bytes()
    if snap['snapshot_sha256'].encode() not in html: raise SystemExit('Rebuild dashboard before serving')
    print(f'Local TU dashboard: http://127.0.0.1:{a.port}', flush=True)
    with ThreadingHTTPServer(('127.0.0.1',a.port),make_handler(snap,html)) as srv: srv.serve_forever()
if __name__=='__main__':
    main()
