import os,tempfile,base64,webbrowser,threading,traceback
from urllib.parse import urlsplit,parse_qs,unquote
from http.server import BaseHTTPRequestHandler,HTTPServer
from speech import *
from protect import defend,vec
class Service(BaseHTTPRequestHandler):
    def send(self,data,mime='application/json',code=200):
        if isinstance(data,dict):data=json.dumps(data).encode()
        self.send_response(code);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
    def do_GET(self):
        if self.path in ('/','/index.html'): self.send((ROOT/'index.html').read_bytes(),'text/html; charset=utf-8')
        elif self.path=='/data.js':self.send((ROOT/'data.js').read_bytes(),'text/javascript; charset=utf-8')
        else:self.send_error(404)
    def do_POST(self):
        try:
            q=urlsplit(self.path);args=parse_qs(q.query)
            n=int(self.headers['Content-Length'])
            if q.path!='/process' or not 0<n<=25000000:raise ValueError('请使用 25 MB 以内的 WAV')
            mode=args['mode'][0];original=args['engine'][0]=='original'
            if mode not in ['voice','protect','content']:raise ValueError('unknown mode')
            with tempfile.TemporaryDirectory() as td:
                p=Path(td)/'in.wav';o=p.with_name('out.wav')
                p.write_bytes(self.rfile.read(n));x=load(p)
                if not 8000<=len(x)<=16000*(30 if mode=='protect' else 180) or not np.all(np.isfinite(x)) or np.max(abs(x))<0.001:raise ValueError('请使用有声 WAV，最短 0.5 秒，防克隆最长 30 秒，其余 180 秒')
                save(p,x);a='';msg=''
                if original:
                    from adapters import research
                    msg=research(mode,p,o)
                elif mode=='protect':
                    save(o,defend(x));msg='单编码器优化，12 步。'
                else:
                    a=unquote(self.headers.get('X-Text','')).strip() or transcribe(x)
                    if not a:raise ValueError('未识别出英文，可手填文字')
                    b=rewrite(a) if mode=='content' else a
                    if not b:raise ValueError('处理后没有可读内容')
                    save(o,anonymous(b));msg='合成文本　'+b
                y=load(o)
                if max(len(x),len(y))<=480000:msg+='\n声纹余弦相似度 %.4f'%float(vec(x)@vec(y))
                self.send(dict(audio=base64.b64encode(o.read_bytes()).decode(),message=msg,asr=a))
        except Exception as err:
            traceback.print_exc();self.send(dict(error=str(err)[:240]),code=400)
if __name__=='__main__':
    server=HTTPServer(('127.0.0.1',8765),Service)
    print('http://127.0.0.1:8765',flush=True)
    if not os.getenv('NO_BROWSER'):webbrowser.open('http://127.0.0.1:8765')
    server.serve_forever()
