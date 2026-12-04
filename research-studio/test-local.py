"""Exercise the loopback API with an in-memory source workbook and temporary database."""
import io,json,os,sys,tempfile,time,threading,unittest
from pathlib import Path
from urllib.request import Request,urlopen
from zipfile import ZipFile
from openpyxl import Workbook,load_workbook
sys.path.insert(0,str(Path(__file__).resolve().parent/'collector/engine/examples/research'))

class LocalFlow(unittest.TestCase):
 def test_report(self):
    with tempfile.TemporaryDirectory() as td:
        os.environ['WINNIE_DATA']=td
        import app
        server=app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler)
        worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
        try:
            base=f'http://127.0.0.1:{server.server_port}'
            def call(path,data=None):
                if isinstance(data,dict):data=json.dumps(data).encode()
                return urlopen(Request(base+path,data=data,headers={'X-Winnie':'local'}),timeout=10).read()
            b=Workbook();b.active.append(['笔记id','笔记url','标题','上传时间']);b.active.append(['a'*24,'https://www.xiaohongshu.com/explore/'+'a'*24,'iPhone 苹果手机 拍照','2026-11-02'])
            blob=io.BytesIO();b.save(blob);call('/import',blob.getvalue())
            spec=dict(mode='import',terms='',groups=[dict(name='A',any=['iPhone','苹果手机']),dict(name='B',any=['iPhone'],all=['拍照'])],start='2026-11-01',end='2026-11-30',platforms=['小红书'],limit=3)
            report=json.loads(call('/new',spec))['id']
            for _ in range(100):
                if not json.loads(call('/plans'))['busy']:break
                time.sleep(.02)
            q=f'?id={report}';data=json.loads(call('/results'+q));self.assertEqual(len(data['rows']),1);self.assertEqual(len(data['relations']),3)
            q+='&view='+data['view'];w=load_workbook(io.BytesIO(call('/period.xlsx'+q)))
            self.assertEqual(w['声量明细'].max_row,2);self.assertEqual(w['关键词命中'].max_row,4)
            with ZipFile(io.BytesIO(call('/deck.pptx'+q+'&pages=volume'))) as deck:self.assertIn('ppt/slides/slide1.xml',deck.namelist())
        finally:server.shutdown();server.server_close();worker.join()

if __name__=='__main__':unittest.main()
