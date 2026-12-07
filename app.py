import json, time, threading, sqlite3, difflib, urllib.request, urllib.parse
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from bs4 import BeautifulSoup
ROOT=Path(__file__).parent
DB=ROOT/'watch.db'
lock=threading.Lock()
def db():
 c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; return c
with db() as c:
 c.executescript('CREATE TABLE IF NOT EXISTS monitors(id INTEGER PRIMARY KEY,name TEXT,url TEXT,selector TEXT,interval INTEGER,active INTEGER DEFAULT 1,last REAL DEFAULT 0,content TEXT,status TEXT DEFAULT "Waiting",changes INTEGER DEFAULT 0); CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY,monitor INTEGER,stamp REAL,old TEXT,new TEXT);')
def fetch(url,selector):
 if urllib.parse.urlsplit(url).scheme not in ('http','https'): raise ValueError('Use an HTTP or HTTPS URL')
 req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 WebWatchLocal/1.0'})
 with urllib.request.urlopen(req,timeout=20) as r: raw=r.read(4000001)
 if len(raw)>4000000: raise ValueError('Page exceeds 4 MB')
 soup=BeautifulSoup(raw,'html.parser')
 for t in soup(['script','style','noscript','template']): t.decompose()
 nodes=soup.select(selector) if selector else [soup.body or soup]
 if not nodes: raise ValueError('Selector not found')
 return '\n'.join(' '.join(n.stripped_strings) for n in nodes)
def check(m):
 try:
  new=fetch(m['url'],m['selector']); status='Unchanged'; changed=m['content'] is not None and new!=m['content']
  with db() as c:
   if changed: c.execute('INSERT INTO history(monitor,stamp,old,new) VALUES(?,?,?,?)',(m['id'],time.time(),m['content'],new)); status='Changed'
   if m['content'] is None: status='Baseline saved'
   c.execute('UPDATE monitors SET last=?,content=?,status=?,changes=changes+? WHERE id=?',(time.time(),new,status,int(changed),m['id']))
 except Exception as e:
  with db() as c: c.execute('UPDATE monitors SET last=?,status=? WHERE id=?',(time.time(),'Error: '+str(e),m['id']))
def worker():
 while True:
  with db() as c: rows=c.execute('SELECT * FROM monitors WHERE active=1 AND last+interval<=? ORDER BY last',(time.time(),)).fetchall()
  for m in rows: check(m)
  time.sleep(1)
class Handler(BaseHTTPRequestHandler):
 def send(self,data,kind='application/json',code=200):
  if not isinstance(data,bytes): data=json.dumps(data).encode()
  self.send_response(code); self.send_header('Content-Type',kind); self.send_header('Content-Length',str(len(data))); self.end_headers(); self.wfile.write(data)
 def do_GET(self):
  p=urllib.parse.urlsplit(self.path)
  if p.path=='/': return self.send((ROOT/'index.html').read_bytes(),'text/html; charset=utf-8')
  with db() as c:
   if p.path=='/api/monitors': return self.send([dict(r) for r in c.execute('SELECT id,name,url,selector,interval,active,last,status,changes FROM monitors ORDER BY id DESC')])
   if p.path=='/api/history': return self.send([dict(r) for r in c.execute('SELECT * FROM history WHERE monitor=? ORDER BY id DESC',(urllib.parse.parse_qs(p.query).get('id',['0'])[0],))])
  self.send({'error':'Not found'},code=404)
 def do_POST(self):
  try:
   if self.headers.get('Origin') not in (None,'http://localhost:8765','http://127.0.0.1:8765'): raise ValueError('Invalid origin')
   d=json.loads(self.rfile.read(min(int(self.headers.get('Content-Length',0)),100000)))
   with db() as c:
    if self.path=='/api/add':
     if urllib.parse.urlsplit(d['url']).scheme not in ('http','https'): raise ValueError('Enter a valid HTTP(S) URL')
     c.execute('INSERT INTO monitors(name,url,selector,interval) VALUES(?,?,?,?)',(d['name'] or d['url'],d['url'],d.get('selector',''),max(5,int(d['interval']))))
    elif self.path=='/api/toggle': c.execute('UPDATE monitors SET active=1-active WHERE id=?',(d['id'],))
    elif self.path=='/api/check': c.execute('UPDATE monitors SET last=0,active=1 WHERE id=?',(d['id'],))
    elif self.path=='/api/delete': c.execute('DELETE FROM monitors WHERE id=?',(d['id'],)); c.execute('DELETE FROM history WHERE monitor=?',(d['id'],))
    else: raise ValueError('Unknown action')
   self.send({'ok':True})
  except Exception as e: self.send({'error':str(e)},code=400)
if __name__=='__main__':
 threading.Thread(target=worker,daemon=True).start(); print('Open http://127.0.0.1:8765 in Chrome',flush=True); ThreadingHTTPServer(('127.0.0.1',8765),Handler).serve_forever()
