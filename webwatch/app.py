import os, sqlite3, threading, time, requests, secrets
from bs4 import BeautifulSoup
from flask import Flask, request, jsonify, render_template_string, abort
from functools import wraps
app=Flask(__name__)
DB=os.environ.get('DB','watch.db'); PASSWORD=os.environ.get('WATCH_PASSWORD',''); lock=threading.Lock()
def db():
 c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; return c
with db() as c:
 c.executescript('CREATE TABLE IF NOT EXISTS monitors(id INTEGER PRIMARY KEY, url TEXT, selector TEXT, name TEXT, interval INTEGER, active INTEGER DEFAULT 1, last INTEGER DEFAULT 0, content TEXT, status TEXT DEFAULT "Waiting", changes INTEGER DEFAULT 0); CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY, monitor INTEGER, stamp INTEGER, old TEXT, new TEXT);')
@app.before_request
def auth():
 if PASSWORD and (not request.authorization or not secrets.compare_digest(request.authorization.password or '',PASSWORD)):
  return 'Login required',401,{'WWW-Authenticate':'Basic realm="WebWatch"'}
 if request.method=='POST' and request.headers.get('X-Watch')!='1': abort(403)
def worker():
 while True:
  with db() as c: rows=c.execute('SELECT * FROM monitors WHERE active=1 AND last+interval<=?',(int(time.time()),)).fetchall()
  for r in rows:
   try:
    res=requests.get(r['url'],timeout=15,headers={'User-Agent':'WebWatch/1.0'},stream=True); res.raise_for_status(); raw=b''
    for chunk in res.iter_content(65536):
     raw+=chunk
     if len(raw)>3000000: raise ValueError('Page exceeds 3 MB')
    soup=BeautifulSoup(raw,'html.parser')
    for tag in soup(['script','style','noscript']): tag.decompose()
    nodes=soup.select(r['selector']) if r['selector'] else [soup.body or soup]
    if not nodes: raise ValueError('Selector not found')
    value='\n'.join(' '.join(n.stripped_strings) for n in nodes)[:100000]
    changed=r['content'] is not None and value!=r['content']
    with db() as c:
     if changed: c.execute('INSERT INTO history(monitor,stamp,old,new) VALUES(?,?,?,?)',(r['id'],int(time.time()),r['content'],value))
     c.execute('UPDATE monitors SET last=?,content=?,status=?,changes=changes+? WHERE id=?',(int(time.time()),value,'Changed' if changed else 'OK',int(changed),r['id']))
   except Exception as e:
    with db() as c: c.execute('UPDATE monitors SET last=?,status=? WHERE id=?',(int(time.time()),str(e)[:180],r['id']))
  time.sleep(1)
@app.route('/api',methods=['GET','POST'])
def api():
 with db() as c:
  if request.method=='POST':
   d=request.json; action=d.get('action')
   if action=='add':
    from urllib.parse import urlparse
    u=d['url']; p=urlparse(u)
    if p.scheme not in ('http','https') or not p.hostname: abort(400)
    c.execute('INSERT INTO monitors(url,selector,name,interval) VALUES(?,?,?,?)',(u,d.get('selector',''),d.get('name') or p.hostname,max(5,int(d['interval']))))
   elif action=='toggle': c.execute('UPDATE monitors SET active=1-active WHERE id=?',(d['id'],))
   elif action=='check': c.execute('UPDATE monitors SET last=0 WHERE id=?',(d['id'],))
   elif action=='delete':
    c.execute('DELETE FROM monitors WHERE id=?',(d['id'],)); c.execute('DELETE FROM history WHERE monitor=?',(d['id'],))
  return jsonify([dict(r) for r in c.execute('SELECT id,url,selector,name,interval,active,last,status,changes FROM monitors ORDER BY id DESC')])
@app.route('/history/<int:i>')
def history(i):
 with db() as c: return jsonify([dict(r) for r in c.execute('SELECT * FROM history WHERE monitor=? ORDER BY id DESC LIMIT 50',(i,))])
@app.route('/')
def home(): return render_template_string(open(os.path.join(os.path.dirname(__file__),'index.html')).read())
if __name__=='__main__':
 threading.Thread(target=worker,daemon=True).start(); app.run(host=os.environ.get('HOST','127.0.0.1'),port=int(os.environ.get('PORT',8080)),threaded=True)
